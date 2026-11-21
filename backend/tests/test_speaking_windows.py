from speaking_native_preservation_support import request_before_native
"""Current production window/retry tests with blocked, mocked external calls."""
import ast
import copy
import hashlib
import json
from types import ModuleType, SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from app.services import speaking_task as task, speaking_generation as generation, speaking_source as source
from app.services import speaking_semantics as semantics
from test_speaking_s3 import decision, client
from test_speaking_repeat import FIRST, NEGATIVE, THIN
from test_speaking_window_reproduction import LONG, MATERIAL, WIDE
from architecture_repair_test_support import ROOT, MANIFEST, before_architecture


def catalog(text,units):
    result={};pos=0
    for i,unit in enumerate(units):
        pos=text.index(unit,pos);result[f'E{i+1}']={'start':pos,'end':pos+len(unit),'quote':unit};pos+=len(unit)
    return result


def grounded(packet):
    ids=packet['allowed_context_evidence_ids'][:4]
    return WIDE|{'evidence_id':ids[0],'context_evidence_ids':ids}


class WindowTests(unittest.TestCase):
    def test_all_offered_subsets_use_canonical_builder(self):
        cat=source.evidence_catalog(LONG,observe=False)
        windows=task.feasible_windows(LONG,cat)
        self.assertGreater(len(windows),1)
        for window in windows:
            self.assertLessEqual(len(window['context']),1200);self.assertIn(window['context'],LONG)
            for i,left in enumerate(window['ids']):
                for right in window['ids'][i:]:
                    ids=[left] if left==right else [left,right]
                    text,start,end,_=task._build_context(LONG,cat,ids)
                    self.assertLessEqual(len(text),1200)
                    self.assertGreaterEqual(start,window['start']);self.assertLessEqual(end,window['end'])
                    for key in ids:self.assertIn(cat[key]['quote'],text)

    def test_exact_character_boundaries(self):
        for size in (1199,1200,1201):
            opening='Anna studies English every morning and reviews useful notes '
            a=opening+'x'*(600-len(opening)-1)+'.'
            b=opening+'x'*(size-601-len(opening)-1)+'.'
            text=a+' '+b
            cat=source.evidence_catalog(text,observe=False)
            self.assertEqual(len(cat),2)
            self.assertEqual(len(text),size)
            windows=task.feasible_windows(text,cat)
            self.assertEqual(any(w['ids']==['E1','E2'] for w in windows),size<=1200)
            if size>1200:
                with self.assertRaises(task._ContextFailure):task._build_context(text,cat,['E1','E2'])

    def test_antecedents_cannot_escape_window_or_be_dropped(self):
        a='Anna '+('plans useful daily activities '*22).rstrip()+'.'
        b='The student '+('prepares useful daily activities '*22).rstrip()+'.'
        c='She studies English every day and discusses the schedule.'
        text=' '.join([a,b,c]);cat=catalog(text,[a,b,c])
        self.assertLess(len(c),1200)
        with self.assertRaises(task._ContextFailure) as error:task._build_context(text,cat,['E3'])
        self.assertEqual(error.exception.category,'CONTEXT_TOO_LONG')
        self.assertTrue(error.exception.facts['antecedent_expansion_used'])
        self.assertFalse(any('E3' in w['ids'] for w in task.feasible_windows(text,cat)))

    def test_no_feasible_window_artifact_and_bad_offsets(self):
        text='Teacher note: This material is for teachers only.';cat=catalog(text,[text])
        self.assertEqual(task.feasible_windows(text,cat),[]);self.assertIsNone(task.planned_window(text,cat))
        text='Anna studies English every morning before school.';cat=catalog(text,[text]);cat['E1']['quote']='Not the source.'
        self.assertEqual(task.feasible_windows(text,cat),[])


class GenerationTests(unittest.IsolatedAsyncioTestCase):
    async def run_dynamic(self,first=FIRST,negative=NEGATIVE,material=MATERIAL):
        packets=[];count=0
        async def create(**kwargs):
            nonlocal count
            count+=1
            is_task='cefr_expectations' in json.loads(kwargs['messages'][1]['content']) and 'evidence_catalog' in json.loads(kwargs['messages'][1]['content'])
            if is_task:
                packet=json.loads(kwargs['messages'][1]['content']);packets.append(packet)
                value=first if len(packets)==1 else grounded(packet)
            else:value=negative if len(packets)==1 else decision()
            return NS(choices=[NS(message=NS(content=json.dumps(value)),finish_reason='stop')])
        call=AsyncMock(side_effect=create);fake=NS(chat=NS(completions=NS(create=call)))
        with patch.object(generation.provider,'_get_client',return_value=fake) as setup:
            result=await generation.generate(material,'B1',[],[])
        self.assertEqual(setup.call_args.kwargs,{'max_retries':0,'timeout':45.0})
        return result,packets,call

    async def test_real_shaped_retry_now_uses_feasible_alternate(self):
        result,packets,call=await self.run_dynamic()
        self.assertEqual(call.await_count,4);self.assertEqual(len(packets),2)
        self.assertEqual(packets[1]['retry_constraints']['reason'],'UNANSWERABLE')
        self.assertNotEqual(packets[0]['source'],packets[1]['source'])
        context=result.speaking_provenance['public_context']
        self.assertLessEqual(len(context),1200);self.assertIn(context,LONG)
        for key in packets[1]['allowed_context_evidence_ids'][:4]:self.assertIn(packets[1]['evidence_catalog'][key],context)

    async def test_unsupported_fact_has_fixed_retry_and_still_verifies(self):
        negative=decision(failed='no_unsupported_source_claim',reason='UNSUPPORTED_FACT')
        _,packets,call=await self.run_dynamic(negative=negative)
        self.assertEqual(packets[1]['retry_constraints']['reason'],'UNSUPPORTED_FACT')
        self.assertEqual(call.await_count,4)

    async def test_outside_window_and_two_failures_never_verify(self):
        for candidate in (WIDE,WIDE|{'evidence_id':'E7','context_evidence_ids':['E7']}):
            fake,call=client([candidate,candidate])
            with patch.object(generation.provider,'_get_client',return_value=fake):
                with self.assertRaises(ValueError):await generation.generate(LONG,'B1',[],[])
            self.assertEqual(call.await_count,2)

    async def test_invalid_task_and_insufficient_evidence_plans(self):
        for first,negative,reason in [
            (FIRST,decision(failed='evidence_supports_task',reason='UNGROUNDED'),'INSUFFICIENT_EVIDENCE'),
            ({'malformed':'candidate'},NEGATIVE,'INVALID_TASK')]:
            # For malformed local data no verifier call is consumed on attempt 1.
            packets=[];replies=iter([negative,decision()])
            async def create(**kwargs):
                packet=json.loads(kwargs['messages'][1]['content'])
                if 'evidence_catalog' in packet:
                    packets.append(packet)
                    value=first if len(packets)==1 else grounded(packet)
                else:value=next(replies) if reason!='INVALID_TASK' else decision()
                return NS(choices=[NS(message=NS(content=json.dumps(value)),finish_reason='stop')])
            call=AsyncMock(side_effect=create);fake=NS(chat=NS(completions=NS(create=call)))
            # Local INVALID_TASK retains the current source; use a rich source.
            material=MATERIAL if reason!='INVALID_TASK' else LONG
            with patch.object(generation.provider,'_get_client',return_value=fake):await generation.generate(material,'B1',[],[])
            self.assertEqual(packets[1]['retry_constraints']['reason'],reason)
            self.assertEqual(call.await_count,4 if reason!='INVALID_TASK' else 3)

    async def test_oversized_retry_is_strictly_narrower(self):
        packets=[]
        async def create(**kwargs):
            packet=json.loads(kwargs['messages'][1]['content'])
            if 'evidence_catalog' in packet:
                packets.append(packet);value=WIDE if len(packets)==1 else grounded(packet)
            else:value=decision()
            return NS(choices=[NS(message=NS(content=json.dumps(value)),finish_reason='stop')])
        call=AsyncMock(side_effect=create);fake=NS(chat=NS(completions=NS(create=call)))
        with patch.object(generation.provider,'_get_client',return_value=fake):await generation.generate(LONG,'B1',[],[])
        self.assertEqual(call.await_count,3)
        self.assertEqual(packets[1]['retry_constraints']['reason'],'CONTEXT_TOO_LONG')
        self.assertLess(len(packets[1]['source']),len(packets[0]['source']))

    async def test_no_window_only_allows_genuine_self_contained(self):
        fake,call=client([FIRST,decision()])
        with patch.object(generation,'planned_window',return_value=None),patch.object(generation.provider,'_get_client',return_value=fake):
            result=await generation.generate(THIN,'B1',[],[])
        self.assertIsNone(result.speaking_provenance['public_context'])
        packet=json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertFalse(packet['context_grounded_allowed']);self.assertEqual(packet['allowed_context_evidence_ids'],[])

    async def test_first_candidate_valid_and_cefr_payload(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            fake,call=client([FIRST,decision()])
            with patch.object(generation.provider,'_get_client',return_value=fake):result=await generation.generate(THIN,level,[],[])
            self.assertIsNone(result.speaking_provenance['public_context']);self.assertEqual(call.await_count,2)
            self.assertEqual(json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])['level'],level)

    async def test_feedback_verifier_request_is_byte_equivalent(self):
        name='backend/app/services/speaking_semantics.py';old=ModuleType('task_start_semantics')
        exec(compile(before_architecture(name,(ROOT/name).read_bytes()),'<task-start-semantics>','exec'),old.__dict__)
        requests=[]
        for module in (old,semantics):
            fake,call=client([decision('feedback')])
            self.assertTrue(await module.verify(fake,'feedback',{'transcript':'Synthetic test transcript.'}))
            requests.append(call.await_args.kwargs)
        self.assertEqual(request_before_native(requests[0]),request_before_native(requests[1]))

    async def test_task_policy_distinguishes_mixed_comparison_and_keeps_gates(self):
        fake,call=client([decision()])
        self.assertTrue(await semantics.verify_task(fake,{'student_view':{'prompt':'Compare a source routine and your own routine.'}},{}))
        policy=call.await_args.kwargs['messages'][0]['content']
        for phrase in ('only the source-dependent side requires factual support','learner supplies their own personal side',
                       'BOTH source-dependent comparison sides','MUST be false','cefr_suitable'):
            self.assertIn(phrase,policy)


class PreservationTests(unittest.TestCase):
    def test_raw_production_inventory_and_non_target_functions(self):
        actual={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for part in ('backend/app','frontend/src','supabase') for p in (ROOT/part).rglob('*')
                if p.is_file() and '__pycache__' not in p.parts}
        expected={name:digest for name,digest in MANIFEST['baseline'].items() if name.startswith(('backend/app/','frontend/src/','supabase/'))}
        expected.update({name:item['new'] for name,item in MANIFEST['changes'].items()});expected.update(MANIFEST['added'])
        from four_skill_test_support import EVIDENCE
        expected.update({name:digest for name,digest in EVIDENCE['production'].items() if name.startswith('supabase/.temp/')})
        self.assertEqual(actual,expected)
        for name in ('backend/app/services/openai_service.py','backend/app/services/learning_review.py','backend/app/services/speaking_semantics.py'):
            from generalization_remediation_test_support import before_remediation
            raw=(ROOT/name).read_bytes();old=ast.parse(before_architecture(name,raw));new=ast.parse(before_remediation(name,raw))
            funcs=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
            allowed={'_evaluate_productive','parse_corrective_feedback','stored_review','_verify'}
            self.assertEqual({k:v for k,v in funcs(old).items() if k not in allowed},
                             {k:v for k,v in funcs(new).items() if k not in allowed})


if __name__=='__main__':unittest.main()
