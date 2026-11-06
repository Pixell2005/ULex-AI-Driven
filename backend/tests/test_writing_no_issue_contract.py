"""Production NO_ISSUE contract, synthetic assessments and real SDK mocks only."""
import asyncio,copy,json,re,unittest
from unittest.mock import patch,Mock
import httpx,openai
from app.services import writing_ai_first as ai,writing_coverage_evidence as evidence,openai_service as provider
from app.core import evaluation_diagnostics as diagnostics
from test_writing_ai_first import candidate,GOOD,basis,fixture
from test_writing_typed_contract import matches
import test_writing_reliability_recovery as recovery

LEVELS=('A1','A2','B1','B2','C1','C2')


def schema_limits(schema):
    counts=dict(properties=0,enum_values=0,string_characters=0,largest_enum=0)
    def visit(node):
        if isinstance(node,dict):
            counts['properties']+=len(node.get('properties',{}))
            for key in ('properties','$defs'):
                counts['string_characters']+=sum(len(x) for x in node.get(key,{}))
            values=node.get('enum',[]);counts['enum_values']+=len(values)
            counts['largest_enum']=max(counts['largest_enum'],len(values))
            counts['string_characters']+=sum(len(x) for x in values if isinstance(x,str))
            for value in node.values():visit(value)
        elif isinstance(node,list):
            for value in node:visit(value)
    def depth(node,n=0):
        if '$ref' in node:return depth(schema['$defs'][node['$ref'].split('/')[-1]],n)
        n+=node.get('type') in ('object','array')
        children=[*node.get('properties',{}).values(),*node.get('anyOf',[])]
        if 'items' in node:children.append(node['items'])
        return max([n]+[depth(x,n) for x in children])
    visit(schema);counts['nesting']=depth(schema)
    return counts


class NoIssueTests(unittest.TestCase):
    def test_all_eight_combinations_four_criteria_six_levels(self):
        for level in LEVELS:
            env,cat,base=candidate(level=level);public=ai.legacy.task.public(env);schema=ai.schema(public,cat)
            for name in ai.legacy.CRITERIA:
                for mask in range(8):
                    d=copy.deepcopy(base);row=d['criteria'][name]
                    if mask&1:row['focus']=ai.FOCUSES[name][0]
                    if mask&2:row['corrections']=[dict(evidence_id=cat.spans[0].id,corrected_text='Synthetic changed sentence.',explanation='Contract-only negative control.')]
                    if mask&4:row['correction_unavailable_reason']='NO_SAFE_LOCAL_CORRECTION'
                    with self.subTest(level=level,criterion=name,mask=mask):
                        self.assertEqual(matches(schema,d),mask==0)
                        if mask==0:ai.resolve(d,cat,GOOD,public);continue
                        with self.assertRaises(ai.InvalidAssessment) as raised:ai.resolve(d,cat,GOOD,public)
                        details=ai.failure_details(raised.exception)
                        self.assertEqual((details['reason_code'],details['field'],details['validation_predicate']),('AI_FEEDBACK_INVALID','criteria.'+name,'NO_ISSUE_FIELDS'))
                        self.assertEqual(tuple(details[k] for k in ai.NO_ISSUE_FLAGS),tuple(not (mask&bit) for bit in (1,2,4)))

    def test_low_and_high_no_issue_preserve_scores_basis_and_guidance(self):
        for level in LEVELS:
            for name in ai.legacy.CRITERIA:
                for score in (0,15,45,65,79,80,90,100):
                    env,cat,d=candidate(level=level);row=d['criteria'][name]
                    kind='LIMITED_DEMONSTRATION' if score<80 else 'DEMONSTRATED_ACHIEVEMENT'
                    row.update(score=score,performance_basis=basis(name,env,kind),guidance='Develop one task-related idea and explain its purpose.' if score<80 else None)
                    self.assertTrue(matches(ai.schema(ai.legacy.task.public(env),cat),d))
                    review=ai.resolve(d,cat,GOOD,ai.legacy.task.public(env))
                    self.assertEqual(review['ai_assessment']['criteria'][name]['score'],score)

    def test_valid_issue_with_grammar_available_and_unavailable(self):
        answer='She go to the library every week. '+GOOD
        for level in LEVELS:
            for name in ai.legacy.CRITERIA:
                for available in ((True,False) if name=='grammar' else (False,)):
                    env,cat,d=candidate(answer=answer,level=level);row=d['criteria'][name]
                    row.update(finding='ISSUE_IDENTIFIED',score=70,focus=ai.FOCUSES[name][0],performance_basis=basis(name,env,'OBSERVED_ISSUE'),guidance='Check this observed difficulty in one task-related sentence.')
                    if name=='grammar':
                        if available:
                            span=next(s for s in cat.spans if s.text=='She go to the library every week.')
                            row['corrections']=[dict(evidence_id=span.id,corrected_text='She goes to the library every week.',explanation='Use goes with she in the present tense.')]
                        else:row['correction_unavailable_reason']='NO_SAFE_LOCAL_CORRECTION'
                    self.assertTrue(matches(ai.schema(ai.legacy.task.public(env),cat),d))
                    ai.resolve(d,cat,answer,ai.legacy.task.public(env))

    def test_exact_synthetic_a1_smoke_allows_content_no_issue(self):
        source='The local library opens at nine and closes at five on weekdays. A reader can borrow two books. Readers show a library card and return books on Friday.'
        answer='The library opens at nine and closes at five on weekdays. I can borrow two books with my library card. I show my card when I borrow books. I return the books on Friday. These rules help me use the library.'
        env=fixture.create_fixture(dict(objective='Write a short message about using this library.',requirements=['Say when the library opens and closes on weekdays.','Describe two rules for borrowing books.'],source_id=fixture.OFFERED_ID),source,'A1',fixture.IDENTITY_FIELDS)
        env,cat,d=candidate(answer=answer,level='A1',envelope=env)
        self.assertTrue(matches(ai.schema(ai.legacy.task.public(env),cat),d))
        self.assertEqual(ai.resolve(d,cat,answer,ai.legacy.task.public(env))['ai_assessment']['criteria']['content']['finding'],'NO_ISSUE')

    def test_null_and_invalid_evidence_rules_unchanged(self):
        env,cat,d=candidate(weak=True);public=ai.legacy.task.public(env)
        self.assertTrue(matches(ai.schema(public,cat),d));ai.resolve(d,cat,GOOD,public)
        env,cat,d=candidate();public=ai.legacy.task.public(env)
        for value,reason in ((None,'AI_EVIDENCE_INVALID'),('we_'+'f'*32,'COVERAGE_EVIDENCE_ID_UNKNOWN')):
            mutated=copy.deepcopy(d);mutated['criteria']['content']['evidence_id']=value
            self.assertFalse(matches(ai.schema(public,cat),mutated))
            with self.assertRaises(ValueError) as raised:ai.resolve(mutated,cat,GOOD,public)
            self.assertEqual(raised.exception.reason,reason)
            self.assertFalse(set(ai.NO_ISSUE_FLAGS)&set(ai.failure_details(raised.exception)))

    def test_correction_availability_consistency_stays_parser_owned(self):
        env,cat,d=candidate(issue=True);public=ai.legacy.task.public(env)
        d['criteria']['grammar']['correction_unavailable_reason']=None
        self.assertTrue(matches(ai.schema(public,cat),d))
        with self.assertRaises(ai.InvalidAssessment) as raised:ai.resolve(d,cat,GOOD,public)
        self.assertEqual(raised.exception.validation_predicate,'GRAMMAR_CORRECTION_AVAILABILITY')

    def test_schema_oracle_enforces_max_items_without_accepting_unknown_keywords(self):
        s={'type':'array','items':{'type':'string'},'maxItems':0}
        self.assertTrue(matches(s,[]));self.assertFalse(matches(s,['x']))
        with self.assertRaises(AssertionError):matches({'type':'array','unknown_keyword':True},[])

    def test_schema_keywords_limits_and_full_closed_branches(self):
        answer=' '.join('Sentence '+str(i)+' describes a clear library activity and gives a useful reason.' for i in range(110))
        for level in LEVELS:
            env,cat,_=candidate(answer=answer,level=level);public=ai.legacy.task.public(env)
            public['requirements']=[dict(id='R'+str(i),text='Describe relevant task detail '+str(i)+'.',kind='SEMANTIC') for i in range(1,5)]
            schema=ai.schema(public,cat)
            self.assertEqual(schema['type'],'object');self.assertNotIn('anyOf',schema)
            self.assertEqual(len(cat.spans),128)
            allowed={'type','properties','required','additionalProperties','enum','anyOf','items','maxItems','minimum','maximum','$defs','$ref'}
            def visit(node):
                if isinstance(node,dict):
                    self.assertLessEqual(set(node),allowed)
                    if node.get('type')=='object':
                        self.assertIs(node['additionalProperties'],False);self.assertEqual(set(node['required']),set(node['properties']))
                    for key,value in node.items():
                        if key in ('properties','$defs'):
                            for child in value.values():visit(child)
                        elif isinstance(value,(dict,list)):visit(value)
                elif isinstance(node,list):
                    for child in node:visit(child)
            visit(schema)
            limits=schema_limits(schema)
            self.assertLessEqual(limits['properties'],5000);self.assertLessEqual(limits['enum_values'],1000)
            self.assertLessEqual(limits['string_characters'],120000);self.assertLessEqual(limits['nesting'],10)
            for name in ai.legacy.CRITERIA:
                achievement,limited,issue=schema['properties']['criteria']['properties'][name]['anyOf']
                for no_issue in (achievement,limited):
                    self.assertEqual(no_issue['properties']['focus'],{'type':'null'})
                    self.assertEqual(no_issue['properties']['corrections']['maxItems'],0)
                    self.assertEqual(no_issue['properties']['correction_unavailable_reason'],{'type':'null'})
                    self.assertEqual(no_issue['properties']['corrections']['items'],{'$ref':'#/$defs/correction'})
                self.assertEqual(issue['properties']['finding']['enum'],['ISSUE_IDENTIFIED'])
                if name=='grammar':self.assertEqual(issue['properties']['corrections']['maxItems'],8)
                else:self.assertEqual(issue['properties']['corrections']['maxItems'],0)
            self.assertEqual(schema['$defs']['evidence_id']['enum'],[s.id for s in cat.spans])

    def test_primary_prompt_exact_names_universal_scope_and_policy(self):
        for level in LEVELS:
            text=ai.contract(level)
            for fragment in ('every criterion, CEFR level and score band','focus=null, corrections=[]','correction_unavailable_reason=null','NO_ISSUE can have any score','provide specific developmental guidance','DEMONSTRATED_ACHIEVEMENT codes describe secure/strong achievement and have null guidance','never invent an issue'):
                self.assertIn(fragment,text)
            self.assertIsNone(re.search(r'(?<!correction_)\bunavailable_reason\b',text))


class DiagnosticTests(unittest.TestCase):
    def test_observation_runs_only_after_rejection_and_can_fail_open(self):
        observer=Mock(side_effect=RuntimeError('synthetic observer failure'))
        ai.require(True,no_issue=observer);observer.assert_not_called()
        with self.assertRaises(ai.InvalidAssessment) as raised:
            ai.require(False,'AI_FEEDBACK_INVALID','criteria.content',predicate='NO_ISSUE_FIELDS',no_issue=observer)
        self.assertEqual(raised.exception.reason,'AI_FEEDBACK_INVALID')
        self.assertFalse(set(ai.NO_ISSUE_FLAGS)&set(ai.failure_details(raised.exception)))

    def test_only_complete_typed_flags_at_matching_checkpoint_are_recorded(self):
        valid=dict(zip(ai.NO_ISSUE_FLAGS,(False,True,True)))
        for flags in (None,{'PRIVATE':True},{**valid,'PRIVATE':'PRIVATE_TEXT'},{**valid,'focus_is_null':1}):
            error=ai.InvalidAssessment('AI_FEEDBACK_INVALID','criteria.content',validation_predicate='NO_ISSUE_FIELDS');error.no_issue_flags=flags
            self.assertFalse(set(ai.NO_ISSUE_FLAGS)&set(ai.failure_details(error)))
            self.assertNotIn('PRIVATE',json.dumps(ai.failure_details(error)))
        for reason,field,predicate in (('AI_SCHEMA_INVALID','assessment','OBJECT_SHAPE'),('AI_FEEDBACK_INVALID','criteria.content','ISSUE_FOCUS_GUIDANCE'),('AI_FEEDBACK_INVALID','PRIVATE','NO_ISSUE_FIELDS')):
            error=ai.InvalidAssessment(reason,field,validation_predicate=predicate);error.no_issue_flags=valid
            self.assertFalse(set(ai.NO_ISSUE_FLAGS)&set(ai.failure_details(error)))

    def test_retry_clarification_only_for_the_actual_failed_criterion(self):
        for name in ai.legacy.CRITERIA:
            error=ai.InvalidAssessment('AI_FEEDBACK_INVALID','criteria.'+name,validation_predicate='NO_ISSUE_FIELDS')
            text=ai.retry_instruction(error)
            self.assertIn('For criteria.'+name+' with finding NO_ISSUE',text)
            for fragment in ('focus must be null','corrections must be []','correction_unavailable_reason must be null','Preserve the honest finding and score'):
                self.assertIn(fragment,text)
        for error in (ai.InvalidAssessment('AI_FEEDBACK_INVALID','criteria.grammar',validation_predicate='ISSUE_FOCUS_GUIDANCE'),ai.InvalidAssessment('AI_SCORE_INVALID','score'),ai.evidence_error('relevance.evidence','EVIDENCE_REQUIRED')):
            self.assertNotIn('focus must be null',ai.retry_instruction(error))


class ProviderTests(unittest.TestCase):
    def test_production_first_valid_one_call_all_levels(self):
        async def run():
            t=recovery.RecoveryTests('test_first_valid_is_one_call_at_all_cefr_levels')
            with patch.object(provider,'_get_client',recovery.client_factory), \
                 patch.object(provider.settings,'OPENAI_MODEL',ai.MODEL), \
                 patch.object(ai.catalog_builder,'build',recovery.catalog_fixture):
                for level in LEVELS:
                    status,_,calls,_=await t.evaluate(['valid'],level=level)
                    self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),1)
        asyncio.run(run())

    def test_installed_sdk_real_schema_adversarial_output_retry_and_flags(self):
        async def run(invalid):
            env,_,_=candidate(level='A1');calls=[];trace={};token=diagnostics._current.set(trace)
            async def respond(request):
                sent=json.loads(request.content);calls.append(sent);context=json.loads(sent['messages'][1]['content'])
                cat=evidence.Catalog(GOOD,tuple(evidence.Span(**s) for s in context['answer_evidence']))
                _,_,data=candidate(catalog=cat,envelope=env)
                from writing_structured_test_support import packet
                from app.services.writing_structured_feedback import provider_schema
                data=packet(data,cat)
                self.assertEqual(sent['response_format']['json_schema']['schema'],provider_schema(ai.legacy.task.public(env),cat))
                self.assertTrue(matches(sent['response_format']['json_schema']['schema'],data))
                # Deliberately violate strict schema in a mock to prove server defense.
                if len(calls)<=invalid:data['criteria']['content']['focus']='TASK_COVERAGE'
                return httpx.Response(200,json=dict(id='synthetic',object='chat.completion',created=0,model='gpt-4o-mini',choices=[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(data)))]))
            client=openai.AsyncOpenAI(api_key='offline-placeholder',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            options=[]
            def factory(**kw):options.append(kw);return client
            try:
                with patch.object(provider,'_get_client',factory),patch.object(provider.settings,'OPENAI_MODEL',ai.MODEL):
                    try:await ai.evaluate(env['question'],GOOD,'A1',env);accepted=True
                    except ai.legacy.AssessmentUncertain:accepted=False
            finally:diagnostics._current.reset(token);await client.close()
            self.assertEqual(accepted,invalid<2);self.assertEqual(len(calls),1 if invalid==0 else 2)
            self.assertEqual(options,[dict(max_retries=0,timeout=60.0)])
            if invalid:
                row=trace['writing_ai_first_failures'][0]
                self.assertEqual(tuple(row[k] for k in ai.NO_ISSUE_FLAGS),(False,True,True))
                self.assertIn('For criteria.content with finding NO_ISSUE',calls[1]['messages'][-1]['content'])
                self.assertNotIn(GOOD,json.dumps(trace));self.assertNotIn('we_',json.dumps(trace))
        for invalid in (0,1,2):asyncio.run(run(invalid))


if __name__=='__main__':unittest.main()
