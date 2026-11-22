"""Contract/transport tests only: synthetic verdicts do not prove model quality."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.services import speaking_structured_feedback as structured
from app.services import speaking_feedback, speaking_semantics as semantic
from app.services import speaking_source, speaking_state
from app.services.learning_review import CRITERIA
from speaking_structured_test_support import candidate, repeated
from test_speaking_s3 import decision


def reply(data, finish='stop', refusal=None):
    return NS(choices=[NS(finish_reason=finish,message=NS(content=json.dumps(data),refusal=refusal))])


class Fixture:
    """Dynamic provider mock uses the exact backend-issued catalog from request."""
    def __init__(self, text, findings=(), judgments=(), mutate=None, envelope=None):
        self.text=text;self.findings=findings;self.judgments=list(judgments);self.mutate=mutate;self.envelope=envelope
        self.call=AsyncMock(side_effect=self.respond);self.client=NS(chat=NS(completions=NS(create=self.call)),close=AsyncMock())
        self.source=speaking_source.BoundSource({'student_visible_context':'A synthetic lesson about learning.'},
            {'action_id':'77777777-7777-4777-8777-777777777777','version':3})

    async def respond(self, **kwargs):
        if kwargs['response_format']['json_schema']['name']=='ulex_speaking_feedback_verdict':
            if self.envelope is not None:return self.envelope
            return reply(self.judgments.pop(0) if self.judgments else decision('feedback'))
        payload=json.loads(kwargs['messages'][1]['content'])
        catalog=structured.evidence.Catalog(self.text,tuple(structured.evidence.Span(**r) for r in payload['transcript_evidence']))
        data,_=candidate(self.text,self.findings,catalog)
        if self.mutate:self.mutate(data)
        return reply(data)

    def evaluate(self,level='B1'):
        with patch('app.services.openai_service._get_client',return_value=self.client) as factory:
            try:return asyncio.run(speaking_feedback.evaluate('Explain the lesson.',self.text,level,self.source))
            finally:
                factory.assert_called_once_with(max_retries=0,timeout=60.0)
                self.client.close.assert_awaited_once()


class ParserTests(unittest.TestCase):
    def test_all_six_levels_and_zero_one_five_ten_twenty_findings(self):
        # Wire/representation matrix; semantic scores are supplied, not assessed here.
        for level in semantic.CEFR:
            for count in (0,1,5,10,20):
                with self.subTest(level=level,count=count):
                    text,items=repeated(count);f=Fixture(text,items);result=f.evaluate(level)
                    meta=result.speaking_corrections
                    self.assertEqual(len(meta['items']),count)
                    self.assertEqual(len({r['id'] for r in meta['items']}),count)
                    self.assertEqual(result.score,55)
                    self.assertEqual([r['score'] for r in result.review['criteria_reviews']],[60,50,50,60])
                    self.assertEqual(meta['semantic_status'],structured.STATUS)
                    self.assertEqual(meta['legacy_projection']['represented_findings'],int(count>0))
                    self.assertEqual(f.call.await_count,2)
                    verifier=json.loads(f.call.await_args_list[1].kwargs['messages'][1]['content'])
                    self.assertEqual(verifier['structured_corrections']['items'],meta['items'])
                    self.assertEqual(verifier['transcript'],text)
                    for call in f.call.await_args_list:
                        self.assertEqual(call.kwargs['model'],'gpt-5.5')
                        self.assertTrue(call.kwargs['response_format']['json_schema']['strict'])
                    self.assertEqual([c.kwargs['max_completion_tokens'] for c in f.call.await_args_list],[4000,1600])
                    self.assertEqual(json.loads(f.call.await_args_list[0].kwargs['messages'][1]['content'])['level'],level)

    def test_server_builds_the_breakdown_and_total_from_one_score_per_criterion(self):
        text = 'I described the problem and gave one reason for my recommendation.'
        data, catalog = candidate(text, scores=(81, 81, 80, 80))
        schema = structured.response_format(catalog)['json_schema']['schema']
        self.assertNotIn('score', schema['properties'])
        self.assertNotIn('score_breakdown', schema['properties'])
        normalized, _, _ = structured.resolve(data, text, catalog)
        self.assertEqual(normalized['score_breakdown'], dict(zip(CRITERIA, (81, 81, 80, 80), strict=True)))
        self.assertEqual(normalized['score'], 81)
        data['criteria_reviews'][0]['score'] = True
        from app.services.learning_review import SpeakingScoreInvalid
        with self.assertRaises(SpeakingScoreInvalid):
            structured.resolve(data, text, catalog)

    def test_repeated_occurrences_same_span_overlap_and_stable_ids(self):
        text='She go to school and saya belajar English. She go home.'
        findings=[{'original':'She go'},{'original':'go','suggestion':'goes','start':4},
            {'original':'She go','explanation':'Use a singular verb with this subject.'},
            {'original':'saya belajar','suggestion':'I study','category':'MIXED_LANGUAGE',
             'explanation':'Use English for this phrase.'},
            {'original':'She go','start':text.rindex('She go')}]
        data,catalog=candidate(text,findings);_,review,meta=structured.resolve(data,text,catalog)
        self.assertEqual(len(meta['items']),5)
        self.assertEqual(meta['items'][0]['start'],meta['items'][2]['start'])
        self.assertNotEqual(meta['items'][0]['id'],meta['items'][2]['id'])
        self.assertNotEqual(meta['items'][0]['id'],meta['items'][4]['id'])
        self.assertEqual(meta['items'][3]['criterion'],'vocabulary')
        data['correction_report']['items'].reverse()
        _,_,reverse=structured.resolve(data,text,catalog)
        self.assertEqual({r['id'] for r in meta['items']},{r['id'] for r in reverse['items']})
        for row in meta['items']:self.assertEqual(text[row['start']:row['end']],row['original'])
        self.assertEqual(len(review['criteria_reviews']),4)

    def test_unicode_emoji_crlf_and_whitespace_are_not_rewritten(self):
        text='😀 Élodie says: She  go\r\nto school. 李明 listens. She  go home.'
        findings=[{'original':'She  go\r\nto','suggestion':'She goes\r\nto'},
                  {'original':'She  go','start':text.rindex('She  go')}]
        data,catalog=candidate(text,findings);_,_,meta=structured.resolve(data,text,catalog)
        first=meta['items'][0]
        self.assertEqual(first['start'],text.index('She  go'))
        self.assertEqual(first['end']-first['start'],len(first['original']))
        self.assertNotEqual(first['start'],len(text[:first['start']].encode('utf-16-le'))//2)
        self.assertEqual(catalog.answer,text)
        self.assertIn('\r\n',first['original'])

    def test_window_boundary_and_maximum_transcript_preserve_all_spans(self):
        for prefix in (175,198,199,200,331):
            text='a'*prefix+' She go to school. '+'b'*400
            data,catalog=candidate(text,[{'original':'She go to school.'}]);_,_,meta=structured.resolve(data,text,catalog)
            self.assertEqual(meta['items'][0]['start'],prefix+1)
        text='x'*10000;catalog=structured.catalog_for(text)
        self.assertLess(len(catalog.spans),128)
        for start in range(0,len(text)-64+1):
            self.assertTrue(any(s.start<=start and start+64<=s.end for s in catalog.spans))
        for bad in ('', ' '*300,'x'*10001):
            with self.assertRaises(structured.InvalidCorrections):structured.catalog_for(bad)

    def test_twenty_is_not_silently_truncated_and_partial_is_explicit(self):
        text,items=repeated(21);data,catalog=candidate(text,items)
        with self.assertRaises(structured.InvalidCorrections):structured.resolve(data,text,catalog)
        data['correction_report']['items'].pop()
        data['correction_report'].update(status='PARTIAL',limitation='OUTPUT_LIMIT')
        _,_,meta=structured.resolve(data,text,catalog)
        self.assertEqual(meta['coverage'],dict(status='PARTIAL',limitation='OUTPUT_LIMIT',returned_count=20))
        schema=structured.response_format(catalog)['json_schema']['schema']
        self.assertEqual(schema['properties']['correction_report']['properties']['items']['maxItems'],20)
        data['correction_report']['limitation']=None
        with self.assertRaises(structured.InvalidCorrections):structured.resolve(data,text,catalog)

    def test_unverified_offsets_contexts_and_malformed_fields_fail_closed(self):
        text='She go to school.';base,catalog=candidate(text,[{'original':'She go'}])
        variants=[{'occurrence':False},{'occurrence':1},{'context_id':'other-session'},
                  {'original':'She goes'},{'original':''},{'suggestion':'She go'},
                  {'start':0},{'category':'PRONUNCIATION'},{'confidence':.99},{'timestamp':1}]
        for change in variants:
            with self.subTest(change=change):
                data=copy.deepcopy(base);data['correction_report']['items'][0].update(change)
                with self.assertRaises(structured.InvalidCorrections):structured.resolve(data,text,catalog)
        data=copy.deepcopy(base);data['correction_report']['items']*=2
        with self.assertRaises(structured.InvalidCorrections):structured.resolve(data,text,catalog)
        with self.assertRaises(structured.InvalidCorrections):structured.resolve(base,text+' changed',catalog)

    def test_all_generated_findings_are_checked_for_acoustic_claims(self):
        text,items=repeated(20);data,catalog=candidate(text,items)
        data['correction_report']['items'][-1]['explanation']='Improve your pronunciation.'
        with self.assertRaisesRegex(ValueError,'audio assessment'):structured.resolve(data,text,catalog)
        text='She go to school.'
        data,catalog=candidate(text,[{'original':'She go','kind':'IMPROVEMENT'}])
        _,review,meta=structured.resolve(data,text,catalog)
        self.assertTrue(all(r['issue'] is None for r in review['criteria_reviews']))
        self.assertEqual(meta['items'][0]['kind'],'IMPROVEMENT')

    def test_suggestion_is_local_and_no_auto_apply_or_transcript_rewrite(self):
        text='She go to school and saya belajar English.'
        data,catalog=candidate(text,[{'original':'She go'},{'original':'saya belajar','category':'MIXED_LANGUAGE',
            'suggestion':'I study','explanation':'Use an English expression for this phrase.'}])
        snapshot=copy.deepcopy(data);structured.resolve(data,text,catalog)
        self.assertEqual(data,snapshot);self.assertEqual(catalog.answer,text)
        self.assertIn('never auto-applied',structured.CONTRACT)

    def test_grammar_vocabulary_mixed_language_remain_separate_rubric_findings(self):
        text='She go home. I make homework and saya belajar English.'
        findings=[{'original':'She go'},
            {'original':'make homework','category':'VOCABULARY','suggestion':'do homework',
             'explanation':'Use do with homework.'},
            {'original':'saya belajar','category':'MIXED_LANGUAGE','suggestion':'I study',
             'explanation':'Express this phrase in English.'}]
        data,catalog=candidate(text,findings);_,review,meta=structured.resolve(data,text,catalog)
        self.assertEqual([r['category'] for r in meta['items']],['GRAMMAR','VOCABULARY','MIXED_LANGUAGE'])
        self.assertEqual([r['criterion'] for r in meta['items']],['grammar','vocabulary','vocabulary'])
        self.assertEqual(set(r['criterion'] for r in review['criteria_reviews']),set(CRITERIA))
        self.assertEqual([r['score'] for r in review['criteria_reviews']],[60,50,50,60])

    def test_unknown_stt_words_use_partial_context_without_fabricated_metadata(self):
        text='I said [unclear] near the garden.';data,catalog=candidate(text)
        data['correction_report'].update(status='PARTIAL',limitation='INSUFFICIENT_CONTEXT')
        _,_,meta=structured.resolve(data,text,catalog)
        self.assertEqual(meta['items'],[]);self.assertEqual(meta['basis'],'SERVER_TRANSCRIPT_TEXT_ONLY')
        self.assertEqual(meta['coverage']['limitation'],'INSUFFICIENT_CONTEXT')
        self.assertNotIn('confidence',meta);self.assertNotIn('timestamp',meta)


class VerifierTests(unittest.TestCase):
    def test_semantic_negative_controls_reach_verifier_and_never_return_result(self):
        controls=[('praise_supported','UNSUPPORTED_PRAISE','Excellent pronunciation.'),
                  ('corrections_real','INVALID_CORRECTION','She avoids'),
                  ('no_invented_error','INVENTED_ERROR','She attends'),
                  ('transcript_faithful','UNSUPPORTED_FACT','She stayed'),
                  ('english_suitable','NON_ENGLISH','She goes')]
        for check,reason,suggestion in controls:
            with self.subTest(reason=reason):
                # Acoustic-specific negative is tested locally above; this case
                # uses unsupported *non-acoustic* praise to reach the verifier.
                text='She go to school and saya belajar English.'
                f=Fixture(text,[{'original':'She go','suggestion':suggestion if reason!='UNSUPPORTED_PRAISE' else 'She goes'}],
                    judgments=[decision('feedback',check,reason)]*2)
                if reason=='UNSUPPORTED_PRAISE':
                    def praise(data):
                        data['strengths']=['You gave a detailed explanation of the topic.']
                        # Bind an exact context; provenance alone cannot validate praise.
                        key=data['correction_report']['items'][0]['context_id']
                        data['correction_report']['strength_evidence']=[key]
                    f.mutate=praise
                with self.assertRaises(ValueError):f.evaluate()
                self.assertEqual(f.call.await_count,4)
                repair=f.call.await_args_list[2].kwargs['messages'][-1]['content']
                self.assertIn(reason,repair);self.assertIn('structured',repair.lower())

    def test_stt_uncertainty_and_missing_mixed_language_are_not_overridden(self):
        for failed in ('no_invented_error','english_suitable'):
            f=Fixture('She go and saya belajar English.',judgments=[decision('feedback',failed,'UNCERTAIN')]*2)
            with self.assertRaises(ValueError):f.evaluate('C2')
            self.assertEqual(f.call.await_count,4)
            policy=f.call.await_args_list[1].kwargs['messages'][0]['content']
            self.assertIn('FULL transcript',policy);self.assertIn('STT uncertainty',policy)
            self.assertIn('including repeated occurrences',policy)

    def test_twentieth_finding_negative_verdict_is_enforced(self):
        text,items=repeated(20);items[-1].update(suggestion='She never attends',explanation='Change the verb.')
        f=Fixture(text,items,judgments=[decision('feedback','corrections_real','INVALID_CORRECTION')]*2)
        with self.assertRaises(ValueError):f.evaluate('C2')
        for call in (f.call.await_args_list[1],f.call.await_args_list[3]):
            packet=json.loads(call.kwargs['messages'][1]['content'])
            self.assertEqual(len(packet['structured_corrections']['items']),20)
            self.assertEqual(packet['structured_corrections']['items'][-1]['suggestion'],'She never attends')

    def test_exact_quote_is_not_proof_of_error_or_permission_to_change_facts(self):
        text='She goes to school.'
        for suggestion,check,reason in [('She go','no_invented_error','INVENTED_ERROR'),
            ('She never goes','corrections_real','INVALID_CORRECTION')]:
            with self.subTest(suggestion=suggestion):
                items=[{'original':'She goes','suggestion':suggestion,'explanation':'Proposed change.'}]
                data,catalog=candidate(text,items)
                # Provenance validates locally; meaning is deliberately NOT
                # decided by a lexical rule or an automatically accepting mock.
                _,_,meta=structured.resolve(data,text,catalog)
                self.assertEqual(meta['items'][0]['original'],'She goes')
                f=Fixture(text,items,judgments=[decision('feedback',check,reason)]*2)
                with self.assertRaises(ValueError):f.evaluate()
                self.assertEqual(f.call.await_count,4)

    def test_refusal_incomplete_empty_wrong_verdict_terminal_without_retry(self):
        for env in (reply({},'length'),reply({},refusal='synthetic'),NS(choices=[]),
                    reply({}),reply({**decision('feedback'),'corrections_real':False})):
            with self.subTest(env=env):
                f=Fixture('She go to school.',envelope=env)
                with self.assertRaises(semantic.FeedbackVerifierUnavailable):f.evaluate()
                self.assertEqual(f.call.await_count,2)

    def test_repair_cannot_add_a_fifth_call_or_request_scalar_schema(self):
        f=Fixture('She go to school.',[{'original':'She go'}],judgments=[decision('feedback','corrections_real','INVALID_CORRECTION')])
        result=f.evaluate();self.assertEqual(f.call.await_count,4)
        self.assertEqual(result.speaking_corrections['semantic_status'],structured.STATUS)
        self.assertEqual([c.kwargs['max_completion_tokens'] for c in f.call.await_args_list],[4000,1600,4000,1600])
        repaired=f.call.await_args_list[2].kwargs
        self.assertEqual(repaired['response_format'], f.call.await_args_list[0].kwargs['response_format'])
        self.assertNotIn('SEMANTIC_RETRY_MUST_PRESERVE_COMPLETE_FEEDBACK_SCHEMA',repaired['messages'][-1]['content'])

    def test_schema_failure_does_not_reach_verifier_and_is_bounded(self):
        f=Fixture('She go to school.',mutate=lambda d:d.update(assessment_version=1))
        with self.assertRaises(ValueError):f.evaluate()
        self.assertEqual(f.call.await_count,2)
        self.assertTrue(all(c.kwargs['max_completion_tokens']==4000 for c in f.call.await_args_list))

    def test_cancellation_closes_client_without_retry_or_partial_result(self):
        f=Fixture('She go to school.')
        f.call.side_effect=asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):f.evaluate()
        self.assertEqual(f.call.await_count,1)

    def test_evaluator_length_is_rejected_then_bounded_repair_preserves_budget(self):
        f=Fixture('She go to school.');f.call.side_effect=[reply({},'length'),reply({},'length')]
        with self.assertRaises(ValueError):f.evaluate()
        self.assertEqual(f.call.await_count,2)
        self.assertEqual([c.kwargs['max_completion_tokens'] for c in f.call.await_args_list],[4000,4000])

    def test_independent_verdict_contract_not_expanded(self):
        props=semantic.feedback_response_format()['json_schema']['schema']['properties']
        self.assertEqual(set(props),set(semantic.FEEDBACK_CHECKS)|{'candidate_index','reason_code'})
        self.assertEqual(semantic.FEEDBACK_VERIFIER_MAX_COMPLETION_TOKENS,1600)
