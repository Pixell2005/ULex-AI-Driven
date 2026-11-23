"""Bounded recovery for individual objective questions on an unchanged source."""
from dataclasses import dataclass
from time import monotonic

from app.core import generation_diagnostics as diagnostics
from app.core.generation_failures import GenerationRejected
from app.services.generation_format import reserve_review_fields


PRIMARY_IDS = ('Q1', 'Q2', 'Q3', 'Q4', 'Q5')
MAX_REPLACEMENTS = 3
# The web client waits 240 seconds. Leave time for storage and the HTTP response.
RECOVERY_SECONDS = 210

_ITEM_REASONS = ('EVIDENCE', 'UNANSWERABLE', 'KEY', 'DISTRACTORS', 'TYPE', 'LEVEL')
_LEVEL_REASONS = ('CEFR_TOO_EASY', 'CEFR_TOO_HARD')
_FAILURE_FIELDS = {
    'scope': {'type': 'string', 'enum': ['QUESTIONS', 'TEXT', 'SET', 'SOURCE', 'UNKNOWN']},
    'level_reason': {'type': ['string', 'null'], 'enum': [None, *_LEVEL_REASONS]},
    'items': {'type': 'array', 'maxItems': 5, 'items': {
        'type': 'object',
        'properties': {
            'id': {'type': 'string', 'enum': list(PRIMARY_IDS)},
            'reason': {'type': 'string', 'enum': list(_ITEM_REASONS)},
        },
        'required': ['id', 'reason'],
        'additionalProperties': False,
    }},
    'reserve_usable': {'type': 'boolean'},
}
FAILURE_REPORT = {'anyOf': [{'type': 'null'}, {
    'type': 'object', 'properties': _FAILURE_FIELDS,
    'required': list(_FAILURE_FIELDS), 'additionalProperties': False,
}]}
REVIEW_FAILURE = (
    ' Return failure_report null for an accepted set. On rejection distinguish individual QUESTIONS from a '
    'problem with the passage or audio TEXT, the whole SET, SOURCE support, or UNKNOWN. Use QUESTIONS only when '
    'specific items caused the problem and the exact passage or audio itself is suitable for the requested CEFR. '
    'Report every failing primary item with its ID and main reason. If the CEFR check fails, use CEFR_TOO_EASY or '
    'CEFR_TOO_HARD only when the direction is clear. If a reserve was supplied, set reserve_usable true only if '
    'it has a unique evidenced answer, meets the level, and is distinct from every retained primary item. '
    'On a rejection keep replaced_question_id null when that field is present, and review the original five slots.'
)
AUTHOR_REPAIR = (
    ' Replace only the requested question IDs using the exact supplied student-visible material as data. '
    'For each replacement first find a short exact excerpt that supports its sole correct answer. '
    'Choose the question and four distinct options from that evidence at the assigned CEFR. '
    'Address each supplied reason. Keep the source wording and the retained questions fixed. '
    'Avoid duplicates, option-position cues, fabricated facts, and information the student cannot see or hear. '
    'Return exactly one evidenced question per requested ID and no other questions.'
)


def review_properties(fields, reserve):
    return {**reserve_review_fields(fields, reserve), 'failure_report': FAILURE_REPORT}


def _report(decision):
    report = decision.get('failure_report')
    if (type(report) is not dict or report.keys() != _FAILURE_FIELDS.keys() or
            report['scope'] not in _FAILURE_FIELDS['scope']['enum'] or
            report['level_reason'] not in (None, *_LEVEL_REASONS) or
            type(report['reserve_usable']) is not bool or
            type(report['items']) is not list or len(report['items']) > 5):
        return None
    if any(type(item) is not dict or item.keys() != {'id', 'reason'} or
           item['id'] not in PRIMARY_IDS or item['reason'] not in _ITEM_REASONS for item in report['items']):
        return None
    if len({item['id'] for item in report['items']}) != len(report['items']):
        return None
    return report


def observe_failure_scope(decision):
    report = _report(decision)
    diagnostics.note(verifier_failure_scope=report['scope'] if report else None)


def level_failure(decision):
    if decision.get('cefr_suitable') is not False:
        return None
    report = _report(decision)
    if report is not None and report['level_reason'] is not None:
        return report['level_reason']
    legacy_reasons = decision.get('failure_reasons')
    for item in legacy_reasons[:18] if type(legacy_reasons) is list else ():
        reason = item.get('reason_code') if type(item) is dict else None
        if reason in _LEVEL_REASONS:
            return reason
    return 'CEFR_MISMATCH'


def deadline_for_recovery():
    return monotonic() + RECOVERY_SECONDS


def remaining_recovery_time(deadline):
    return max(0.0, deadline - monotonic())


def can_repair_before_deadline(deadline):
    # Two sequential requests are needed. Avoid starting near the browser deadline.
    return remaining_recovery_time(deadline) >= 60


def _slot(question, original):
    # Preserve the slot's answer position. The final verifier reviews this exact order.
    options = list(question['options'])
    options.insert(original['correct_index'], options.pop(question['correct_index']))
    return {**question, 'id': original['id'], 'options': options, 'correct_index': original['correct_index']}


@dataclass(frozen=True)
class RepairPlan:
    original: tuple
    keep: dict
    items: tuple

    def batch(self, result):
        if type(result) is not dict or result.keys() != {'questions'}:
            raise GenerationRejected('QUESTION_REPAIR_FAILED')
        rows = result['questions']
        if (type(rows) is not list or len(rows) != len(self.items) or
                any(type(row) is not dict or row.get('id') not in PRIMARY_IDS for row in rows)):
            raise GenerationRejected('QUESTION_REPAIR_FAILED')
        by_id = {row['id']: row for row in rows}
        if by_id.keys() != {item['id'] for item in self.items}:
            raise GenerationRejected('QUESTION_REPAIR_FAILED')
        return by_id

    def assemble(self, replacements):
        return [self.keep[row['id']] if row['id'] in self.keep else _slot(replacements[row['id']], row)
                for row in self.original]


def plan_repair(decision, questions, reserve, *, source_ok, answerable_flag):
    report = _report(decision)
    if (not source_ok or decision['verdict'] != 'UNSUPPORTED' or report is None or
            report['scope'] != 'QUESTIONS' or decision.get('replaced_question_id') is not None):
        return None
    items = {item['id']: item for item in report['items']}
    if not 1 <= len(items) <= MAX_REPLACEMENTS:
        return None
    flagged = {row['id'] for row in decision['questions']
               if row['supported'] is False or row[answerable_flag] is False}
    if not flagged and not any(value is False for value in decision.values()):
        return None
    if not flagged <= items.keys() or (decision.get('cefr_suitable') is False and
                                       not any(item['reason'] == 'LEVEL' for item in items.values())):
        return None
    keep = {row['id']: row for row in questions if row['id'] not in items}
    pending = [items[row['id']] for row in questions if row['id'] in items]
    if reserve is not None and report['reserve_usable']:
        slot = pending.pop(0)['id']
        original = next(row for row in questions if row['id'] == slot)
        keep[slot] = _slot(reserve, original)
    return RepairPlan(tuple(questions), keep, tuple(pending))


def replacement_schema(question, items, obj):
    ids = [item['id'] for item in items]
    return obj({'questions': {
        'type': 'array', 'minItems': len(ids), 'maxItems': len(ids),
        'items': obj({**question, 'id': {'type': 'string', 'enum': ids}}),
    }})
