"""Bounded nominal Writing grammar: genuine edits, adversarial controls, v4 wire."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from app.services import writing_corrections as op, writing_v3 as v3, writing_v4 as v4
from app.services import writing_coverage_evidence as evidence, openai_service as provider
from app.services.learning_review import stored_review
import test_writing_v3 as legacy
import test_writing_v4 as support


def row_for(original, old, new, kind='PRESENT_AGREEMENT'):
    start = original.index(old); end = start+len(old)
    corrected = original[:start]+new+original[end:]
    return {'criterion':'grammar','evidence_from_student_answer':original,
        'correction_operation':{'original':original,'occurrence':0,'start':start,'end':end,'replacement':new,'kind':kind},
        'correction':corrected,'improved_example':corrected,
        'explanation':'Use subject agreement and the auxiliary base form '+new+'.'}


class NominalOperationTests(unittest.TestCase):
    def test_generalizes_across_count_nouns_and_both_numbers(self):
        for text,old,new in [
            ('A prototype give people a shared language.','give','gives'),
            ('A reader give useful advice.','give','gives'),
            ('The engineer think about safety.','think','thinks'),
            ('An engineer help a visitor.','help','helps'),
            ('The customers thinks about the product.','thinks','think'),
            ('Developers gives useful advice.','gives','give'),
            ('Children reads books in the library.','reads','read'),
            ('The people thinks about the plan.','thinks','think'),
        ]:
            with self.subTest(text=text):
                row=row_for(text,old,new)
                self.assertEqual(op.reconstruct(row,text),row['correction'])

    def test_modal_negation_and_auxiliary_number_agreement(self):
        for text,old,new in [
            ('Customers may thinks the product is complete.','thinks','think'),
            ('A visitor may gives useful advice.','gives','give'),
            ('The readers should not gives away 2 books at 7 AM.','gives','give'),
            ("The customer doesn't thinks about the product.",'thinks','think'),
            ("Customers don't gives away books.",'gives','give'),
        ]:
            with self.subTest(text=text):
                row=row_for(text,old,new,'AUXILIARY_BASE')
                self.assertEqual(op.reconstruct(row,text),row['correction'])

    def test_correct_sentences_unknown_and_ambiguous_subjects_rejected(self):
        for text,old,new,kind in [
            ('A prototype gives people a shared language.','gives','give','PRESENT_AGREEMENT'),
            ('Customers think about the product.','think','thinks','PRESENT_AGREEMENT'),
            ('Customers may think about the product.','think','thinks','AUXILIARY_BASE'),
            ('A student and a teacher give useful advice.','give','gives','PRESENT_AGREEMENT'),
            ('A student who reads give useful advice.','give','gives','PRESENT_AGREEMENT'),
            ('The team give useful advice.','give','gives','PRESENT_AGREEMENT'),
            ('The class give useful advice.','give','gives','PRESENT_AGREEMENT'),
            ('The news give useful advice.','give','gives','PRESENT_AGREEMENT'),
            ('A dragon give useful advice.','give','gives','PRESENT_AGREEMENT'),
            ('The sheep thinks about food.','thinks','think','PRESENT_AGREEMENT'),
            ('A student dance in the classroom.','dance','dances','PRESENT_AGREEMENT'),
            ('Customers does thinks about the product.','thinks','think','AUXILIARY_BASE'),
            ('A customer do gives advice.','gives','give','AUXILIARY_BASE'),
            ('A customer give advice yesterday.','give','gives','PRESENT_AGREEMENT'),
            ('A customer give advice tomorrow.','give','gives','PRESENT_AGREEMENT'),
        ]:
            with self.subTest(text=text),self.assertRaises(op.InvalidOperation):
                op.reconstruct(row_for(text,old,new,kind),text)

    def test_meaning_offsets_facts_and_negation_cannot_be_rewritten(self):
        text='The readers may not gives 2 books to a visitor at 7 AM.'
        row=row_for(text,'gives','give','AUXILIARY_BASE')
        for changed in [row['correction'].replace('not ',''),row['correction'].replace('2 books','3 books'),
                        row['correction'].replace('7 AM','8 AM'),row['correction'].replace('visitor','teacher'),
                        row['correction'].replace('readers','writers')]:
            with self.subTest(changed=changed),self.assertRaises(op.InvalidOperation):
                bad=copy.deepcopy(row);bad['correction']=bad['improved_example']=changed;op.reconstruct(bad,text)
        for change in [dict(replacement='give away'),dict(start=True),dict(end=999),dict(occurrence=True),dict(occurrence=2)]:
            with self.subTest(change=change),self.assertRaises(op.InvalidOperation):
                bad=copy.deepcopy(row);bad['correction_operation'].update(change);op.reconstruct(bad,text)

    def test_complete_quote_exact_unicode_occurrence_and_context_required(self):
        text='A reader give advice about café books.'
        answer='An emoji 😀 is shown. '+text+' '+text
        row=row_for(text,'give','gives');row['correction_operation']['occurrence']=1
        self.assertEqual(op.reconstruct(row,answer),row['correction'])
        for bad_answer in [answer.replace('café','cafe'), 'Yesterday was different. '+text, 'They said '+text, 'A different source.']:
            with self.subTest(answer=bad_answer),self.assertRaises(op.InvalidOperation):op.reconstruct(row_for(text,'give','gives'),bad_answer)

    def test_shared_provider_contract_exposes_authoritative_reviewed_rules(self):
        self.assertIn(op.NOMINAL_CONTRACT,v3.OPERATION_CONTRACT)
        for singular,plural in op.COUNT_NOUNS.items():self.assertIn(singular+'/'+plural,op.NOMINAL_CONTRACT)
        self.assertEqual(op.FORMS['give'],'gives');self.assertEqual(op.FORMS['think'],'thinks')
        self.assertNotIn('prototype give',op.NOMINAL_CONTRACT)


ANSWER=('Prototyping helps developers and stakeholders share ideas about a product. A prototype give them a common way to discuss what the product should do. '
        'It also helps people find problems early and understand their requirements more clearly. However, a prototype can make the product look more complete than it really is. '
        'Customers may thinks it is almost ready and expect the final system too soon. For example, in an imaginary project, a team could show a prototype to customers and discuss their needs before deciding what to develop next. '
        'This example shows how communication through a prototype can support project decisions.')


class V4NominalTests(unittest.TestCase):
    def test_full_answer_each_genuine_error_can_be_the_validated_representative_edit(self):
        source=('A prototype provides a common language for developers and stakeholders. It helps clarify requirements by finding problems early. '
                'A positive impression can cause unrealistic customer expectations. Discussing the prototype supports project decisions.')
        env=legacy.create_fixture({'objective':'Explain communication through prototypes.',
            'requirements':['Explain communication.','Explain requirements clarification.','Explain expectation risks.','Give a clearly hypothetical decision example.'],
            'source_id':legacy.OFFERED_ID},source,'B1',legacy.IDENTITY_FIELDS)
        quote=ANSWER.split('. ')[0]+'.'
        for text,old,new,kind in [
            ('A prototype give them a common way to discuss what the product should do.','give','gives','PRESENT_AGREEMENT'),
            ('Customers may thinks it is almost ready and expect the final system too soon.','thinks','think','AUXILIARY_BASE')]:
            with self.subTest(kind=kind):
                data=legacy.packet(env)
                for r in data['criteria']:r.update(score=85,observation=quote)
                operation=row_for(text,old,new,kind)
                data['criteria'][1].update(score=75,mode='LOCAL_CORRECTION',observation=text,operation=operation['correction_operation'])
                data['relevance']['evidence']=quote
                for r in data['coverage']:r['evidence']=quote
                data['score_breakdown']={r['criterion']:r['score'] for r in data['criteria']};data['score']=v4.total(data['score_breakdown'])
                calls=[];options=[]
                async def create(**kwargs):
                    calls.append(kwargs);body=json.loads(kwargs['messages'][1]['content']);self.assertEqual(body['student_answer'],ANSWER)
                    cat=evidence.Catalog(ANSWER,tuple(evidence.Span(**s) for s in body['coverage_evidence']))
                    from writing_internal_test_support import internal_wire
                    wire=internal_wire(data,['C_TASK_ADDRESSED','G_SUPPORTED_EDIT','V_ADEQUATE','O_CLEAR'],cat)
                    return NS(choices=[NS(message=NS(content=json.dumps(wire)),finish_reason='stop')])
                def client(**kwargs):options.append(kwargs);return NS(chat=NS(completions=NS(create=create)))
                with patch.object(provider,'_get_client',side_effect=client):result=asyncio.run(v4.evaluate(env['question'],ANSWER,'B1',env))
                self.assertEqual(len(calls),1);self.assertEqual(options,[{'max_retries':0,'timeout':60.0}])
                self.assertEqual(result.score,83);self.assertEqual(result.review['criteria_reviews'][1]['correction'],operation['correction'])
                saved=json.loads(json.dumps(result.review));self.assertTrue(v4.valid_saved(saved));self.assertEqual(stored_review(saved),saved)
                self.assertEqual(len(saved['assessment']['coverage']),4);self.assertEqual(saved['answer_word_count'],101)
