"""Synthetic report/candidates: parser and bounds, never C2-quality or historical-response proof."""
import copy,json,unittest,unicodedata
from types import SimpleNamespace as NS
from unittest.mock import patch,AsyncMock
import httpx
from app.services import listening_spoken as spoken,listening_native as native,listening_audio as audio
from app.services.generation_format import canonical_candidate
from app.services.listening_narration import narration_chunks
from app.core import generation_diagnostics as diag
from app.core import listening_generation_diagnostics as observe
from test_listening_native_pdf import Harness,SESSION
from test_writing_native_pdf import synthetic_pdf
from test_listening_audio import fixture
from tts_reuse_test_support import ColdAudioCache

REPORT=('The university compared a flexible bus timetable with a fixed timetable. '
        'Participation in the trial was voluntary. Students using the flexible timetable reported less waiting time. '
        'The report does not establish causation or represent every student. '
        'The findings are provisional, and the report recommends another trial before a wider change.')
CLOSERS=(('"','"'),('“','”'),('‘','’'),('«','»'),('‹','›'),('「','」'),('（','）'),('【','】'))
MORE=('The team recorded the reports without treating them as a controlled experiment. '
      'A shorter reported wait may matter to participants, but a report of change does not identify its cause. '
      'Volunteers may have different needs from students who did not participate. '
      'The team therefore keeps its recommendation conditional on a further trial. ')

def script_at(length):
    # Mechanical exact-bound fixture: content stays complete; trailing whitespace
    # is deliberately used to probe the character ceiling, not to simulate C2.
    text=REPORT
    while len(text)+len(MORE)+80<length:text+=' '+MORE
    tail='The team will examine the next trial before it makes a final recommendation.'
    return text+' '+tail+(' '*(length-len(text)-1-len(tail)))

def candidate(level,script):
    statements=[('main_idea','What is the central conclusion of the report?',
                  'The reported improvement requires a further trial before a wider change.',REPORT.split('. ')[-1]),
                ('vocabulary','What does provisional mean in this report?',
                  'The findings remain open to revision.', 'The findings are provisional'),
                ('purpose','Why does the report mention voluntary participation?',
                  'It qualifies how broadly the findings can be applied.','Participation in the trial was voluntary.'),
                ('sequence','What does the report recommend before a wider change?',
                  'Another trial.','the report recommends another trial before a wider change.'),
                ('detail','Which group reported less waiting time?',
                  'Students using the flexible timetable.','Students using the flexible timetable reported less waiting time.'),
                ('cause_effect','Why does the report avoid claiming a causal benefit?',
                  'The trial does not establish causation.','The report does not establish causation'),
                ('inference','What can reasonably be inferred about a wider change?',
                  'The report treats it as conditional on more evidence.','the report recommends another trial before a wider change.'),
                ('interpretation','How should the reported improvement be interpreted?',
                  'It is a limited report of change, rather than proof of causation.','The report does not establish causation'),
                ('implication','Which implication respects the limit of the reported findings?',
                  'Reported gains do not establish the same effect for every student.','The report does not establish causation or represent every student.')]
    by_type={r[0]:r for r in statements};questions=[]
    for i,kind in enumerate(native.LEVELS[level][1]):
        _,question,key,evidence=by_type[kind]
        questions.append({'id':f'Q{i+1}','type':kind,'question':question,
          'options':[key,'The trial proves that all students benefit equally.','The report recommends ending all further trials.','The timetable is known to cause every reported change.'],
          'correct_index':0,'evidence':evidence,'explanation':'The report limits the claim and recommends a further trial.',
          'option_explanations':['The quoted report supports this limited conclusion.','This exceeds the scope of the voluntary trial.',
                                 'The report explicitly recommends a further trial.','The report does not establish causation.']})
    return {'objective':'Interpret the reported trial and its stated limits.','script':script,'questions':questions}

class TerminationTests(unittest.TestCase):
    def test_terminal_punctuation_does_not_bypass_semantic_completeness(self):
        with Harness('C2') as h:
            h.data=candidate('C2',REPORT+' The next trial will establish whether.')
            # Structural punctuation is not a grammar/completeness certificate.
            spoken.validate_script(h.data['script'])
            h.decision.update(verdict='UNSUPPORTED',audio_answerable=False,no_hidden_obligations=False)
            self.assertEqual(h.generate().status_code,422)
            self.assertEqual(len(h.calls),4);self.assertIsNone(h.row)

    def test_closing_punctuation_family_accepts_complete_terminal_sentences(self):
        for opening,closing in CLOSERS:
            for ending in ('.','!','?'):
                script=REPORT+' The reviewer added '+opening+'The next trial will address that limitation'+ending+closing+'\r\n'
                with self.subTest(close=closing,ending=ending):
                    spoken.validate_script(script)
                    for chunk in narration_chunks(script):self.assertEqual(chunk.text,script[chunk.start:chunk.end])

    def test_actual_cutoff_no_terminal_and_ellipsis_are_not_repaired(self):
        for suffix in ('The next trial will establish whether','The next trial begins tomorrow',
                       'The next trial begins tomorrow…','The next trial begins tomorrow;','The next trial begins tomorrow:'):
            with self.subTest(suffix=suffix),self.assertRaises(spoken.ScriptInvalid) as error:
                spoken.validate_generated_script(REPORT+' '+suffix)
            self.assertEqual(error.exception.script_parser_reason,'TRAILING_UNTERMINATED_TEXT')
        for opening,closing in CLOSERS:
            with self.subTest(closing=closing),self.assertRaises(spoken.ScriptInvalid):
                spoken.validate_script(REPORT+' The reviewer added '+opening+'The next trial will establish whether'+closing)

    def test_near_ceiling_has_no_internal_script_truncation(self):
        for size in (600,1800,2800,2999,3000,3001):
            script=script_at(size)
            self.assertEqual(len(script),size)
            data=candidate('C2',script);original=copy.deepcopy(data)
            fixed=canonical_candidate(data,'script')
            self.assertEqual(fixed['script'],script);self.assertEqual(data,original)
            # JSON round-trip has no [:3000], sentence trim or end repair.
            roundtrip=native.strict(json.dumps(fixed,ensure_ascii=False))
            self.assertEqual(roundtrip['script'],script)
            if size>3000:
                with self.assertRaises(spoken.ScriptInvalid) as error:spoken.validate_script(script)
                self.assertEqual(error.exception.script_reason,'SCRIPT_LENGTH')
            else:
                spoken.validate_script(script)
                chunks=narration_chunks(script)
                self.assertTrue(all(c.text==script[c.start:c.end] for c in chunks))
                self.assertEqual(''.join(''.join(c.text for c in chunks).split()),''.join(script.split()))
        # An artificial internal slice is detectable, but is not in active code.
        cut=(REPORT+' The team will examine the next trial before it makes a final recommendation.')[:-9]
        with self.assertRaises(spoken.ScriptInvalid):spoken.validate_script(cut)

    def test_all_level_complete_candidates_roundtrip_and_incomplete_candidates_stop(self):
        for level in native.LEVELS:
            for mode in ('narration','dialogue','near_limit','near_limit_quoted','near_limit_cutoff','cutoff','no_punctuation'):
                text=REPORT+' The reviewer said, «The next trial is necessary.»'
                if mode=='dialogue':text='Maya: '+REPORT+'\nTom: «The next trial is necessary.»'
                if mode=='near_limit':text=script_at(2999)+'\n'  # exactly 3000, no trim
                if mode in ('near_limit_quoted','near_limit_cutoff'):
                    prefix=script_at(2900).rstrip()
                    tail=(' The reviewer said, «The next trial is necessary.»' if mode=='near_limit_quoted'
                          else ' The next trial will establish whether')
                    text=prefix+' '*(3000-len(prefix)-len(tail))+tail
                    self.assertEqual(len(text),3000)
                if mode=='cutoff':text=REPORT+' The next trial will establish whether'
                if mode=='no_punctuation':text=REPORT+' The next trial begins tomorrow'
                with self.subTest(level=level,mode=mode),Harness(level) as h:
                    h.data=candidate(level,text)
                    pdf=synthetic_pdf(REPORT+' '+MORE)
                    with patch('app.services.supabase_service.supabase_download_object',return_value=pdf):response=h.generate()
                    if mode in ('cutoff','no_punctuation','near_limit_cutoff'):
                        self.assertEqual(response.status_code,422);self.assertEqual(len(h.calls),2);self.assertIsNone(h.row)
                    else:
                        self.assertEqual(response.status_code,200,response.text);self.assertEqual(len(h.calls),2)
                        reviewed=json.loads(h.calls[1]['input'][0]['content'][1]['text'])['candidate']
                        self.assertEqual(reviewed['script'],text)
                        self.assertEqual(h.prepare().status_code,200)
                        result=h.evaluate();self.assertEqual(result.status_code,200)
                        self.assertEqual(result.json()['review']['transcript'],text)
                        self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),result.json())

    def test_request_budget_and_complete_json_do_not_certify_script_completion(self):
        original=Harness.respond
        for kind in ('provider_incomplete','complete_but_cutoff'):
            with self.subTest(kind=kind),Harness('C2') as h:
                h.data=candidate('C2',REPORT+' The next trial will establish whether')
                def respond(request):
                    if kind=='complete_but_cutoff':return original(h,request)
                    h.calls.append(json.loads(request.content))
                    return httpx.Response(200,json={'status':'incomplete','incomplete_details':{'reason':'max_output_tokens'},'output':[]})
                traces=[]
                with patch.object(h,'respond',side_effect=respond),patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):response=h.generate()
                self.assertEqual(response.status_code,502 if kind=='provider_incomplete' else 422)
                self.assertIsNone(h.row)
                for packet in h.calls:
                    self.assertEqual(packet['model'],'gpt-5.5');self.assertEqual(packet['max_output_tokens'],7000)
                    self.assertEqual(packet['truncation'],'disabled')
                if kind=='provider_incomplete':
                    self.assertEqual(len(h.calls),1)
                    self.assertEqual(traces[-1]['listening_native']['attempts'][0]['generator_envelope_status'],'INCOMPLETE')
                else:
                    self.assertEqual(len(h.calls),2)
                    for attempt in traces[-1]['listening_native']['attempts']:
                        self.assertEqual(attempt['generator_envelope_status'],'COMPLETE')
                        self.assertEqual(attempt['script_parser_reason'],'TRAILING_UNTERMINATED_TEXT')

class MetadataTests(unittest.TestCase):
    def test_exact_length_buckets_and_terminal_categories_are_not_text_logs(self):
        for size,bucket in ((999,'BELOW_1000'),(1000,'FROM_1000_TO_1999'),(1999,'FROM_1000_TO_1999'),
                            (2000,'FROM_2000_TO_2799'),(2799,'FROM_2000_TO_2799'),(2800,'NEAR_LIMIT_2800_2999'),
                            (2999,'NEAR_LIMIT_2800_2999'),(3000,'AT_LIMIT_3000'),(3001,'OVER_LIMIT')):
            self.assertEqual(spoken.script_shape(script_at(size)),(bucket,'ASCII_TERMINATOR'))
        self.assertEqual(spoken.script_shape(REPORT+' «The next trial is necessary.»')[1],'TERMINATOR_WITH_CLOSERS')
        self.assertEqual(spoken.script_shape(REPORT+' The next trial begins tomorrow…')[1],'OTHER_PUNCTUATION')

    def test_shape_metadata_is_bounded_and_never_certifies_grammar(self):
        with Harness('C2') as h:
            h.data=candidate('C2',REPORT+' The next trial will establish whether')
            traces=[]
            with patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):self.assertEqual(h.generate().status_code,422)
            for attempt in traces[-1]['listening_native']['attempts']:
                self.assertEqual(attempt['script_length_bucket'],'BELOW_1000')
                self.assertEqual(attempt['script_ending_category'],'WORD_OR_NUMBER')
            record=json.dumps(traces[-1]['listening_native'])
            self.assertNotIn('next trial',record)
        trace=diag.Trace();trace.data['skill']='listening';token=diag._current.set(trace)
        try:
            diag.begin_attempt(1);observe.observe('attempt')
            observe.observe('script_length',code='PRIVATE_TEXT');observe.observe('script_ending',code='PRIVATE_TEXT')
            a=trace.data['listening_native']['attempts'][0]
            self.assertIsNone(a['script_length_bucket']);self.assertIsNone(a['script_ending_category'])
        finally:diag._current.reset(token)

class AudioTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    async def test_unicode_closers_are_not_lost_or_rewritten_in_audio_inputs(self):
        for script in (REPORT+' The reviewer said, «The next trial is necessary.»',
                       'Maya: '+REPORT+'\nTom: «The next trial is necessary.»'):
            turns=audio.parse_turns(script)
            planned=[t.text for t in turns] if turns else [c.text for c in narration_chunks(script)]
            speech=AsyncMock(side_effect=[NS(read=lambda:fixture(),headers={'content-type':'audio/mpeg'}) for _ in planned])
            client=NS(audio=NS(speech=NS(create=speech)))
            with patch.object(audio,'SEGMENT_CACHE',audio.SegmentCache()),patch('app.services.listening_audio.provider._get_client',return_value=client):
                result=await audio.generate_listening_audio(script,'C2',AsyncMock())
            self.assertTrue(audio.decode_mp3(result))
            self.assertEqual([c.kwargs['input'] for c in speech.await_args_list],planned)
