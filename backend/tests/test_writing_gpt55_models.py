"""Writing GPT-5.5 wire/configuration/privacy controls, no live provider proof."""
import asyncio
import io
import json
import logging
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
import httpx
from openai import AsyncOpenAI, APITimeoutError
from app.core.config import settings
from app.services import writing_models as models, writing_ai_first as ai, openai_service as provider
import test_writing_ai_first as fixtures
from test_writing_native_pdf import route, PDF, IDENT


class ModelTests(unittest.TestCase):
    def test_three_defaults_and_global_model_independence(self):
        for field in models.FIELDS.values():self.assertEqual(getattr(settings,field),'gpt-5.5')
        with patch.object(settings,'OPENAI_MODEL','unrelated-other-skills-model'):
            for role in models.FIELDS:self.assertEqual(models.model(role),'gpt-5.5')
            response,_,calls,_,_=route()
            self.assertEqual(response.status_code,200)
            self.assertEqual([p['model'] for p in calls],['gpt-5.5','gpt-5.5'])
            self.assertTrue(all(p['reasoning']=={'effort':'low'} for p in calls))
            result,calls,_=fixtures.SDKTests().run_case()
            self.assertTrue(ai.valid_saved(result.review))
            self.assertEqual(len(calls),1)
            self.assertEqual(calls[0]['model'],'gpt-5.5')

    def test_unapproved_overrides_fail_closed_for_each_role(self):
        for role,field in models.FIELDS.items():
            with patch.object(settings,field,'gpt-4o-mini'),self.assertRaises(RuntimeError):models.model(role)

    def test_actual_sdk_serializes_supported_chat_parameters(self):
        result,calls,_=fixtures.SDKTests().run_case()
        packet=calls[0]
        self.assertTrue(ai.valid_saved(result.review))
        self.assertEqual(packet['max_completion_tokens'],8000)
        self.assertEqual(packet['reasoning_effort'],'low')
        self.assertFalse(packet['store'])
        self.assertTrue(packet['response_format']['json_schema']['strict'])
        self.assertEqual(set(packet),{'model','messages','response_format','max_completion_tokens','reasoning_effort','store'})
        for unsupported in ('temperature','top_p','max_tokens','extra_body'):self.assertNotIn(unsupported,packet)

    def test_primary_valid_one_call_invalid_retry_two_and_terminal_transport_one(self):
        for invalid,outcome,count in ((0,'normal',1),(1,'normal',2),(2,'normal',2),(0,'http',1),(0,'timeout',1),(0,'refusal',1)):
            result,calls,_=fixtures.SDKTests().run_case(invalid=invalid,outcome=outcome)
            self.assertEqual(len(calls),count)
            self.assertTrue(all(p['model']=='gpt-5.5' for p in calls))


class PrivacyTests(unittest.IsolatedAsyncioTestCase):
    async def test_context_isolation_and_cleanup_after_exception(self):
        logger=logging.getLogger('openai._base_client');previous=logger.level
        captured=io.StringIO();handler=logging.StreamHandler(captured);logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        filters=tuple(logger.filters);ready=asyncio.Event();release=asyncio.Event()
        async def private():
            with models.private_request():
                ready.set();await release.wait();logger.debug('PRIVATE_PDF_AND_ANSWER_SENTINEL')
                raise ValueError('synthetic')
        async def unrelated():
            await ready.wait();logger.debug('UNRELATED_CONCURRENT_REQUEST_VISIBLE');release.set()
        try:
            await asyncio.gather(private(),unrelated(),return_exceptions=True)
            logger.debug('NORMAL_LOGGING_RESTORED')
            value=captured.getvalue()
            self.assertNotIn('PRIVATE_PDF_AND_ANSWER_SENTINEL',value)
            self.assertIn('UNRELATED_CONCURRENT_REQUEST_VISIBLE',value);self.assertIn('NORMAL_LOGGING_RESTORED',value)
            self.assertEqual(tuple(logger.filters),filters)
        finally:
            logger.removeHandler(handler);logger.setLevel(previous)

    async def test_sdk_debug_error_does_not_log_answer_pdf_key_or_token(self):
        logger=logging.getLogger('openai._base_client');previous=logger.level
        captured=io.StringIO();handler=logging.StreamHandler(captured);logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        answer='PRIVATE_STUDENT_ANSWER_SENTINEL';key='PRIVATE_API_KEY_SENTINEL';token='PRIVATE_TOKEN_SENTINEL'
        def respond(request):raise httpx.ReadTimeout('PRIVATE_PROVIDER_TEXT_SENTINEL',request=request)
        client=AsyncOpenAI(api_key=key,max_retries=0,default_headers={'X-Private-Test-Token':token},
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
        try:
            with self.assertRaises(APITimeoutError):
                await models.complete(client,component='evaluation',messages=[{'role':'user','content':answer}],
                    response_format={'type':'json_object'},output_tokens=8000)
            for private in (answer,key,token,'PRIVATE_PROVIDER_TEXT_SENTINEL','Request options'):
                self.assertNotIn(private,captured.getvalue())
        finally:
            await client.close();logger.removeHandler(handler);logger.setLevel(previous)


class PreservationTests(unittest.TestCase):
    def test_exact_model_delta_and_unknown_edits(self):
        import ast,hashlib
        from pathlib import Path
        import writing_gpt55_preservation_support as support
        root=Path(__file__).resolve().parents[2];support.verify(root)
        for name,pins in support.PINS.items():
            data=(root/name).read_bytes()
            self.assertEqual(hashlib.sha256(support.before_gpt55(name,data)).hexdigest(),pins[0])
            self.assertEqual(support.before_gpt55(name,data+b'\n#UNKNOWN'),data+b'\n#UNKNOWN')
            original=Path.read_bytes
            def changed(p):return data+b'\n#UNKNOWN' if p==root/name else original(p)
            with patch.object(Path,'read_bytes',changed),self.assertRaises(AssertionError):support.verify(root)
        # Canonical academic schema, rubric, predicates, prompt and readers are
        # identical ASTs; only the model constant and outbound evaluator changed.
        path='backend/app/services/writing_ai_first.py'
        before=ast.parse(support.previous(path));after=ast.parse(__import__('writing_answerability_preservation_support').before_answerability(path,(root/path).read_bytes()))
        def academic(tree):
            return {n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name!='evaluate'}
        self.assertEqual(academic(before),academic(after))

    def test_unknown_new_module_is_not_removed_from_inventory(self):
        import writing_gpt55_preservation_support as support
        name=next(iter(support.ADDED))
        self.assertEqual(support.inventory_before_gpt55({name:'0'*64}),{name:'0'*64})
        self.assertNotIn(name,support.inventory_before_gpt55(support.ADDED))

    def test_other_skill_sdk_calls_and_shared_functions_are_preserved(self):
        import ast
        from pathlib import Path
        import writing_gpt55_preservation_support as support
        name='backend/app/services/openai_service.py'
        root=Path(__file__).resolve().parents[2]
        old=ast.parse(support.previous(name));new=ast.parse((root/name).read_bytes())
        allowed={'generate_exercise','_evaluate_productive'}
        functions=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in allowed}
        self.assertEqual(functions(old),functions(new))
        # The old create calls remain byte-for-AST identical in the non-Writing
        # else branches. Writing-only branches call the separate model adapter.
        calls=lambda tree:sorted(ast.dump(n) for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='create')
        self.assertEqual(calls(old),calls(new))
