"""Completed-action recovery must retain the existing Speaking lifecycle gate."""
import copy
from contextlib import asynccontextmanager
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from app.core.config import settings
from app.services import speaking_lifecycle as lifecycle
from speaking_native_test_support import Harness


class CompletedRecoveryTests(unittest.TestCase):
    def test_speaking_generation_recovery_requires_scope_enabled_and_never_calls_provider(self):
        for retired in (False,True):
            for enabled in (False,True):
                with self.subTest(retired=retired,singleflight=enabled),Harness() as h:
                    self.assertEqual(h.generate().status_code,200)
                    if retired:h.row['answers'][lifecycle.KEY]={'version':1,'state':'ABANDONED'}
                    response=copy.deepcopy(h.action['safe_response'])
                    @asynccontextmanager
                    async def guard(*args):yield SimpleNamespace(response=response)
                    before=len(h.calls)
                    with patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',enabled),patch('app.services.generation_singleflight.guard',new=guard):
                        result=h.generate()
                    self.assertEqual(result.status_code,(409 if retired else 200) if enabled else 503,result.text)
                    self.assertEqual(len(h.calls),before)

    def test_completed_shortcut_keeps_safe_error_when_lifecycle_read_unavailable(self):
        with Harness() as h:
            self.assertEqual(h.generate().status_code,200)
            response=copy.deepcopy(h.action['safe_response'])
            @asynccontextmanager
            async def guard(*args):yield SimpleNamespace(response=response)
            before=len(h.calls)
            with patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',True),patch('app.services.generation_singleflight.guard',new=guard),patch.object(lifecycle,'require_recoverable',side_effect=RuntimeError('PRIVATE_LOOKUP_ERROR')):
                result=h.generate()
            self.assertEqual(result.status_code,502,result.text)
            self.assertEqual(result.json()['detail']['code'],'practice_unavailable')
            self.assertNotIn('PRIVATE',result.text)
            self.assertEqual(len(h.calls),before)
