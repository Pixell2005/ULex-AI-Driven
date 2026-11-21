"""M1/M2: production validators and installed SDK with synthetic transport only."""
import asyncio
import copy
import json
import unittest
from unittest.mock import patch
import httpx
import openai
from app.core import evaluation_diagnostics as diagnostics
from app.services import writing_ai_first as ai, writing_coverage_evidence as evidence
from app.services import writing_v4 as rubric, openai_service as provider
from test_writing_ai_first import candidate, GOOD
from test_writing_typed_contract import matches


class NullabilityTests(unittest.TestCase):
    def test_all_status_nullability_at_each_cefr_and_requirement_count(self):
        # Independent expected nullability, not inferred from parser acceptance.
        for level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'):
            env, cat, baseline = candidate(level=level)
            public = ai.legacy.task.public(env)
            for count in range(1, 5):
                t = copy.deepcopy(public)
                t['requirements'] = [dict(id=f'R{i+1}', text=f'Describe activity {i+1}.', kind='SEMANTIC') for i in range(count)]
                schema = ai.schema(t, cat)
                for section, statuses in (('relevance', ('ON_TOPIC', 'PARTIALLY_ON_TOPIC', 'OFF_TOPIC', 'UNCERTAIN')),
                                          ('coverage', ('FULFILLED', 'PARTIALLY_FULFILLED', 'NOT_FULFILLED', 'UNCERTAIN'))):
                    for status in statuses:
                        for selected in (None, cat.spans[0].id):
                            row = dict(status=status, evidence_id=selected)
                            if section == 'coverage':row['id'] = 'R1'
                            expected = selected is not None or status == 'UNCERTAIN' or section == 'coverage' and status == 'NOT_FULFILLED'
                            subschema = schema['properties'][section]
                            if section == 'coverage':subschema = subschema['items']
                            with self.subTest(level=level, count=count, section=section, status=status, nullable=selected is None):
                                self.assertEqual(matches(subschema, row, schema), expected)

    def test_not_fulfilled_null_and_uncertainty_keep_academic_rules(self):
        env, cat, data = candidate(weak=True)
        r = ai.resolve(data, cat, GOOD, ai.legacy.task.public(env))
        self.assertTrue(all(x['evidence'] is None for x in r['ai_assessment']['coverage']))
        for section in ('relevance', 'coverage'):
            d = copy.deepcopy(data)
            row = d[section] if section == 'relevance' else d[section][0]
            row.update(status='UNCERTAIN', evidence_id=None)
            self.assertTrue(matches(ai.schema(ai.legacy.task.public(env), cat), d))
            with self.assertRaises(ai.InvalidAssessment) as raised:ai.resolve(d, cat, GOOD, ai.legacy.task.public(env))
            self.assertEqual(raised.exception.reason, 'AI_MATERIAL_UNCERTAINTY')

    def test_five_reported_counterexamples_reject_in_schema_and_validator(self):
        env, cat, baseline = candidate();public = ai.legacy.task.public(env)
        for section, status in (('relevance','ON_TOPIC'), ('relevance','PARTIALLY_ON_TOPIC'),
                                ('relevance','OFF_TOPIC'), ('coverage','FULFILLED'), ('coverage','PARTIALLY_FULFILLED')):
            data = copy.deepcopy(baseline)
            row = data[section] if section == 'relevance' else data[section][0]
            row.update(status=status, evidence_id=None)
            self.assertFalse(matches(ai.schema(public, cat), data))
            with self.assertRaises(ai.InvalidAssessment) as raised:ai.resolve(data, cat, GOOD, public)
            self.assertEqual(raised.exception.reason, 'AI_EVIDENCE_INVALID')
            self.assertEqual(raised.exception.field, section)
            self.assertEqual(raised.exception.evidence_predicate, 'EVIDENCE_REQUIRED')

    def test_structured_outputs_supported_subset_closed_objects_and_enum_reuse(self):
        env, cat, data = candidate();schema = ai.schema(ai.legacy.task.public(env), cat)
        self.assertEqual(schema['type'], 'object');self.assertNotIn('anyOf', schema)
        allowed = {'type','enum','properties','required','additionalProperties','anyOf','$ref','$defs','items','maxItems','minimum','maximum'}
        def visit(value):
            if isinstance(value, dict):
                self.assertTrue(set(value) <= allowed)
                if value.get('type') == 'object':
                    self.assertIs(value['additionalProperties'], False)
                    self.assertEqual(set(value['properties']), set(value['required']))
                for k,v in value.items():
                    if k in ('properties','$defs'):
                        for child in v.values():visit(child)
                    elif isinstance(v,(dict,list)):visit(v)
            elif isinstance(value,list):
                for child in value:visit(child)
        visit(schema)
        self.assertTrue(matches(schema, data))
        self.assertEqual(schema['$defs']['evidence_id']['enum'], [s.id for s in cat.spans])
        for s in cat.spans:self.assertEqual(json.dumps(schema).count(s.id), 1)


class EvidenceDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.env, self.cat, self.data = candidate()
        self.public = ai.legacy.task.public(self.env)
        self.review = ai.resolve(self.data, self.cat, GOOD, self.public)

    def assert_failure(self, fn, location, predicate, reason='AI_EVIDENCE_INVALID'):
        with self.assertRaises(ValueError) as raised:fn()
        error = raised.exception
        self.assertEqual(error.reason, reason)
        self.assertEqual(error.evidence_location, location)
        self.assertEqual(error.evidence_predicate, predicate)
        trace = {};token = diagnostics._current.set(trace)
        try:ai.failure(error, 1)
        finally:diagnostics._current.reset(token)
        row = trace['writing_ai_first_failures'][0]
        self.assertEqual(row['evidence_location'], location);self.assertEqual(row['evidence_predicate'], predicate)
        self.assertEqual(row['reason_code'], reason);self.assertFalse(row['persistence_reached'])
        encoded = json.dumps(trace)
        self.assertNotIn(GOOD, encoded)
        for span in self.cat.spans:self.assertNotIn(span.id, encoded);self.assertNotIn(span.text, encoded)

    def test_required_relevance_coverage_criterion_and_correction_locations(self):
        self.assert_failure(lambda:ai.resolve({**self.data,'relevance':dict(status='ON_TOPIC',evidence_id=None)},self.cat,GOOD,self.public), 'relevance.evidence','EVIDENCE_REQUIRED')
        for i in range(len(self.data['coverage'])):
            d = copy.deepcopy(self.data);d['coverage'][i]['evidence_id'] = None
            self.assert_failure(lambda:ai.resolve(d,self.cat,GOOD,self.public),f'coverage[{i}].evidence','EVIDENCE_REQUIRED')
        for name in ai.legacy.CRITERIA:
            d = copy.deepcopy(self.data);d['criteria'][name]['evidence_id'] = None
            self.assert_failure(lambda:ai.resolve(d,self.cat,GOOD,self.public),f'criteria.{name}.evidence_id','EVIDENCE_REQUIRED')
        d = copy.deepcopy(self.data)
        d['criteria']['grammar']['corrections'] = [dict(evidence_id=None,corrected_text='A synthetic correction.',explanation='Synthetic explanation.')]
        self.assert_failure(lambda:ai.resolve(d,self.cat,GOOD,self.public),'criteria.grammar.corrections[0].evidence_id','EVIDENCE_REQUIRED')

    def test_catalog_type_answer_binding_and_duplicate_ids(self):
        for cat,predicate in ((None,'CATALOG_TYPE'),
                              (evidence.Catalog('another answer', self.cat.spans),'CATALOG_ANSWER_BINDING'),
                              (evidence.Catalog(GOOD, (self.cat.spans[0],)*2),'CATALOG_ID_UNIQUENESS')):
            self.assert_failure(lambda cat=cat:ai.resolve(self.data,cat,GOOD,self.public),'catalog',predicate)

    def test_id_errors_preserve_existing_public_reason(self):
        for value,reason,predicate in (('invalid','COVERAGE_EVIDENCE_ID_MALFORMED','ID_FORMAT'),
                                       ('we_'+'f'*32,'COVERAGE_EVIDENCE_ID_UNKNOWN','ID_MEMBERSHIP')):
            d = copy.deepcopy(self.data);d['criteria']['vocabulary']['evidence_id'] = value
            self.assert_failure(lambda:ai.resolve(d,self.cat,GOOD,self.public),'criteria.vocabulary.evidence_id',predicate,reason)

    def test_rejected_span_predicates_follow_actual_production_validator(self):
        span = self.review['ai_assessment']['criteria']['grammar']['evidence']
        changes = [('EVIDENCE_REQUIRED',None),('SPAN_SCHEMA',{}),('SPAN_OFFSET_TYPE',{**span,'start':True}),
                   ('SPAN_BOUNDS',{**span,'end':len(GOOD)+1}),('SPAN_TEXT_TYPE',{**span,'text':2}),
                   ('SPAN_BLANK',{**span,'text':' '}),('SPAN_TOO_LONG',dict(start=0,end=251,text=GOOD[:251])),
                   ('SPAN_NOT_EXACT',{**span,'text':'not the selected words'})]
        for predicate,value in changes:
            r = copy.deepcopy(self.review);r['ai_assessment']['criteria']['grammar']['evidence'] = value
            with self.subTest(predicate=predicate):
                # More than 250 must also have a valid bound, using a longer answer.
                if predicate=='SPAN_TOO_LONG':
                    r['answer_text'] = GOOD+' '+GOOD;r['answer_word_count']=ai.legacy.word_count(r['answer_text'])
                    value.update(text=r['answer_text'][:251])
                self.assert_failure(lambda r=r:ai.validate(r),'criteria.grammar.evidence',predicate)

    def test_durable_correction_and_last_bounded_paths(self):
        r = copy.deepcopy(self.review)
        row = r['ai_assessment']['criteria']['grammar'];row.update(finding='ISSUE_IDENTIFIED',focus='GRAMMAR_CONTROL',guidance='Review the selected sentence.')
        row['performance_basis']['code']='GRAMMAR_OBSERVED_ISSUE'
        row['corrections']=[dict(evidence=None,corrected_text='A synthetic correction.',explanation='Synthetic explanation.')]
        self.assert_failure(lambda:ai.validate(r),'criteria.grammar.corrections[0].evidence','EVIDENCE_REQUIRED')
        self.assertIn('coverage[3].evidence',ai.EVIDENCE_LOCATIONS)
        self.assertIn('criteria.grammar.corrections[7].evidence',ai.EVIDENCE_LOCATIONS)
        self.assertNotIn('criteria.grammar.corrections[8].evidence',ai.EVIDENCE_LOCATIONS)

    def test_observer_failure_and_diagnostic_sink_failure_cannot_change_rejection(self):
        r=copy.deepcopy(self.review);r['ai_assessment']['relevance']['evidence']=None
        with patch.object(ai,'span_predicate',return_value=None):
            with self.assertRaises(ai.InvalidAssessment) as raised:ai.validate(r)
        self.assertEqual(raised.exception.reason,'AI_EVIDENCE_INVALID')
        with patch.object(diagnostics,'_current') as ctx:
            ctx.get.side_effect=RuntimeError('synthetic sink failure')
            ai.failure(raised.exception,1)  # fail open for logging, not acceptance

    def test_metadata_privacy_allowlist_and_bounded_attempts(self):
        trace={};token=diagnostics._current.set(trace)
        try:
            for attempt in (1,1,2,3):
                ai.failure(ai.InvalidAssessment('AI_EVIDENCE_INVALID',location='PRIVATE_STUDENT_ANSWER',predicate='PRIVATE_PROVIDER_RESPONSE'),attempt)
        finally:diagnostics._current.reset(token)
        self.assertEqual(len(trace['writing_ai_first_failures']),2)
        self.assertNotIn('PRIVATE_',json.dumps(trace))
        self.assertTrue(all('evidence_location' not in x and 'evidence_predicate' not in x for x in trace['writing_ai_first_failures']))


class SDKRetryTests(unittest.TestCase):
    def test_installed_sdk_schema_retry_observed_evidence_location_and_budget(self):
        async def run(invalid_count):
            env,_,_=candidate();calls=[];options=[];trace={};token=diagnostics._current.set(trace)
            async def respond(request):
                sent=json.loads(request.content);calls.append(sent);payload=json.loads(sent['messages'][1]['content'])
                cat=evidence.Catalog(GOOD,tuple(evidence.Span(**s) for s in payload['answer_evidence']))
                _,_,data=candidate(catalog=cat,envelope=env)
                from writing_structured_test_support import packet
                data=packet(data,cat)
                self.assertTrue(matches(sent['response_format']['json_schema']['schema'],data))
                if len(calls)<=invalid_count:data['relevance']['evidence_id']=None
                return httpx.Response(200,json=dict(id='synthetic',object='chat.completion',created=0,model=ai.MODEL,choices=[dict(index=0,message=dict(role='assistant',content=json.dumps(data)),finish_reason='stop')]))
            client=openai.AsyncOpenAI(api_key='offline-placeholder',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            def factory(**kw):options.append(kw);return client
            try:
                with patch.object(provider,'_get_client',factory),patch.object(provider.settings,'OPENAI_MODEL',ai.MODEL):
                    try:result=await ai.evaluate(env['question'],GOOD,env['level'],env)
                    except ai.legacy.AssessmentUncertain:result=None
            finally:diagnostics._current.reset(token);await client.close()
            self.assertEqual(options,[dict(max_retries=0,timeout=60.0)])
            self.assertEqual(len(calls),1 if invalid_count==0 else 2)
            self.assertEqual(result is not None,invalid_count<2)
            if invalid_count:
                guidance=calls[1]['messages'][-1]['content']
                self.assertIn('AI_EVIDENCE_INVALID at relevance',guidance)
                self.assertIn('relevance.evidence',guidance);self.assertIn('EVIDENCE_REQUIRED',guidance)
                self.assertNotIn(GOOD,guidance)
                self.assertEqual(trace['writing_ai_first_failures'][0]['evidence_predicate'],'EVIDENCE_REQUIRED')
                first=json.loads(calls[0]['messages'][1]['content'])['answer_evidence']
                second=json.loads(calls[1]['messages'][1]['content'])['answer_evidence']
                self.assertEqual(first,second)
            return result
        for invalid in (0,1,2):asyncio.run(run(invalid))
