"""Actual Writing source-ID generation/route paths; synthetic SDK HTTP only."""
import ast
import hashlib
import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from app.services import writing_source as source, writing_task as task
from app.core import generation_diagnostics as diag
from app.core.writing_generation_diagnostics import source_failure, retry_instruction
import test_writing_envelope_diagnostics as transport
from writing_source_id_test_support import OFFERED_ID, create_fixture

IDENTITY = transport.IDENTITY
TOPICS = {
    'grammar': 'She studies.\nShe does not study.',
    'dialogue': 'Lina: Where is the meeting?\n\nOmar: In the library.\n\nLina: I will bring my notes.',
    'narrative': 'Mira visited a coastal village last spring. She explored the harbor with a local guide.',
    'procedure': 'First, wash the vegetables.\nNext, cut them carefully.\nFinally, mix them in a bowl.',
    'academic': 'Urban trees reduce surface temperatures. Their shade limits solar heating of paved areas.',
    'unicode': 'The café uses “fresh” tea.\r\nA co\u00adworker\treads a menu. They pay\u00a05 euros and discuss a ﬁlm.',
}


def candidate(identifier=OFFERED_ID):
    return {'objective':'Describe a relevant aspect of the lesson.',
        'requirements':['Explain one relevant detail using your own information.'], 'source_id':identifier}


def catalog(text=TOPICS['narrative'], level='B1', identity=IDENTITY):
    invocation=object()
    return source.build_catalog(text,level,identity,invocation=invocation),invocation


class CatalogTests(unittest.TestCase):
    def test_prechange_failure_synthetic_control_and_no_quote_fallback(self):
        # Independent old exact-copy predicate, not historical production execution.
        text='Mira visited the harbor.';changed='Mira went to the harbor.'
        self.assertEqual(text.find(changed),-1)
        value=candidate();value.pop('source_id');value['source_quote']=changed
        rows=transport.EnvelopeTests().reject(value,'CANDIDATE_FIELDS_INVALID',source=text)
        self.assertEqual(len(rows),2)

    def test_duplicate_text_has_distinct_occurrence_and_ids(self):
        text=TOPICS['narrative']+'\n\n'+TOPICS['narrative'];cat,token=catalog(text)
        self.assertEqual(len(cat.excerpts),2)
        first,second=cat.excerpts
        self.assertNotEqual(first.source_id,second.source_id)
        self.assertEqual(first.quote,second.quote);self.assertGreater(second.start,first.end)
        result=task.create(candidate(second.source_id),text,'B1',IDENTITY,catalog=cat,invocation=token)
        self.assertEqual(result['source']['start'],second.start)
        self.assertEqual(task.decode(task.encode(result)),result)

    def test_request_local_ids_and_immutable_copy(self):
        first,token=catalog();second,_=catalog()
        self.assertNotEqual(first.excerpts[0].source_id,second.excerpts[0].source_id)
        self.assertRegex(first.excerpts[0].source_id,r'^w_[0-9a-f]{32}$')
        offered=first.offered();offered[0]['text']='Changed synthetic text.'
        self.assertEqual(first.excerpts[0].quote,TOPICS['narrative'])
        with self.assertRaises(source.SourceCatalogError) as caught:
            source.resolve(first,second.excerpts[0].source_id,TOPICS['narrative'],'B1',IDENTITY,invocation=token)
        self.assertEqual(caught.exception.code,'SOURCE_ID_UNKNOWN')

    def test_catalog_has_no_global_lookup_or_durable_id(self):
        cat,token=catalog();row=cat.excerpts[0]
        saved=task.create(candidate(row.source_id),row.quote,'B1',IDENTITY,catalog=cat,invocation=token)
        self.assertEqual(set(saved['source']),{'sha256','quote','start','end'})
        self.assertNotIn(row.source_id,task.encode(saved));self.assertNotIn(row.source_id,json.dumps(task.public(saved)))
        self.assertNotIn(row.quote,repr(cat));self.assertNotIn(row.source_id,repr(row))

    def test_metadata_does_not_bridge_unrelated_spans(self):
        text='Title: Fixture\nAuthor: Test\nPage 1\n'+TOPICS['grammar']+'\nCopyright: Test\n'+TOPICS['academic']
        cat,_=catalog(text)
        self.assertEqual([r.quote for r in cat.excerpts],[TOPICS['grammar'],TOPICS['academic']])
        for row in cat.excerpts:self.assertEqual(text[row.start:row.end],row.quote)

    def test_limits_and_long_material(self):
        unit='Researchers compare local weather observations and discuss their findings. '*4
        text='\n\n'.join(unit.strip() for _ in range(45));cat,_=catalog(text)
        self.assertEqual(len(cat.excerpts),24)
        self.assertLessEqual(sum(len(r.quote) for r in cat.excerpts),12000)
        self.assertTrue(all(len(r.quote)<=1500 and r.end<=12000 for r in cat.excerpts))
        self.assertEqual(cat.digest,hashlib.sha256(text[:12000].encode()).hexdigest())

    def test_large_unit_is_segmented_at_exact_sentence_boundaries(self):
        oversized='An extended explanation contains connected ideas. '*40
        text=oversized+'\n\n'+TOPICS['grammar'];cat,_=catalog(text)
        self.assertEqual(cat.excerpts[-1].quote,TOPICS['grammar'])
        self.assertGreater(len(cat.excerpts),2)
        self.assertEqual(' '.join(r.quote for r in cat.excerpts[:-1]),oversized.strip())
        for row in cat.excerpts:
            self.assertLessEqual(len(row.quote),1500)
            self.assertEqual(text[row.start:row.end],row.quote)

    def test_exact_excerpt_size_boundary(self):
        text='A '+('x'*1497)+'.'
        self.assertEqual(len(text),1500)
        cat,_=catalog(text);self.assertEqual(cat.excerpts[0].quote,text)
        with self.assertRaises(source.SourceCatalogError):catalog(text+'x')

    def test_exact_window_end_with_complete_unit(self):
        prefix='Title: '+('x'*10491)+'\n\n'
        tail='A '+('y'*(12000-len(prefix)-3))+'.'
        text=prefix+tail
        self.assertEqual(len(text),12000)
        cat,_=catalog(text)
        self.assertEqual(cat.excerpts[0].quote,tail);self.assertEqual(cat.excerpts[0].end,12000)

    def test_numbers_negation_and_unicode_never_rewritten(self):
        text='Mira does not buy 5 books.\r\nShe pays 12.50 for café tea.\nThe co\u00adworker says “no”.'
        cat,token=catalog(text);row=cat.excerpts[0]
        self.assertEqual(row.quote,text)
        resolved=source.resolve(cat,row.source_id,text,'B1',IDENTITY,invocation=token)
        self.assertEqual(resolved['quote'],text)

    def test_synthetic_pdf_extraction_keeps_authoritative_offsets(self):
        from test_phase16e2a_security import fixture_pdf
        from app.services.pdf_service import _extract_text_from_bytes
        text=_extract_text_from_bytes(fixture_pdf()).text
        cat,token=catalog(text);row=cat.excerpts[0]
        resolved=source.resolve(cat,row.source_id,text,'B1',IDENTITY,invocation=token)
        self.assertEqual(text[resolved['start']:resolved['end']],resolved['quote'])

    def test_source_window_cut_tail_not_offered(self):
        prefix=TOPICS['grammar']+'\n\n'
        text=prefix+('x'*(12000-len(prefix)-12))+'\n\nTail start beyond window'
        cat,_=catalog(text)
        self.assertEqual([r.quote for r in cat.excerpts],[TOPICS['grammar']])

    def test_full_dialogue_across_blank_lines_keeps_context(self):
        cat,_=catalog(TOPICS['dialogue'])
        self.assertEqual(len(cat.excerpts),1);self.assertEqual(cat.excerpts[0].quote,TOPICS['dialogue'])

    def test_oversized_dialogue_is_not_split_into_lone_turns(self):
        text='\n\n'.join('Lina: We should discuss the complete plan and its consequences.' for _ in range(30))
        cat,_=catalog(text)
        self.assertGreater(len(cat.excerpts),1)
        for row in cat.excerpts:
            self.assertGreater(row.quote.count('Lina:'),1)
            self.assertLessEqual(len(row.quote),1500)
            self.assertEqual(text[row.start:row.end],row.quote)

    def test_id_collision_is_bounded_fail_closed(self):
        with patch.object(source.secrets,'token_hex',return_value='a'*32) as random:
            with self.assertRaises(source.SourceCatalogError):catalog(TOPICS['grammar']+'\n\n'+TOPICS['narrative'])
        self.assertEqual(random.call_count,5)

    def test_provenance_tamper_and_request_binding_rejected(self):
        text=TOPICS['narrative'];cat,token=catalog(text);row=cat.excerpts[0]
        corrupt=[replace(cat,digest='0'*64),replace(cat,binding=(*cat.binding[:3],'C2')),
            replace(cat,excerpts=(replace(row,quote='Fabricated detail.'),)),
            replace(cat,excerpts=(replace(row,start=True),)),
            replace(cat,excerpts=(replace(row,end=12001),)),replace(cat,excerpts=(row,row))]
        for bad in corrupt:
            with self.subTest(kind=corrupt.index(bad)),self.assertRaises(source.SourceCatalogError) as caught:
                source.resolve(bad,row.source_id,text,'B1',IDENTITY,invocation=token)
            self.assertEqual(caught.exception.code,'SOURCE_PROVENANCE_INVALID')
        for key in ('owner_id','material_id','action_id'):
            changed={**IDENTITY,key:'99999999-9999-4999-8999-999999999999'}
            with self.assertRaises(source.SourceCatalogError):source.resolve(cat,row.source_id,text,'B1',changed,invocation=token)
        for text_arg,level_arg,token_arg in [(text+' Changed.','B1',token),(text,'A1',token),(text,'B1',object())]:
            with self.assertRaises(source.SourceCatalogError):source.resolve(cat,row.source_id,text_arg,level_arg,IDENTITY,invocation=token_arg)


class GenerationTests(unittest.TestCase):
    def test_same_catalog_two_candidates_then_verifier_within_three_calls(self):
        bad=candidate('w_'+'0'*32)
        result,trace,_,saved,sent=transport.EnvelopeTests().route([bad,candidate()])
        self.assertEqual(result.status_code,200);self.assertEqual(len(sent),3);self.assertEqual(len(saved),1)
        catalogs=[json.loads(p['messages'][1]['content'])['source_catalog'] for p in sent[:2]]
        self.assertEqual(catalogs,[catalogs[0]]*2)
        self.assertIn('SOURCE_ID_UNKNOWN',sent[1]['messages'][-1]['content'])
        self.assertEqual(trace['provider_call_count'],3)
        self.assertEqual([r['reason_code'] for r in trace['writing_envelope_attempts']],['SOURCE_ID_UNKNOWN','ACCEPTED'])
        for row in catalogs[0]:
            self.assertNotIn(row['source_id'],json.dumps(trace));self.assertNotIn(row['text'],json.dumps(trace))
        persisted=task.decode(saved[0].args[1]['p_instruction'])
        self.assertEqual(result.json()['writing_task'],task.public(persisted))
        self.assertEqual(result.json()['question'],persisted['question'])
        self.assertEqual(set(persisted),task.FIELDS)

    def test_first_unknown_second_valid(self):
        result,trace,_,saved,sent=transport.EnvelopeTests().route([candidate('w_'+'0'*32),candidate()])
        self.assertEqual(result.status_code,200);self.assertEqual(len(sent),3);self.assertEqual(len(saved),1)
        self.assertEqual(trace['provider_call_count'],3)

    def test_foreign_request_id_exhausts_without_persistence(self):
        foreign,_=catalog(transport.harness.SOURCE)
        transport.EnvelopeTests().reject(candidate(foreign.excerpts[0].source_id),'SOURCE_ID_UNKNOWN')

    def test_no_source_quote_even_when_exact_or_combined_with_id(self):
        for include_id in (False,True):
            value=candidate();value['source_quote']=transport.harness.SOURCE
            if not include_id:value.pop('source_id')
            transport.EnvelopeTests().reject(value,'CANDIDATE_FIELDS_INVALID')

    def test_internal_provenance_mismatch_is_one_call_infrastructure_failure(self):
        foreign,_=catalog(transport.harness.SOURCE)
        with patch.object(source,'build_catalog',return_value=foreign):
            result,trace,_,saved,sent=transport.EnvelopeTests().route([candidate()])
        self.assertEqual(result.status_code,502);self.assertEqual(len(sent),1);self.assertEqual(saved,[])
        self.assertEqual(trace['writing_envelope_attempts'][0]['reason_code'],'SOURCE_PROVENANCE_INVALID')
        self.assertNotIn('writing_provider_failures',trace)

    def test_catalog_failure_and_retry_diagnostics_are_safe(self):
        trace=diag.Trace();trace.data['skill']='writing';token=diag._current.set(trace)
        try:
            source_failure('PRIVATE_VALUE');source_failure('SOURCE_CATALOG_EMPTY')
            self.assertNotIn('PRIVATE_VALUE',json.dumps(trace.data))
            self.assertEqual(trace.data['writing_source_failure']['reason_code'],'SOURCE_CATALOG_EMPTY')
            self.assertNotIn('PRIVATE_VALUE',retry_instruction('PRIVATE_VALUE'))
            self.assertNotIn('PRIVATE_VALUE',retry_instruction({'PRIVATE_VALUE':True}))
        finally:diag._current.reset(token)

    def test_old_pending_and_saved_envelope_need_no_catalog(self):
        saved=create_fixture(candidate(),TOPICS['narrative'],'B1',IDENTITY)
        session={'id':IDENTITY['action_id'],'student_id':IDENTITY['owner_id'],'material_id':IDENTITY['material_id']}
        with patch.object(task,'supabase_select',return_value=[]):self.assertIsNone(task.load(session,'Old question.','B1'))
        self.assertIsNone(task.decode('Old instructions.'))
        raw=task.encode(saved)
        with patch.object(source,'build_catalog',side_effect=AssertionError('Historical decode must not regenerate evidence')):
            self.assertEqual(task.decode(raw),saved)


def level_topic(level,topic):
    def test(self):
        # Both envelope construction and the real endpoint use each level;
        # the profile fixture, not the client request level, is authoritative.
        text=TOPICS[topic];saved=create_fixture(candidate(),text,level,IDENTITY)
        self.assertEqual(saved['source']['quote'],text);self.assertEqual(saved['level'],level)
        self.assertEqual(task.decode(task.encode(saved)),saved)
        result,trace,_,persisted,sent=transport.EnvelopeTests().route([candidate()],source=text,level=level)
        self.assertEqual(result.json()['level'],level)
        self.assertEqual(result.status_code,200);self.assertEqual(len(sent),2);self.assertEqual(len(persisted),1)
        packet=json.loads(sent[0]['messages'][1]['content'])
        self.assertNotIn('source',packet)
        self.assertEqual(set(packet),{'source_catalog','recent_questions','recent_scores'})
        self.assertEqual(packet['source_catalog'][0]['text'],text)
        self.assertNotIn('source_id',result.text)
    return test

for level in ('A1','A2','B1','B2','C1','C2'):
    for topic in TOPICS:setattr(GenerationTests,'test_material_'+level+'_'+topic,level_topic(level,topic))

def bad_id(value,reason):
    def test(self):
        packet=candidate(value)
        if reason=='SOURCE_ID_MISSING':packet.pop('source_id')
        transport.EnvelopeTests().reject(packet,reason)
    return test
for name,value,reason in [('missing',None,'SOURCE_ID_MISSING'),('null',None,'SOURCE_ID_INVALID'),
    ('list',[],'SOURCE_ID_INVALID'),('object',{},'SOURCE_ID_INVALID'),('number',3,'SOURCE_ID_INVALID'),
    ('bool',True,'SOURCE_ID_INVALID'),('empty','','SOURCE_ID_INVALID'),('long','x'*1501,'SOURCE_ID_INVALID'),
    ('format','E1','SOURCE_ID_INVALID'),('unknown','w_'+'0'*32,'SOURCE_ID_UNKNOWN')]:
    setattr(GenerationTests,'test_invalid_id_'+name,bad_id(value,reason))

def no_catalog(text):
    def test(self):
        result,trace,_,saved,sent=transport.EnvelopeTests().route([candidate()],source=text)
        self.assertEqual(result.status_code,422);self.assertEqual(sent,[]);self.assertEqual(saved,[])
        self.assertEqual(trace['provider_call_count'],0)
        if text.strip():self.assertEqual(trace['writing_source_failure']['reason_code'],'SOURCE_CATALOG_EMPTY')
    return test
for name,text in [('blank','  '),('metadata','Title: Test\nAuthor: Test\nPage 1'),
    ('artifact','[... text truncated ...]')]:
    setattr(GenerationTests,'test_zero_provider_'+name,no_catalog(text))


class PreservationTests(unittest.TestCase):
    def test_exact_approved_delta_and_unchanged_storage_and_diagnostics(self):
        from writing_v3_test_support import SOURCE_IDS,before_source_ids,ROOT
        self.assertEqual(set(SOURCE_IDS['changes']),{'backend/app/services/writing_source.py',
            'backend/app/services/writing_task.py','backend/app/core/writing_generation_diagnostics.py'})
        for name,item in SOURCE_IDS['changes'].items():
            from writing_grounding_preservation_support import without_grounding
            raw=without_grounding(name,(ROOT/name).read_bytes());self.assertEqual(hashlib.sha256(raw).hexdigest(),item['new'])
            old=before_source_ids(name,raw)
            if name.endswith('writing_source.py'):continue
            allowed={'create','generate'} if name.endswith('writing_task.py') else {'source_failure','retry_instruction'}
            def declarations(data):return {n.name:ast.dump(n) for n in ast.parse(data).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in allowed}
            self.assertEqual(declarations(raw),declarations(old))


if __name__=='__main__':unittest.main()
