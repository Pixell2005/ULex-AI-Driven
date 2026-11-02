"""Synthetic only: outbound Hybrid contracts, text preservation and safe failures."""
import copy
import hashlib
import json
import unittest
from unittest.mock import patch

import httpx
from app.core import generation_diagnostics as diag, listening_metadata as metadata
from app.services import listening_hybrid as hybrid
from test_listening_hybrid import HybridHarness
from test_listening_native_pdf import SCRIPT


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')).hexdigest()


class ContentTests(unittest.TestCase):
    def test_every_content_predicate_is_field_specific_without_changing_rejection(self):
        for field,limit in (('objective',400), ('script',3000)):
            for reason,value in (('TYPE_INVALID',None), ('EMPTY',' \t\n'), ('TOO_LONG','x'*(limit+1)),
                                 ('CONTROL_CHARACTER','private\x00marker'), ('BARE_CR','private\rmarker')):
                with self.subTest(field=field, reason=reason), HybridHarness('C2') as h:
                    h.data[field]=value
                    traces=[]
                    with patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                        self.assertEqual(h.generate().status_code,422)
                    projected=metadata.project(traces[-1]['listening_native'])
                    for a in projected['attempts']:
                        self.assertEqual(a['local_validation_rejection_code'],'CONTENT_INVALID')
                        self.assertEqual(a['content_invalid_field'],field)
                        self.assertEqual(a['content_invalid_subreason'],reason)
                        self.assertEqual(a['first_failed_stage'],'SCRIPT_CONTENT')
                    repair=projected['calls'][1]['repair_metadata']
                    self.assertEqual(repair['content_invalid_field'],field)
                    self.assertEqual(repair['content_invalid_subreason'],reason)
                    self.assertEqual(len(h.calls),2)
                    self.assertIsNone(h.row)
                    self.assertNotIn('private',json.dumps(projected))

    def test_crlf_and_boundary_lengths_are_not_rewritten_or_newly_rejected(self):
        for text in (SCRIPT, SCRIPT.replace('. ','.\r\n'), SCRIPT+' '*(3000-len(SCRIPT))):
            frozen=hybrid.FrozenScript.create('A source-grounded objective.',text)
            self.assertEqual(frozen.script,text)


class PipelineTests(unittest.TestCase):
    def test_mock_wire_parse_and_freeze_lengths_match_at_all_boundaries(self):
        for size in (len(SCRIPT),1800,2400,2999,3000):
            with self.subTest(size=size), HybridHarness('C2') as h:
                h.data['script']=SCRIPT+' '*(size-len(SCRIPT))
                seen=[];traces=[];original=h.respond
                def respond(request):
                    response=original(request)
                    name=h.calls[-1]['text']['format']['name']
                    if name.endswith('script_v1'):
                        raw=response.json()['output'][0]['content'][0]['text']
                        # Actual mock wire response, before production parsing.
                        seen.append(len(json.loads(raw)['script']))
                    return response
                with patch.object(h,'respond',side_effect=respond),patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code,200)
                rows=metadata.project(traces[-1]['listening_native'])['attempts'][0]['script_checkpoints']
                self.assertEqual([r['point'] for r in rows],['PARSED_SCRIPT','FROZEN_INPUT','FROZEN_OUTPUT'])
                self.assertEqual(seen,[size])
                self.assertEqual([r['characters'] for r in rows],[size]*3)
                self.assertEqual(hybrid.native.decode(h.rows[0]['reading_passage'])['script'],h.data['script'])
                self.assertEqual(len(h.calls),3)

    def test_actual_prompt_schema_retry_and_loaded_code_fingerprints_all_levels(self):
        for level in hybrid.native.LEVELS:
            traces=[]
            with self.subTest(level=level),HybridHarness(level) as h,patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                h.script_failures=1
                self.assertEqual(h.generate().status_code,200)
                self.assertEqual(len(h.calls),4)
                self.assertEqual(h.options[0]['max_retries'],0)
                record=metadata.project(traces[-1]['listening_native'])
                for call,log in zip(h.calls,record['calls']):
                    packet=json.loads(call['input'][0]['content'][-1]['text'])
                    contract=log['hybrid_contract']
                    self.assertEqual(contract['prompt_sha256'],digest(call['instructions']))
                    self.assertEqual(contract['schema_sha256'],digest(call['text']['format']))
                    self.assertEqual(contract['pedagogy_sha256'],digest(packet['pedagogy']))
                    self.assertRegex(contract['loaded_code_sha256'],r'^[0-9a-f]{64}$')
                    if log['phase']=='SCRIPT':
                        self.assertIn('1800-2400',call['instructions'])
                        self.assertEqual(call['text']['format']['schema']['properties']['script'],{'type':'string','minLength':1,'maxLength':3000})
                self.assertIsNone(record['calls'][0]['repair_metadata'])
                self.assertEqual(record['calls'][1]['repair_metadata'],json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['previous_rejection'])
                self.assertEqual(record['calls'][1]['repair_metadata']['script_parser_reason'],'TRAILING_UNTERMINATED_TEXT')
                self.assertNotIn(SCRIPT,json.dumps(record))

    def test_failed_script_is_not_trimmed_completed_or_normalized(self):
        for mode in ('no_terminal','fragment','over_limit'):
            traces=[]
            with self.subTest(mode=mode),HybridHarness('C2') as h:
                text=(SCRIPT[:-1] if mode=='no_terminal' else SCRIPT+' The conclusion depends on')
                text=text+' '*(3000-len(text))
                if mode=='over_limit':text+='x'
                h.data['script']=text
                with patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code,422)
                record=metadata.project(traces[-1]['listening_native'])
                for a in record['attempts']:
                    self.assertEqual([r['characters'] for r in a['script_checkpoints']],[len(text)]*2)
                    self.assertNotIn('FROZEN_OUTPUT',[r['point'] for r in a['script_checkpoints']])
                self.assertEqual(len(h.calls),2);self.assertIsNone(h.row)

    def test_contract_changes_with_actual_prompt_schema_and_in_memory_code(self):
        records=[]
        def run():
            traces=[]
            with HybridHarness('C2') as h,patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                self.assertEqual(h.generate().status_code,200)
            records.append(metadata.project(traces[-1]['listening_native'])['calls'][0]['hybrid_contract'])
        run()
        with patch.object(hybrid,'SCRIPT_PROMPT',hybrid.SCRIPT_PROMPT+' Synthetic instruction.'):run()
        schema=copy.deepcopy(hybrid.SCRIPT_SCHEMA);schema['properties']['script']['description']='Synthetic description.'
        with patch.object(hybrid,'SCRIPT_SCHEMA',schema):run()
        original=hybrid._content
        def changed(value,limit,field):return original(value,limit,field)
        with patch.object(hybrid,'_content',changed):run()
        self.assertNotEqual(records[0]['prompt_sha256'],records[1]['prompt_sha256'])
        self.assertNotEqual(records[0]['schema_sha256'],records[2]['schema_sha256'])
        self.assertNotEqual(records[0]['loaded_code_sha256'],records[3]['loaded_code_sha256'])
        self.assertEqual(len({r['config_sha256'] for r in records}),4)

    def test_fingerprint_failure_cannot_change_generation_acceptance(self):
        with HybridHarness('C2') as h,patch('app.core.runtime_attestation.fingerprint',side_effect=RuntimeError('PRIVATE')):
            self.assertEqual(h.generate().status_code,200)
            self.assertEqual(len(h.calls),3)


class ProjectionTests(unittest.TestCase):
    def test_projection_removes_injected_text_invalid_hashes_and_unbounded_metadata(self):
        traces=[]
        with HybridHarness('C2') as h,patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
            self.assertEqual(h.generate().status_code,200)
        r=traces[-1]['listening_native'];a=r['attempts'][0];c=r['calls'][0]
        a['content_invalid_field']='PRIVATE';a['content_invalid_subreason']='PRIVATE'
        a['script_checkpoints'].append({'point':'PRIVATE','characters':9999999999,'text':'PRIVATE'})
        c['hybrid_contract']={'prompt_sha256':'PRIVATE','unexpected':'PRIVATE'}
        c['repair_metadata']={'code':'PRIVATE','content_invalid_field':'PRIVATE','raw':'PRIVATE'}
        projected=metadata.project(r)
        self.assertNotIn('PRIVATE',json.dumps(projected))
        self.assertLessEqual(len(json.dumps(projected,separators=(',',':')).encode()),metadata.MAX_BYTES)
