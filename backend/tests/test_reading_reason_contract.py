"""Invented exhaustive reason matrix; no provider calls or private fixtures."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
from openai.types.shared.response_format_json_schema import ResponseFormatJSONSchema
from app.services import reading_semantics as semantic
from app.services.reading_reason_contract import REASON_MATRIX, allowed_reasons, reason_instructions
from app.services.exercise_design import LEVELS
from test_reading_semantic_verifier import pending, verdict, envelope


def schema_accepts(schema, value):
    """Independent evaluator of the small emitted subset, not parser calls."""
    if 'anyOf' in schema:
        return any(schema_accepts(branch, value) for branch in schema['anyOf'])
    types = schema.get('type', [])
    if isinstance(types, str): types = [types]
    typed = {'object': type(value) is dict, 'array': type(value) is list,
             'integer': type(value) is int, 'boolean': type(value) is bool,
             'string': type(value) is str, 'null': value is None}
    if types and not any(typed[t] for t in types): return False
    if 'enum' in schema and value not in schema['enum']: return False
    if type(value) is int:
        if value < schema.get('minimum', value) or value > schema.get('maximum', value): return False
    if type(value) is dict:
        if not set(schema.get('required', ())) <= set(value): return False
        properties = schema.get('properties', {})
        if schema.get('additionalProperties') is False and not set(value) <= set(properties): return False
        return all(schema_accepts(properties[k], v) for k, v in value.items())
    if type(value) is list:
        if not schema.get('minItems', 0) <= len(value) <= schema.get('maxItems', len(value)): return False
        return all(schema_accepts(schema['items'], item) for item in value)
    return True


class ReasonContractTests(unittest.TestCase):
    def pool(self, kind):
        return [pending(kind, 'What is supported?', 'A calm room', 'The room was calm.')]

    def test_exhaustive_type_verdict_reason_prompt_schema_parser_agreement(self):
        self.assertEqual(set(REASON_MATRIX), {t for _, types in LEVELS.values() for t in types})
        for kind in REASON_MATRIX:
            pool = self.pool(kind)
            schema = semantic.response_format(pool)['json_schema']['schema']
            for v in semantic.VERDICTS:
                for reason in semantic.REASONS:
                    with self.subTest(kind=kind, verdict=v, reason=reason):
                        row = verdict(0, kind, v == 'SUPPORTED', reason)
                        row['semantic_verdict'] = v
                        data = {'results': [row]}
                        valid = reason in allowed_reasons(kind, v)
                        self.assertEqual(schema_accepts(schema, data), valid)
                        if valid:
                            approved = semantic.parse_results(data, pool)
                            self.assertEqual(len(approved), int(v == 'SUPPORTED'))
                        else:
                            self.assertEqual(semantic.parse_results(data, pool), [])
        self.assertIn(reason_instructions(), semantic.INSTRUCTIONS)
        lines = reason_instructions().splitlines()[1:-1]
        reconstructed = {}
        for line in lines:
            kinds, remaining = line.split(' / ')
            v, reasons = remaining.rstrip('.').split(': ')
            for kind in kinds.split(', '): reconstructed[kind, v] = tuple(reasons.split(', '))
        self.assertEqual(reconstructed, {(kind, v): allowed_reasons(kind, v)
                         for kind in REASON_MATRIX for v in semantic.VERDICTS})

    def test_wrong_key_nonunique_and_negative_candidates_do_not_fail_batch(self):
        for kind in REASON_MATRIX:
            pool = self.pool(kind)
            schema = semantic.response_format(pool)['json_schema']['schema']
            for key, unique in [(1, True), (None, True), (0, False)]:
                row = verdict(0, kind); row.update(supported_option_index=key, unique_answer=unique)
                self.assertTrue(schema_accepts(schema, {'results': [row]}))
                self.assertEqual(semantic.parse_results({'results': [row]}, pool), [])
                self.assertEqual(pool[0].question.correct_index, 0)
            row = verdict(0, kind, False, 'MULTIPLE_DEFENSIBLE_OPTIONS')
            row['semantic_verdict'] = 'UNCERTAIN'
            self.assertEqual(semantic.parse_results({'results': [row]}, pool), [])
        pool = self.pool('detail') + self.pool('vocabulary')
        rows = [verdict(0, 'detail', False), verdict(1, 'vocabulary')]
        self.assertEqual(semantic.parse_results({'results': rows}, pool), [pool[1].question])

    def test_schema_indices_follow_server_types_reordered_output_and_bounds(self):
        pool = [self.pool(kind)[0] for kind in REASON_MATRIX]
        rows = [verdict(i, p.question.question_type) for i, p in enumerate(pool)]
        schema = semantic.response_format(pool)['json_schema']['schema']
        self.assertTrue(schema_accepts(schema, {'results': list(reversed(rows))}))
        for i, p in enumerate(pool):
            bad = copy.deepcopy(rows)
            bad[i]['reason_code'] = next(r for r in semantic.POSITIVE
                                        if r not in allowed_reasons(p.question.question_type, 'SUPPORTED'))
            self.assertFalse(schema_accepts(schema, {'results': bad}))
        for bad in ([], [pool[0]] * 21, self.pool('unknown')):
            with self.assertRaises(ValueError): semantic.response_format(bad)
        largest = [pool[i % len(pool)] for i in range(20)]
        fmt = semantic.response_format(largest)
        validated = ResponseFormatJSONSchema.model_validate(fmt)
        self.assertEqual(validated.model_dump(exclude_none=True, by_alias=True), fmt)
        keywords = {'type', 'properties', 'required', 'additionalProperties',
                    'enum', 'minimum', 'maximum', 'items', 'minItems', 'maxItems', 'anyOf','minLength','maxLength'}
        def walk(node):
            self.assertTrue(set(node) <= keywords)
            for child in node.get('properties', {}).values(): walk(child)
            if 'items' in node: walk(node['items'])
            for child in node.get('anyOf', []): walk(child)
            if node.get('type') == 'object':
                self.assertFalse(node['additionalProperties'])
                self.assertEqual(set(node['required']), set(node['properties']))
        walk(fmt['json_schema']['schema'])

    def test_wire_request_uses_same_canonical_schema_and_prompt_once(self):
        pool = self.pool('detail') + self.pool('vocabulary')
        create = AsyncMock(return_value=envelope({'results': [verdict(0, 'detail'), verdict(1, 'vocabulary')]}))
        client = NS(chat=NS(completions=NS(create=create)))
        result = asyncio.run(semantic.verify(client, 'invented-model', pool))
        self.assertEqual(len(result), 2)
        self.assertEqual(create.await_count, 1)
        args = create.call_args.kwargs
        self.assertEqual(args['response_format'], semantic.response_format(pool))
        self.assertEqual(args['messages'][0]['content'], semantic.INSTRUCTIONS)
        self.assertEqual(args['max_tokens'], 12000)
        self.assertEqual(args['temperature'], 0)
        self.assertEqual(json.loads(args['messages'][1]['content']), semantic.payload(pool))

    def test_historical_reason_pattern_remains_invalid_without_fabricated_relabel(self):
        pool = self.pool('detail')
        row = verdict(0, 'detail', reason='SUPPORTED_CONTEXTUAL_DEFINITION')
        self.assertFalse(schema_accepts(semantic.response_format(pool)['json_schema']['schema'], {'results': [row]}))
        self.assertEqual(semantic.parse_results({'results': [row]}, pool), [])


if __name__ == '__main__': unittest.main()
