from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import ColdAudioCache
from writing_diag_test_support import historical_writing_file
from speaking_quote_test_support import without_speaking_quote
"""Offline provider-boundary classification; no provider requests."""
import ast
import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
import httpx
import openai
from tts_retry_test_support import without_tts_retry
from app.core import listening_tts_diagnostics as diag
from app.services import listening_audio as audio
from test_listening_tts_502 import SCRIPT, fixture, wrapper

REQUEST = httpx.Request('POST', 'https://private.invalid/DO_NOT_LOG_URL', headers={'Authorization': 'DO_NOT_LOG_TOKEN'})


def status_error(kind, code):
    return kind('DO_NOT_LOG_MESSAGE', response=httpx.Response(code, request=REQUEST, content=b'DO_NOT_LOG_BODY'), body={'private': 'DO_NOT_LOG_BODY'})


class ClassificationTests(unittest.TestCase):
    def test_direct_transport_timeouts(self):
        for kind, category in [(httpx.ConnectTimeout, 'CONNECT_TIMEOUT'), (httpx.ReadTimeout, 'READ_TIMEOUT'), (httpx.WriteTimeout, 'WRITE_TIMEOUT'), (httpx.PoolTimeout, 'POOL_TIMEOUT')]:
            with self.subTest(category=category):
                self.assertEqual(diag.classify_provider_failure(kind('DO_NOT_LOG_MESSAGE', request=REQUEST)), (category, kind.__name__, None))

    def test_sdk_timeouts_and_connection_without_known_cause(self):
        for error, category, name in [(openai.APITimeoutError(REQUEST), 'API_TIMEOUT', 'APITimeoutError'), (openai.APIConnectionError(request=REQUEST), 'API_CONNECTION', 'APIConnectionError')]:
            self.assertEqual(diag.classify_provider_failure(error), (category, name, None))

    def test_sdk_known_causes_are_more_specific(self):
        for kind, category in [(httpx.ConnectTimeout, 'CONNECT_TIMEOUT'), (httpx.ReadTimeout, 'READ_TIMEOUT'), (httpx.WriteTimeout, 'WRITE_TIMEOUT'), (httpx.PoolTimeout, 'POOL_TIMEOUT')]:
            error = openai.APITimeoutError(REQUEST)
            error.__cause__ = kind('DO_NOT_LOG_MESSAGE')
            self.assertEqual(diag.classify_provider_failure(error), (category, kind.__name__, None))

    def test_unknown_connection_cause_and_cycle_remain_bounded(self):
        error = openai.APIConnectionError(request=REQUEST)
        error.__cause__ = RuntimeError('DO_NOT_LOG_MESSAGE')
        self.assertEqual(diag.classify_provider_failure(error)[0], 'API_CONNECTION')
        error.__cause__ = error
        self.assertEqual(diag.classify_provider_failure(error)[0], 'API_CONNECTION')

    def test_status_categories(self):
        for kind, code, category in [(openai.RateLimitError,429,'RATE_LIMIT'), (openai.AuthenticationError,401,'AUTHENTICATION'), (openai.BadRequestError,400,'BAD_REQUEST'), (openai.PermissionDeniedError,403,'PERMISSION'), (openai.NotFoundError,404,'NOT_FOUND'), (openai.ConflictError,409,'CONFLICT'), (openai.UnprocessableEntityError,422,'UNPROCESSABLE'), (openai.APIStatusError,418,'PROVIDER_4XX'), (openai.InternalServerError,503,'PROVIDER_5XX'), (openai.APIStatusError,502,'PROVIDER_5XX')]:
            with self.subTest(code=code):
                self.assertEqual(diag.classify_provider_failure(status_error(kind,code)), (category,kind.__name__,'HTTP_4XX' if code < 500 else 'HTTP_5XX'))

    def test_unknown_and_generic_sdk_errors(self):
        self.assertEqual(diag.classify_provider_failure(RuntimeError('private')), ('OTHER_PROVIDER','OTHER',None))
        self.assertEqual(diag.classify_provider_failure(openai.APIError('private', REQUEST, body=None)), ('OTHER_PROVIDER','APIError',None))

    def test_elapsed_boundaries(self):
        for seconds, bucket in [(0,'LT_1S'),(.99,'LT_1S'),(1,'1S_5S'),(5,'5S_15S'),(15,'15S_30S'),(30,'30S_60S'),(60,'60S_PLUS'),(300,'60S_PLUS')]:
            self.assertEqual(diag.elapsed_bucket(seconds), bucket)

    def test_no_trace_and_other_stages_do_not_emit(self):
        with patch.object(diag.logger,'warning') as sink:
            diag.provider_failure(RuntimeError(),1)
            token=diag.begin()
            try: diag.provider_failure(RuntimeError(),1)
            finally: diag.current.reset(token)
        sink.assert_not_called()

    def test_unknown_exception_name_and_message_are_never_logged(self):
        class DO_NOT_LOG_CLASS(Exception):
            def __str__(self): raise AssertionError('Must not stringify')
            def __repr__(self): raise AssertionError('Must not repr')
        token=diag.begin()
        try:
            diag.stage('LISTENING_TTS_PROVIDER',turn_index=1,turn_count=12)
            with patch.object(diag.logger,'warning') as sink: diag.provider_failure(DO_NOT_LOG_CLASS('DO_NOT_LOG_MESSAGE'),.5)
            rendered=sink.call_args.args[0] % sink.call_args.args[1:]
            self.assertIn('provider_failure_category=OTHER_PROVIDER',rendered)
            self.assertIn('exception_class_fixed=OTHER',rendered)
            self.assertNotIn('DO_NOT_LOG',rendered)
            self.assertNotIn(SCRIPT,rendered)
        finally: diag.current.reset(token)


class BoundaryTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    async def run_failure(self, error, broken_sink=False):
        speech=AsyncMock(side_effect=error)
        client=NS(audio=NS(speech=NS(create=speech)))
        with patch.object(audio.provider,'_get_client',return_value=client) as factory, patch.object(diag.logger,'warning',side_effect=RuntimeError('sink') if broken_sink else None) as sink, patch.object(audio,'decode_mp3') as decode, patch.object(audio,'encode_mp3') as encode:
            with self.assertRaises(audio.AudioFailure) as failed: await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
            self.assertEqual(failed.exception.category,'PROVIDER')
            self.assertEqual(str(failed.exception),'Listening audio could not be generated.')
            attempts=2 if diag.classify_provider_failure(error)[0]=='READ_TIMEOUT' else 1
            self.assertEqual(speech.await_count,attempts)
            self.assertEqual(factory.call_count,attempts)
            for call in factory.call_args_list: self.assertEqual(call.kwargs,{'max_retries':0,'timeout':60.0})
            decode.assert_not_called(); encode.assert_not_called()
        self.assertIsNone(diag.current.get())
        return sink

    async def test_all_provider_failure_classes_keep_audiofailure(self):
        for error in [httpx.ConnectTimeout('private'),httpx.ReadTimeout('private'),openai.APIConnectionError(request=REQUEST),status_error(openai.RateLimitError,429),status_error(openai.InternalServerError,503),status_error(openai.BadRequestError,400),RuntimeError('private')]:
            with self.subTest(kind=type(error).__name__):
                sink=await self.run_failure(error)
                self.assertEqual(sink.call_count,3 if isinstance(error,httpx.ReadTimeout) else 2)
                self.assertEqual(sink.call_args.args[2:4],('LISTENING_TTS_PROVIDER','PROVIDER'))

    async def test_sink_failure_preserves_original_behavior(self):
        await self.run_failure(httpx.ConnectTimeout('DO_NOT_LOG_MESSAGE'),broken_sink=True)

    async def test_broken_diagnostic_function_preserves_original_behavior(self):
        with patch.object(diag,'provider_failure',side_effect=RuntimeError('sink')):
            await self.run_failure(httpx.ReadTimeout('private'))

    async def test_provider_success_has_no_failure_diagnostic(self):
        body=fixture(); speech=AsyncMock(side_effect=[wrapper(body),wrapper(body)])
        with patch.object(audio.provider,'_get_client',return_value=NS(audio=NS(speech=NS(create=speech)))), patch.object(diag,'provider_failure') as failure:
            result=await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
        failure.assert_not_called(); self.assertIsInstance(result,bytes)
        self.assertEqual(speech.await_count,2)

    async def test_status_diagnostic_is_private_and_fixed(self):
        sink=await self.run_failure(status_error(openai.AuthenticationError,401))
        call=sink.call_args_list[0]
        rendered=call.args[0] % call.args[1:]
        for secret in ['DO_NOT_LOG',SCRIPT,'nova','onyx','session_id','user_id','material_id','Authorization','traceback']:
            self.assertNotIn(secret,rendered)
        self.assertIn('provider_failure_category=AUTHENTICATION',rendered)
        self.assertIn('provider_http_status_class=HTTP_4XX',rendered)


class PreservationTests(unittest.TestCase):
    def test_only_two_production_files_changed(self):
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/tts-provider-baseline.json').read_text())
        current={p.relative_to(root).as_posix():hashlib.sha256(without_speaking_quote(p.relative_to(root).as_posix(),without_tts_retry(p.relative_to(root).as_posix(),p.read_bytes()))).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (root/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        current=historical_inventory(current,before)
        changed={n for n in set(before)|set(current) if before.get(n)!=current.get(n)}
        self.assertEqual(changed,{'backend/app/services/listening_audio.py','backend/app/core/listening_tts_diagnostics.py'})

    def test_synthesis_ast_unchanged_when_only_observation_is_removed(self):
        root=Path(__file__).resolve().parents[2]
        original=ast.parse((root/'docs/tts-provider-before-listening_audio.py.txt').read_text())
        current=ast.parse(without_tts_retry('backend/app/services/listening_audio.py',(root/'backend/app/services/listening_audio.py').read_bytes()).decode())
        current.body=[n for n in current.body if not (isinstance(n,ast.Import) and ast.dump(n)==ast.dump(ast.parse('import time').body[0]))]
        class RemoveObservation(ast.NodeTransformer):
            def visit_For(self,node):
                self.generic_visit(node)
                if isinstance(node.target,ast.Tuple) and len(node.body)>2 and isinstance(node.body[1],ast.Assign) and ast.unparse(node.body[1].targets[0])=='provider_started':
                    wrapped=node.body[2]
                    expected=ast.parse('''try:
 response = await client.audio.speech.create(voice=voice, input=text, **arguments)
except Exception as error:
 try:
  observe.provider_failure(error, time.monotonic() - provider_started)
 except Exception:
  pass
 raise
''').body[0]
                    self_test.assertEqual(ast.dump(wrapped),ast.dump(expected))
                    node.body[1:3]=wrapped.body
                return node
        self_test=self
        current=RemoveObservation().visit(current)
        self.assertEqual(ast.dump(original),ast.dump(current))
