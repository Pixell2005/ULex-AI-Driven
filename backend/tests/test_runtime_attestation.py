"""Offline startup/code-object/privacy tests. No real HTTP or database writes."""
import hashlib
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app
from app.core import runtime_attestation as att
from app.core.config import settings
from app.routes import ai
from app.services import generation_singleflight as sf, listening_native


def compiled(source,filename='synthetic.py'):
    values={};exec(compile(source,filename,'exec'),values)
    return values['example']


class FingerprintTests(unittest.TestCase):
    def test_constant_only_change_is_detected_when_bytecode_bytes_are_identical(self):
        a=compiled('def example(): return "first"')
        b=compiled('def example(): return "second"')
        self.assertEqual(a.__code__.co_code,b.__code__.co_code)
        self.assertNotEqual(att.fingerprint(a),att.fingerprint(b))

    def test_nested_code_changes_are_detected(self):
        a=compiled('def example():\n def nested(): return 1\n return nested()')
        b=compiled('def example():\n def nested(): return 2\n return nested()')
        self.assertEqual(a.__code__.co_code,b.__code__.co_code)
        self.assertNotEqual(att.fingerprint(a),att.fingerprint(b))

    def test_locations_are_not_a_disk_fingerprint(self):
        a=compiled('def example(): return 1','first/location.py')
        b=compiled('\n\n# Different source position\ndef example(): return 1','second/location.py')
        self.assertNotEqual(a.__code__.co_filename,b.__code__.co_filename)
        self.assertEqual(att.fingerprint(a),att.fingerprint(b))

    def test_frozenset_constants_are_stable_across_hash_seeds(self):
        script=('from app.core.runtime_attestation import fingerprint\n'
                'def example(value): return value in {"alpha","beta","gamma"}\n'
                'print(fingerprint(example))')
        outputs=[]
        for seed in ('1','123'):
            env={**os.environ,'PYTHONHASHSEED':seed,'PYTHONDONTWRITEBYTECODE':'1'}
            outputs.append(subprocess.check_output([sys.executable,'-B','-c',script],
                cwd=Path(__file__).resolve().parents[1],env=env,text=True).strip())
        self.assertEqual(*outputs)


class RecordTests(unittest.TestCase):
    def test_actual_registered_endpoint_is_used_instead_of_module_alias(self):
        before=att.build_record(app)
        async def fake():return 'Not the registered route'
        with patch.object(ai,'generate_exercise_endpoint',fake):after=att.build_record(app)
        self.assertEqual(before['functions']['generation.dispatcher'],after['functions']['generation.dispatcher'])

    def test_in_memory_change_is_detected_without_disk_reads_or_file_change(self):
        source=Path(sf.__file__);disk=hashlib.sha256(source.read_bytes()).hexdigest()
        before=att.build_record(app)
        def altered(value,status):return False
        with patch.object(sf,'status_is',altered),patch.object(Path,'read_bytes',side_effect=AssertionError('NO_DISK_HASH')),patch.object(Path,'read_text',side_effect=AssertionError('NO_DISK_HASH')):
            after=att.build_record(app)
        self.assertNotEqual(before['code_sha256'],after['code_sha256'])
        self.assertEqual(disk,hashlib.sha256(source.read_bytes()).hexdigest())

    def test_effective_dispatcher_and_listening_settings_are_read(self):
        with patch.object(ai,'settings',SimpleNamespace(GENERATION_SINGLE_FLIGHT_ENABLED=True,LISTENING_NEW_GENERATION_DISABLED=True)),patch.object(listening_native,'settings',SimpleNamespace(LISTENING_HYBRID_PILOT=False)):
            record=att.build_record(app)
        self.assertEqual(record['flags'],{'GENERATION_SINGLE_FLIGHT_ENABLED':True,'LISTENING_NEW_GENERATION_DISABLED':True,'LISTENING_HYBRID_PILOT':False})
        self.assertFalse(record['settings_binding_match'])

    def test_both_flag_states_are_observed_without_changing_code_digest(self):
        records=[]
        for singleflight,hybrid in ((False,False),(True,False),(False,True),(True,True)):
            with patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',singleflight),patch.object(settings,'LISTENING_HYBRID_PILOT',hybrid):
                record=att.build_record(app)
                self.assertIs(record['flags']['GENERATION_SINGLE_FLIGHT_ENABLED'],singleflight)
                self.assertIs(record['flags']['LISTENING_HYBRID_PILOT'],hybrid)
                self.assertTrue(record['settings_binding_match']);records.append(record)
        self.assertEqual(len({r['code_sha256'] for r in records}),1)
        self.assertEqual(records[0]['pid'],os.getpid())
        for name in ('generation.coordination','generation.listening_v3','singleflight.Claim.call'):
            self.assertIn(name,records[0]['functions'])


class StartupTests(unittest.TestCase):
    def test_one_internal_record_health_unchanged_and_no_secrets_or_provider_work(self):
        endpoints=[(getattr(r,'path',None),getattr(r,'name',None)) for r in app.routes]
        private='SYNTHETIC_PRIVATE_CREDENTIAL_DO_NOT_LOG'
        with patch.object(settings,'OPENAI_API_KEY',private),patch.object(settings,'SUPABASE_SERVICE_ROLE_KEY',private),patch.object(settings,'SUPABASE_URL','https://'+private+'.invalid'),patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',True),patch.object(settings,'LISTENING_HYBRID_PILOT',False),patch.object(sf,'generation_rpc',side_effect=AssertionError('RPC_FORBIDDEN')) as rpc,patch('app.services.openai_service._get_client',side_effect=AssertionError('PROVIDER_FORBIDDEN')) as provider:
            with self.assertLogs('uvicorn.error',level='INFO') as logs:
                with TestClient(app) as browser:
                    self.assertEqual(browser.get('/health').status_code,200)
            rpc.assert_not_called();provider.assert_not_called()
        lines=[r.getMessage() for r in logs.records if r.getMessage().startswith(att.MARKER+' ')]
        self.assertEqual(len(lines),1)
        self.assertNotIn(private,'\n'.join(lines))
        record=json.loads(lines[0].split(' ',1)[1])
        self.assertEqual(set(record),{'version','pid','timestamp_utc','flags','settings_binding_match','python','algorithm','functions','code_sha256'})
        self.assertTrue(record['flags']['GENERATION_SINGLE_FLIGHT_ENABLED'])
        self.assertFalse(record['flags']['LISTENING_HYBRID_PILOT'])
        self.assertIs(record['flags']['LISTENING_NEW_GENERATION_DISABLED'],settings.LISTENING_NEW_GENERATION_DISABLED)
        self.assertEqual(endpoints,[(getattr(r,'path',None),getattr(r,'name',None)) for r in app.routes])

    def test_observer_failure_is_generic_and_does_not_break_startup(self):
        with patch.object(att,'build_record',side_effect=RuntimeError('PRIVATE_EXCEPTION_DO_NOT_LOG')):
            with self.assertLogs('uvicorn.error',level='WARNING') as logs:
                with TestClient(app) as browser:self.assertEqual(browser.get('/health').status_code,200)
        self.assertEqual([r.getMessage() for r in logs.records],['ULEX_STARTUP_ATTESTATION_UNAVAILABLE'])

    def test_logging_failure_does_not_break_startup(self):
        logger=logging.getLogger('uvicorn.error')
        with patch.object(logger,'info',side_effect=OSError('PRIVATE_LOG_FAILURE')),patch.object(logger,'warning',side_effect=OSError('PRIVATE_LOG_FAILURE')):
            with TestClient(app) as browser:self.assertEqual(browser.get('/health').status_code,200)

    def test_invalid_flag_type_is_never_echoed_or_reported_as_false(self):
        with patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED','PRIVATE_FLAG_VALUE'):
            with self.assertLogs('uvicorn.error',level='WARNING') as logs:att.emit_startup_attestation(app)
        self.assertEqual([r.getMessage() for r in logs.records],['ULEX_STARTUP_ATTESTATION_UNAVAILABLE'])
