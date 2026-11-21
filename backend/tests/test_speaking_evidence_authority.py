"""Synthetic evidence authority tests: no live database or provider."""
import ast
import asyncio
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch,AsyncMock
from app.services import speaking_source as source,speaking_generation as generation
from app.core import generation_diagnostics as diag
from test_speaking_s3 import SOURCE,TASK,decision

NEW_TASK={k:v for k,v in TASK.items() if k!='source_quote'}|{'evidence_id':'E1'}


def fake(outputs):
    call=AsyncMock(side_effect=[NS(choices=[NS(message=NS(content=json.dumps(v) if not isinstance(v,str) else v,refusal=None),finish_reason='stop')]) for v in outputs])
    return NS(chat=NS(completions=NS(create=call))),call


class CatalogTests(unittest.TestCase):
    def test_natural_prose_deterministic_exact_offsets(self):
        text='The garden has many green plants. They use sunlight to produce food and grow.'
        catalog=source.evidence_catalog(text)
        self.assertEqual(catalog,source.evidence_catalog(text));self.assertEqual(len(catalog),2)
        for item in catalog.values():self.assertEqual(text[item['start']:item['end']],item['quote'])
    def test_complete_dialogue_turns(self):
        text='Maya: I visit the garden every Monday morning.\nLeo: We can see the flowers near the gate.'
        catalog=source.evidence_catalog(text)
        self.assertEqual(len(catalog),2)
        self.assertEqual(catalog['E2']['quote'],'Leo: We can see the flowers near the gate.')
    def test_line_wraps_and_decimal_numbers_preserved(self):
        text='The ticket costs 12.50 dollars and includes\na guided visit to the garden.'
        catalog=source.evidence_catalog(text)
        self.assertEqual(catalog['E1']['quote'],text)
    def test_artifact_lines_break_prose_instead_of_stitching(self):
        text='The first incomplete fragment refers to\nCopyright protects the contents of this book.\nThe plants grow near the garden gate.'
        catalog=source.evidence_catalog(text)
        self.assertNotIn('first incomplete',catalog['E1']['quote'])
    def test_reject_artifacts_glossary_headings_and_fragments(self):
        for text in ['Copyright protects the text in this document.', 'The history of the English language',
            'Glossary: The meaning of words in the book.', 'Energy: The capacity to do useful work.',
            'References are listed in the final chapter.', 'We go.', 'The source is available at https://example.invalid.']:
            with self.subTest(text=text),self.assertRaises(ValueError):source.evidence_catalog(text)
    def test_limits_and_oversize_source(self):
        text=('The plants use sunlight to make their food. '*90)[:3990]
        catalog=source.evidence_catalog(text)
        self.assertLessEqual(len(catalog),24);self.assertLessEqual(sum(len(v['quote']) for v in catalog.values()),4000)
        self.assertTrue(all(len(v['quote'])<=800 for v in catalog.values()))
        for text in ['x'*4001, 'The '+('plants '*140)+'grow.']:
            with self.assertRaises(ValueError):source.evidence_catalog(text)
    def test_multiple_glossary_labels_are_not_dialogue(self):
        text='Energy: The capacity to do useful work.\nPhotosynthesis: The process that plants use to make food.'
        with self.assertRaises(ValueError):source.evidence_catalog(text)
    def test_server_resolves_verbatim_quote_and_private_snapshot(self):
        text='Plants use sunlight  to make food in their leaves! This process helps the plants grow.'
        catalog=source.evidence_catalog(text)
        prepared=source.prepare_evidence(NEW_TASK,text,'B1',catalog)
        self.assertEqual(prepared['quote'],catalog['E1']['quote'])
        self.assertEqual(prepared['context'][prepared['quote_start']:prepared['quote_end']],prepared['quote'])
        self.assertEqual(source.decode(source.encode(prepared),TASK['question'],'B1'),prepared)
        public=source.public_response({'skill':'speaking','level':'B1','question':TASK['question'],'instruction':source.encode(prepared)})
        self.assertEqual(public['instruction'],TASK['instruction'])
        for key in ['quote','evidence_id','evidence_catalog',source.PREFIX]:self.assertNotIn(key,json.dumps(public))
    def test_unknown_ids_no_normalization_or_mapping(self):
        for identifier in ['e1',' E1','E01','E99','PRIVATE_UNKNOWN_ID',None,1,[],{}]:
            with self.subTest(identifier=identifier),self.assertRaises(ValueError):
                source.prepare_evidence({**NEW_TASK,'evidence_id':identifier},SOURCE,'B1',source.evidence_catalog(SOURCE))
    def test_extra_provider_quote_and_arbitrary_fields_rejected(self):
        for change in [{'source_quote':TASK['source_quote']},{'other':'x'}]:
            with self.assertRaises(ValueError):source.prepare_evidence({**NEW_TASK,**change},SOURCE,'B1',source.evidence_catalog(SOURCE))
    def test_repeated_quote_ids_disambiguate_exact_offsets(self):
        text=SOURCE+' '+SOURCE;catalog=source.evidence_catalog(text)
        result=source.prepare_evidence({**NEW_TASK,'evidence_id':'E3'},text,'B1',catalog)
        self.assertEqual(result['quote'],TASK['source_quote']);self.assertGreater(result['quote_start'],0)
    def test_tampered_server_offsets_fail_closed(self):
        catalog=source.evidence_catalog(SOURCE);catalog['E1']['end']-=1
        with self.assertRaises(ValueError):source.prepare_evidence(NEW_TASK,SOURCE,'B1',catalog)


GEN_TASK={**NEW_TASK,'task_mode':'CONTEXT_EXPLANATION','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E2']}

class GenerationTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self,outputs,material=SOURCE,recent=None):
        client,call=fake(outputs)
        trace=diag.Trace();trace.note({'skill':'speaking'});token=diag._current.set(trace)
        try:
            with patch('app.services.openai_service._get_client',return_value=client) as setup:
                try:result=await generation.generate(material,'B1',recent or [],[]);outcome='accepted'
                except (ValueError,RuntimeError) as error:result=error;outcome=type(error).__name__
            return outcome,result,call,trace,setup
        finally:diag._current.reset(token)
    async def test_old_quote_copy_mismatch_now_reaches_semantic_without_fuzzy_matching(self):
        material=SOURCE.replace('sunlight to','sunlight  to').replace('leaves.','leaves!')
        with self.assertRaises(ValueError):source.prepare(TASK,material,'B1')
        outcome,result,call,trace,setup=await self.run_case([GEN_TASK,decision()],material)
        self.assertEqual(outcome,'accepted');self.assertEqual(call.await_count,2)
        self.assertEqual(result.speaking_provenance['quote'],'Plants use sunlight  to make food in their leaves!')
        setup.assert_called_once_with(max_retries=0,timeout=45.0)
        prompt=json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(prompt['evidence_catalog']['E1'],result.speaking_provenance['quote'])
        self.assertEqual(trace.data['attempts'][0]['speaking']['semantic_result'],'ACCEPTED')
    async def test_semantic_repair_bounded_four_calls(self):
        outcome,_,call,trace,_=await self.run_case([GEN_TASK,decision(failed='task_grounded',reason='UNGROUNDED'),GEN_TASK,decision()])
        self.assertEqual(outcome,'accepted');self.assertEqual(call.await_count,4)
        self.assertEqual([c['call_kind'] for c in trace.data['speaking']['calls']],['GENERATION','TASK_VERIFIER']*2)
    async def test_every_semantic_check_still_rejects(self):
        from app.services.speaking_semantics import TASK_CHECKS
        for check in TASK_CHECKS:
            outcome,_,call,_,_=await self.run_case([GEN_TASK,decision(failed=check,reason='UNCERTAIN')]*2)
            self.assertEqual(outcome,'ValueError');self.assertEqual(call.await_count,4)
    async def test_invalid_id_repair_three_calls(self):
        outcome,_,call,trace,_=await self.run_case([{**GEN_TASK,'evidence_id':'PRIVATE_INVALID'},GEN_TASK,decision()])
        self.assertEqual(outcome,'accepted');self.assertEqual(call.await_count,3)
        first=trace.data['attempts'][0]['speaking']
        self.assertEqual(first['rejection_category'],'EVIDENCE_ID_INVALID');self.assertFalse(first['evidence_id_valid'])
        self.assertNotIn('PRIVATE_INVALID',json.dumps(trace.data))
    async def test_two_bad_ids_or_malformed_json_exhaust_two_calls(self):
        for outputs in [[{**GEN_TASK,'evidence_id':'E99'}]*2,['{','{'],['{"x":1,"x":2}']*2]:
            outcome,_,call,_,_=await self.run_case(outputs)
            self.assertEqual(outcome,'ValueError');self.assertEqual(call.await_count,2)
    async def test_malformed_verifier_fails_no_additional_call(self):
        for value in ['{',{'candidate_index':99}]:
            outcome,_,call,_,_=await self.run_case([GEN_TASK,value])
            self.assertEqual(outcome,'RuntimeError');self.assertEqual(call.await_count,2)
    async def test_empty_catalog_zero_client_setup(self):
        for material in ['Page 1','The history of the garden includes many plants and flowers without a complete ending']:
            outcome,_,call,_,setup=await self.run_case([],material)
            self.assertEqual(outcome,'ValueError');self.assertEqual(call.await_count,0);setup.assert_not_called()
    async def test_trace_counts_only_no_source_evidence_or_provider_text(self):
        outcome,result,_,trace,_=await self.run_case([GEN_TASK,decision()])
        self.assertEqual(outcome,'accepted')
        record=trace.data['attempts'][0]['speaking']
        self.assertTrue(record['evidence_id_valid']);self.assertEqual(record['selected_evidence_index'],1)
        self.assertEqual(trace.data['speaking']['catalog_item_count'],2)
        serialized=json.dumps(trace.data)
        for private in [SOURCE,TASK['source_quote'],TASK['question'],TASK['instruction'],TASK['expected_response_context']]:self.assertNotIn(private,serialized)


class PreservationTests(unittest.TestCase):
    def test_production_scope_frozen_except_evidence_authority_and_verifier_hardening(self):
        root=Path(__file__).resolve().parents[2]
        allowed={'backend/app/services/speaking_source.py','backend/app/services/speaking_generation.py','backend/app/core/generation_diagnostics.py','backend/app/services/speaking_semantics.py'}
        tracked=subprocess.check_output(['git','ls-tree','-r','--name-only','7ccfed9','--','backend/app','frontend/src','supabase'],cwd=root,text=True).splitlines()
        for name in tracked:
            if name in allowed:continue
            raw=subprocess.check_output(['git','show','7ccfed9:'+name],cwd=root)
            if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
                import hashlib
                self.assertIn(hashlib.sha256((root/name).read_bytes()).hexdigest().encode(),raw)
                continue
            from speaking_transcription_test_support import before_media
            self.assertEqual(raw.replace(b'\r\n',b'\n'),before_media(name,(root/name).read_bytes()).replace(b'\r\n',b'\n'),name)
    def test_legacy_and_snapshot_functions_unchanged(self):
        root=Path(__file__).resolve().parents[2]
        old=subprocess.check_output(['git','show','7ccfed9:backend/app/services/speaking_source.py'],cwd=root,text=True)
        def functions(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
        before=functions(old);after=functions(__import__('speaking_native_preservation_support').before_native('backend/app/services/speaking_source.py',(root/'backend/app/services/speaking_source.py').read_bytes()))
        for name in ['usable_source','text','encode','decode']:self.assertEqual(before[name],after[name],name)


if __name__=='__main__':unittest.main()
