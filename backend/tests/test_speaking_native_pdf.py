"""No live provider/microphone/DB: production route + actual SDK mocked HTTP."""
import base64,copy,hashlib,json,unittest
from unittest.mock import patch
from app.services import speaking_pdf as native,speaking_source as source,speaking_models as models,speaking_state as state
from app.services.learning_review import REVIEW_KEY
from app.services.speaking_saved_review import BINDING_KEY
from speaking_native_test_support import Harness,PDF,TEXT,CANDIDATE,TRANSCRIPT,ACTION,USER,MATERIAL,SESSION,verdict,audio


class NativeTests(unittest.TestCase):
    def test_native_canonical_pdf_and_student_context_same_bytes(self):
        with Harness() as h:
            r=h.generate();self.assertEqual(r.status_code,200,r.text)
            self.assertEqual((len(h.calls),h.generated,h.source_downloads),(2,1,1))
            env=source.decode(h.action['safe_response']['instruction'],h.question['question_text'],'B1')
            self.assertEqual(env['version'],3);self.assertEqual(env['source']['sha256'],hashlib.sha256(PDF).hexdigest())
            self.assertEqual(r.json()['speaking_context'],{'text':TEXT,'kind':'MODEL_PARAPHRASE'})
            for role,p in h.calls:
                self.assertEqual(p['model'],'gpt-5.5');self.assertTrue(p['text']['format']['strict']);self.assertFalse(p['store'])
                self.assertEqual(base64.b64decode(p['input'][0]['content'][0]['file_data'].split(',',1)[1]),PDF)
                self.assertNotIn(USER,json.dumps(p));self.assertNotIn(MATERIAL,json.dumps(p));self.assertNotIn('quote_start',json.dumps(p))
            self.assertEqual(source.decode(source.encode(env),env['task'],'B1'),env)
            self.assertEqual(h.generate().json(),r.json());self.assertEqual(len(h.calls),2)

    def test_all_levels_modes_and_one_to_four_requirements(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            for count in (1,2,3,4):
                with self.subTest(level=level,count=count),Harness(level) as h:
                    h.candidate['requirements']=[f'Explain plant point {i+1} from the visible context.' for i in range(count)]
                    r=h.generate();self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['level'],level)
                    expected_effort = 'medium' if level == 'C1' else 'low'
                    self.assertEqual([p['reasoning']['effort'] for _,p in h.calls], [expected_effort] * 2)

    def test_personal_hypothetical_self_contained_and_roleplay(self):
        for mode in ('PERSONAL_DESCRIPTION','PERSONAL_REFLECTION','OPINION','SCENARIO_ROLEPLAY'):
            with Harness() as h:
                h.candidate.update(task_mode=mode,context_requirement='SELF_CONTAINED',public_context=None,
                    objective='Imagine a garden and describe how you would care for its plants.',
                    requirements=['Describe one imagined plant.','Explain one way you would help it grow.'],
                    instruction='Speak as a garden helper to a new gardener. Describe your imagined plan in one recording.')
                r=h.generate();self.assertEqual(r.status_code,200,r.text);self.assertNotIn('speaking_context',r.json())
                if mode in native.PERSONAL:self.assertIn(native.OPTION,r.json()['instruction'])

    def test_unsupported_uncertain_and_missing_context_never_persist(self):
        for change in ({'student_answerable':False},{'context_supported':False},{'speaking_suitable':False},
                       {'transcript_assessable':False},{'one_recording_suitable':False},{'verdict':'UNCERTAIN','reason':'UNCERTAIN'}):
            with Harness() as h:
                h.verdicts=[{**verdict(),**change}]*2;r=h.generate()
                self.assertEqual((r.status_code,h.generated,len(h.calls)),(422,0,4))
        with Harness() as h:
            h.candidate['public_context']=None;r=h.generate();self.assertEqual((r.status_code,h.generated,len(h.calls)),(422,0,2))

    def test_bounded_retry_invalid_first_structure_and_first_valid_stop(self):
        with Harness() as h:
            h.generator_invalid=1;r=h.generate();self.assertEqual((r.status_code,len(h.calls)),(200,3))
        with Harness() as h:
            h.verdicts=[{**verdict(),'student_answerable':False}];r=h.generate();self.assertEqual((r.status_code,len(h.calls)),(200,4))
        with Harness() as h:
            h.verdicts=[{'bad':'verdict'}];r=h.generate();self.assertEqual((r.status_code,len(h.calls),h.generated),(422,2,0))

    def test_transport_refusal_wrong_override_or_pdf_stop_without_fallback(self):
        for failure in ('timeout','http400','refusal'):
            with Harness() as h:
                h.wire_failure=failure;r=h.generate();self.assertEqual((r.status_code,len(h.calls),h.generated),(502,1,0))
        with Harness() as h:
            h.pdf=b'not a PDF';r=h.generate();self.assertEqual((r.status_code,len(h.calls)),(422,0))
        for role,field in models.FIELDS.items():
            from app.core.config import settings
            with patch.object(settings,field,'gpt-4o-mini'),self.assertRaises(RuntimeError):models.model(role)

    def test_stt_evaluation_result_history_and_zero_regrading(self):
        with Harness() as h:
            self.assertEqual(h.generate().status_code,200)
            t=h.stt();self.assertEqual(t.status_code,200,t.text)
            before=len(h.calls);same=h.stt();self.assertEqual(same.json(),t.json());self.assertEqual(len(h.calls),before)
            r=h.evaluate();self.assertEqual(r.status_code,200,r.text)
            data=r.json();self.assertEqual(data['score'],85);self.assertEqual(data['speaking_context']['text'],TEXT)
            self.assertEqual(data['speaking_context']['context_kind'],'MODEL_PARAPHRASE')
            self.assertIn(BINDING_KEY,h.row['answers']);self.assertNotIn(BINDING_KEY,r.text)
            get=h.browser.get('/api/ai/review/'+SESSION);recover=h.evaluate()
            self.assertEqual(get.status_code,200,get.text);self.assertEqual(recover.status_code,200,recover.text)
            for key in ('score','score_breakdown','review','feedback','speaking_context'):
                self.assertEqual(data[key],get.json()[key]);self.assertEqual(data[key],recover.json()[key])
            self.assertEqual(h.snapshot()['calls'],{'generation':1,'task_verifier':1,'stt':1,'evaluation':1,'feedback_verifier':1})
            self.assertEqual(h.completed,1)
            evaluation_packet=next(p for role,p in h.calls if role=='evaluation')
            self.assertEqual(evaluation_packet['max_completion_tokens'],4000);self.assertNotIn('temperature',evaluation_packet)
            payload=json.loads(evaluation_packet['messages'][1]['content'])
            self.assertEqual(payload['trusted_source']['student_visible_context'],TEXT)
            for secret in ('snapshot_sha256','audio_sha256',USER,MATERIAL):self.assertNotIn(secret,json.dumps(payload))

    def test_saved_binding_mismatches_suppress_details_keep_basic_score(self):
        for variant in ('context','material','owner','receipt','review','level','binding_removed'):
            with self.subTest(variant=variant),Harness() as h:
                h.generate();h.stt();r=h.evaluate();self.assertEqual(r.status_code,200,r.text)
                if variant=='context':
                    env=source.decode(h.action['safe_response']['instruction'],h.question['question_text'],'B1');env['public_context']='A different passage.';h.action['safe_response']['instruction']=source.encode(env)
                elif variant=='material':h.row['material_id']=ACTION
                elif variant=='owner':h.row['answers'][BINDING_KEY]['owner_id']=ACTION
                elif variant=='receipt':h.row['answers'][BINDING_KEY]['receipt']=ACTION
                elif variant=='level':h.row['cefr_level_at_session']='C2'
                elif variant=='binding_removed':h.row['answers'].pop(BINDING_KEY)
                else:h.row['answers'][REVIEW_KEY]['criteria_reviews'][0]['what_was_good']='A different unbound claim.'
                before=len(h.calls);g=h.browser.get('/api/ai/review/'+SESSION)
                self.assertEqual(g.status_code,200,g.text);self.assertEqual(g.json()['score'],85)
                self.assertIsNone(g.json()['review']);self.assertIsNone(g.json()['score_breakdown']);self.assertEqual(len(h.calls),before)

    def test_invalid_feedback_no_completion_receipt_and_transcript_unchanged(self):
        with Harness() as h:
            h.generate();h.stt();original=copy.deepcopy(h.row);h.feedback_invalid=2;r=h.evaluate()
            self.assertEqual(r.status_code,422,r.text);self.assertEqual(h.row,original);self.assertEqual(h.completed,0)
            self.assertEqual(h.snapshot()['calls']['evaluation'],2)

    def test_lost_ack_recovers_without_second_evaluation(self):
        with Harness() as h:
            h.generate();h.stt();h.write_mode='ack_lost';r=h.evaluate()
            self.assertEqual(r.status_code,200,r.text);self.assertEqual(h.completed,1);self.assertEqual(h.snapshot()['calls']['evaluation'],1)

    def test_foreign_and_stale_receipt_rejected_before_provider(self):
        with Harness() as h:
            h.generate();h.stt();before=len(h.calls)
            self.assertEqual(h.evaluate(owner=ACTION).status_code,403)
            self.assertEqual(h.evaluate(receipt=ACTION).status_code,409)
            self.assertEqual(len(h.calls),before)

    def test_empty_and_short_audio_rejected_without_stt(self):
        for body in (b'',b'not audio',audio(.5)):
            with Harness() as h:
                h.generate();r=h.stt(body);self.assertIn(r.status_code,(400,422));self.assertIsNone(h.row['writing_text']);self.assertEqual(h.snapshot()['calls']['stt'],0)

    def test_criterion_zero_all_levels_and_sdk_clients_closed(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            with self.subTest(level=level),Harness(level) as h:
                h.generate();h.stt();h.feedback_scores=(0,0,0,0)
                result=h.evaluate();self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()['score'],0)
                self.assertEqual(set(result.json()['score_breakdown'].values()),{0})
                evaluation_calls = [p for role, p in h.calls if role in ('evaluation', 'feedback_verifier')]
                self.assertEqual([p['reasoning_effort'] for p in evaluation_calls], ['low', 'low'])
                self.assertTrue(all(client.is_closed() for client in h.sdk))
                self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json()['score'],0)

    def test_requirement_negative_boolean_types_and_duplicate_verdict_ids(self):
        for change in ('unsupported','unanswerable','duplicate','boolean_type'):
            data=verdict()
            if change=='unsupported':data['requirements'][1]['supported']=False
            elif change=='unanswerable':data['requirements'][0]['student_answerable']=False
            elif change=='duplicate':data['requirements'][1]['id']='R1'
            else:data['requirements'][0]['supported']=1
            with self.subTest(change=change),Harness() as h:
                h.verdicts=[copy.deepcopy(data)]*2;r=h.generate()
                self.assertEqual(r.status_code,422,r.text);self.assertEqual(h.generated,0);self.assertLessEqual(len(h.calls),4)

    def test_existing_adaptive_difficulty_is_supplied_with_canonical_cefr(self):
        from app.services.exercise_design import difficulty_band
        for scores in ([],[20,30,40],[90,95,100]):
            with Harness() as h,patch('app.routes.ai.load_recent_context',return_value=(['A previous plant task.'],scores)):
                result=h.generate();self.assertEqual(result.status_code,200,result.text)
                packet=json.loads(h.calls[0][1]['input'][0]['content'][1]['text'])
                self.assertEqual(packet['cefr'],'B1');self.assertEqual(packet['difficulty_band'],difficulty_band(scores))
                self.assertEqual(packet['recent_questions'],['A previous plant task.'])

    def test_unicode_repeated_transcript_binds_exact_bytes_without_normalization(self):
        with Harness() as h:
            h.stt_text='Café plants grow — sunlight helps. '+TRANSCRIPT+'\n'+TRANSCRIPT
            h.generate();t=h.stt();self.assertEqual(t.status_code,200,t.text)
            self.assertEqual(h.row['writing_text'],h.stt_text)
            receipt=state.state(h.row);self.assertEqual(receipt['text_sha256'],state.digest(h.stt_text))
            result=h.evaluate();self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.json()['speaking_context']['transcript'],h.stt_text)

    def test_sdk_debug_logs_hide_native_pdf_transcript_and_audio(self):
        import logging,io
        logger=logging.getLogger('openai._base_client');old=logger.level
        output=io.StringIO();handler=logging.StreamHandler(output);logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        try:
            with Harness() as h:
                h.generate();h.stt();h.evaluate()
                self.assertNotIn(TRANSCRIPT,output.getvalue());self.assertNotIn(base64.b64encode(PDF).decode(),output.getvalue())
                self.assertNotIn('Request options',output.getvalue())
        finally:logger.removeHandler(handler);logger.setLevel(old)
