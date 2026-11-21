"""Exact approved Writing-only delta adapter; historical baselines stay intact."""
import hashlib
import subprocess
from pathlib import Path

DELTAS = {'backend/app/services/grounding.py': {'before': '8b55c3b34b58a70ffb17d5782cd58e870b7d5c4baa65ded759b660a132b1ce6b',
                                       'old_hash': 'dd3a24b143fb27ab4a694781663745b91414493b3baf01bdf322f7b1ffe028c8',
                                       'chunks': [('})\n'
                                                   '\n'
                                                   '\n'
                                                   'def _minimal_auxiliary_edit(fragment, correction):\n'
                                                   '    """One directional base-form repair after an '
                                                   'unchanged auxiliary.\n'
                                                   '\n'
                                                   '    Explicit forms only; not stemming, synonym matching '
                                                   'or tense substitution.\n'
                                                   '    Every other word token, including subject, negation '
                                                   'and time, stays fixed.\n'
                                                   '    """\n'
                                                   "    original = re.findall(r'\\w+', fragment)\n"
                                                   "    corrected = re.findall(r'\\w+', correction)\n"
                                                   '    if len(original) != len(corrected):\n'
                                                   '        return False\n'
                                                   '    edits = [(i, a, b) for i, (a, b) in '
                                                   'enumerate(zip(original, corrected))\n'
                                                   '             if a.casefold() != b.casefold()]\n'
                                                   '    if len(edits) != 1:\n'
                                                   '        return False\n'
                                                   '    index, before, after = edits[0]\n'
                                                   "    forms = {'works': 'work', 'worked': 'work', "
                                                   "'working': 'work',\n"
                                                   "             'cooks': 'cook', 'cooked': 'cook', "
                                                   "'cooking': 'cook',\n"
                                                   "             'speaks': 'speak', 'speaking': 'speak'}\n"
                                                   '    if not before.islower() or not after.islower() or '
                                                   'forms.get(before) != after:\n'
                                                   '        return False\n'
                                                   "    spans = list(re.finditer(r'\\w+', fragment))\n"
                                                   '    start, end = spans[index].span()\n'
                                                   '    if fragment[:start] + after + fragment[end:] != '
                                                   'correction:\n'
                                                   '        return False\n'
                                                   '    previous = index - 1\n'
                                                   '    if previous >= 0 and original[previous].lower() == '
                                                   "'not':\n"
                                                   '        previous -= 1\n'
                                                   '    return (previous >= 0 and original[previous].lower() '
                                                   'in {\n'
                                                   "        'do', 'does', 'did', 'can', 'could', 'will', "
                                                   "'would', 'should', 'must', 'may', 'might'}\n"
                                                   "        and re.fullmatch(r'\\s+(?:not\\s+)?', "
                                                   'fragment[spans[previous].end():start]) is not None)\n'
                                                   '\n'
                                                   '\n'
                                                   'class CorrectionRelationInvalid(ValueError):\n'
                                                   '    """Fixed diagnostic label only; preserve the '
                                                   'existing public/retry message."""\n'
                                                   '    def __init__(self, category):\n',
                                                   '})\n'
                                                   '\n'
                                                   '\n'
                                                   'class CorrectionRelationInvalid(ValueError):\n'
                                                   '    """Fixed diagnostic label only; preserve the '
                                                   'existing public/retry message."""\n'
                                                   '    def __init__(self, category):\n'),
                                                  ('        self.category = category\n'
                                                   '\n'
                                                   '\n'
                                                   'def related_correction(fragment, correction, example, '
                                                   'explanation, *, writing_auxiliary=False):\n'
                                                   '    before, after = terms(fragment), terms(correction)\n'
                                                   '    if fragment.strip().casefold() == '
                                                   'correction.strip().casefold():\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_CORRECTION_UNCHANGED')\n"
                                                   '    if not before:\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_EVIDENCE_TERMS_EMPTY')\n"
                                                   '    if before != after and not '
                                                   '(_minimal_verb_edit(fragment, correction)\n'
                                                   '                                or writing_auxiliary and '
                                                   '_minimal_auxiliary_edit(fragment, correction)):\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_CORRECTION_CONTENT_MISMATCH')\n"
                                                   '    if not after <= terms(example):\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_EXAMPLE_MISSING_CORRECTED_CONTENT')\n",
                                                   '        self.category = category\n'
                                                   '\n'
                                                   '\n'
                                                   'def related_correction(fragment, correction, example, '
                                                   'explanation):\n'
                                                   '    before, after = terms(fragment), terms(correction)\n'
                                                   '    if fragment.strip().casefold() == '
                                                   'correction.strip().casefold():\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_CORRECTION_UNCHANGED')\n"
                                                   '    if not before:\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_EVIDENCE_TERMS_EMPTY')\n"
                                                   '    if before != after and not '
                                                   '_minimal_verb_edit(fragment, correction):\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_CORRECTION_CONTENT_MISMATCH')\n"
                                                   '    if not after <= terms(example):\n'
                                                   '        raise '
                                                   "CorrectionRelationInvalid('WRITING_EXAMPLE_MISSING_CORRECTED_CONTENT')\n")],
                                       'crlf': True},
 'backend/app/services/learning_review.py': {'before': 'a2f45bb7c8eb61d541c45679cd7e4fbeb3324372b9fcc5a0458e65d13ab4844b',
                                             'old_hash': '85699efa1279e5a41619897d91be680f852c3834ebe8062c77aabab37a869162',
                                             'chunks': [("        if not row['issue'] and (row['correction'] "
                                                         "or row['improved_example']):\n"
                                                         "            raise ValueError('Do not invent "
                                                         "corrections for a criterion without an issue.')\n"
                                                         "        if row['issue'] and not (speaking and "
                                                         'semantic_speaking):\n'
                                                         '            related_correction(fragment, '
                                                         "row['correction'], row['improved_example'], "
                                                         "row['explanation'], writing_auxiliary=not "
                                                         'speaking)\n'
                                                         '        cleaned.append(row)\n'
                                                         "    improved = text(data.get('improved_version'), "
                                                         'nullable=not (speaking and semantic_speaking), '
                                                         "category=SPEAKING_TEXT_FIELDS['improved_version'])\n"
                                                         '    if improved and not (speaking and '
                                                         'semantic_speaking):\n',
                                                         "        if not row['issue'] and (row['correction'] "
                                                         "or row['improved_example']):\n"
                                                         "            raise ValueError('Do not invent "
                                                         "corrections for a criterion without an issue.')\n"
                                                         "        if row['issue'] and not (speaking and "
                                                         'semantic_speaking):\n'
                                                         '            related_correction(fragment, '
                                                         "row['correction'], row['improved_example'], "
                                                         "row['explanation'])\n"
                                                         '        cleaned.append(row)\n'
                                                         "    improved = text(data.get('improved_version'), "
                                                         'nullable=not (speaking and semantic_speaking), '
                                                         "category=SPEAKING_TEXT_FIELDS['improved_version'])\n"
                                                         '    if improved and not (speaking and '
                                                         'semantic_speaking):\n')],
                                             'crlf': True},
 'backend/app/services/openai_service.py': {'before': '353890be781885623becd2d7f9ad4751c6c9f1e2b5e9d0ae0dfef05dea330c18',
                                            'old_hash': '8f73dddf14339b5464d53878feb873f208ead3d5db70cd3ea99d9573fd9d0d67',
                                            'chunks': [("    'The correction must differ from the original "
                                                        "beyond surrounding whitespace or letter case. '\n"
                                                        "    'Preserve unrelated content words, entities, "
                                                        'numbers, time expressions, negation, facts and '
                                                        "intended meaning; '\n"
                                                        "    'do not add ideas, remove important meaning, "
                                                        'substitute synonyms or rewrite the whole sentence '
                                                        "for style. '\n"
                                                        "    'Keep the same non-empty normalized "
                                                        'content-word set except for narrowly supported '
                                                        "grammatical verb-form edits. '\n"
                                                        "    'Supported single-word inflections are "
                                                        'play/plays/played/playing, '
                                                        "study/studies/studied/studying, '\n"
                                                        "    'watch/watches/watched/watching and "
                                                        'wake/wakes/waking; these are continuity checks, not '
                                                        "permission to change tense or meaning. '\n"
                                                        "    'After an unchanged do/does/did or modal "
                                                        'auxiliary (optionally followed by not), a single '
                                                        "works/worked/working -> work, '\n"
                                                        "    'cooks/cooked/cooking -> cook or "
                                                        'speaks/speaking -> speak edit is also supported. '
                                                        "All other word tokens must stay unchanged. '\n"
                                                        "    'Do not rely on arbitrary paraphrases, "
                                                        "synonyms, stemming or other inflections. '\n"
                                                        "    'Choose the smallest exact original fragment "
                                                        'that contains the genuine issue and enough grammar '
                                                        "context; never alter the evidence. '\n"
                                                        "    'improved_example must demonstrate the SAME "
                                                        'minimal edit and contain all corrected content '
                                                        "words; '\n"
                                                        "    'prefer the corrected fragment itself, without "
                                                        "unrelated additions. '\n"
                                                        "    'The optional full improved_version still "
                                                        'requires the unchanged full-answer normalized '
                                                        "content set; '\n"
                                                        "    'use improved_version=null if a verb-form "
                                                        'correction cannot meet that stricter full-answer '
                                                        "check. '\n"
                                                        "    'explanation must name the actual edited words "
                                                        'and explain why this specific edit fixes the issue. '
                                                        "'\n"
                                                        "    'Do not invent an issue or rewrite acceptable "
                                                        'English for naturalness, elegance or style '
                                                        "preference. '\n"
                                                        "    'If the original is acceptable use issue=null, "
                                                        'correction=null, improved_example=null, with honest '
                                                        "useful reinforcement. '\n"
                                                        "    'Retain every required criterion field and any "
                                                        'already-valid assessment compatible with these '
                                                        "rules. '\n"
                                                        "    'If a genuine correction cannot satisfy the "
                                                        'contract, do not disguise the error as correct or '
                                                        "fabricate a successful assessment. '\n"
                                                        ')\n'
                                                        'WRITING_FEEDBACK_SCHEMA = {\n'
                                                        "    'score': 'required JSON integer 0-100 "
                                                        "inclusive',\n",
                                                        "    'The correction must differ from the original "
                                                        "beyond surrounding whitespace or letter case. '\n"
                                                        "    'Preserve unrelated content words, entities, "
                                                        'numbers, time expressions, negation, facts and '
                                                        "intended meaning; '\n"
                                                        "    'do not add ideas, remove important meaning, "
                                                        'substitute synonyms or rewrite the whole sentence '
                                                        "for style. '\n"
                                                        "    'The conservative validator requires the same "
                                                        'non-empty normalized content-word set in evidence '
                                                        "and correction; '\n"
                                                        "    'it does not recognize arbitrary paraphrases, "
                                                        "synonyms or inflection changes as equivalent. '\n"
                                                        "    'Keep original content words rather than "
                                                        "relying on semantic similarity. '\n"
                                                        "    'improved_example must demonstrate the SAME "
                                                        'minimal edit and contain all corrected content '
                                                        "words; '\n"
                                                        "    'prefer the corrected fragment itself, without "
                                                        "unrelated additions. '\n"
                                                        "    'explanation must name the actual edited words "
                                                        'and explain why this specific edit fixes the issue. '
                                                        "'\n"
                                                        "    'Do not invent an issue or rewrite acceptable "
                                                        'English for naturalness, elegance or style '
                                                        "preference. '\n"
                                                        "    'If the original is acceptable use issue=null, "
                                                        'correction=null, improved_example=null, with honest '
                                                        "useful reinforcement. '\n"
                                                        ')\n'
                                                        'WRITING_FEEDBACK_SCHEMA = {\n'
                                                        "    'score': 'required JSON integer 0-100 "
                                                        "inclusive',\n")],
                                            'crlf': True},
 'frontend/src/pages/student/Exercise.tsx': {'before': '4919e5fff663268b69c0b6226b6f38adef8913ccfb5ade5f8c4cf45b3385edab',
                                             'old_hash': 'c133f7d363ebf0ef44e970158961dec7a087fbbfb78e249a8dff63b2ceb9b3d4',
                                             'chunks': [('          const msg = userError(evalErr);\n'
                                                         '          console.error("ULex Exercise: request '
                                                         'event");\n'
                                                         '          setSubmitError(\n'
                                                         '            skill === "writing"\n'
                                                         '              ? "Writing evaluation failed. Your '
                                                         'answer has not been saved as a completed practice. '
                                                         'You can retry while remaining on this page. '
                                                         'Leaving may lose your unsaved text."\n'
                                                         '              : `Exercise saved but evaluation '
                                                         'failed: ${msg}. ` +\n'
                                                         '            `You can retry or go back. Your '
                                                         'session (${sessionId}) is already saved.`\n'
                                                         '          );\n'
                                                         '          return; // Do NOT navigate — evaluation '
                                                         'failed.\n',
                                                         '          const msg = userError(evalErr);\n'
                                                         '          console.error("ULex Exercise: request '
                                                         'event");\n'
                                                         '          setSubmitError(\n'
                                                         '            `Exercise saved but evaluation failed: '
                                                         '${msg}. ` +\n'
                                                         '            `You can retry or go back. Your '
                                                         'session (${sessionId}) is already saved.`\n'
                                                         '          );\n'
                                                         '          return; // Do NOT navigate — evaluation '
                                                         'failed.\n')],
                                             'crlf': True}}

def without_writing_targeted(name, data):
    from four_skill_test_support import before_four_skill
    data = before_four_skill(name, data)
    name = name.replace('\\', '/')
    item = DELTAS.get(name)
    if not item or hashlib.sha256(data).hexdigest() != item['before']:
        return data
    text = data.decode('utf-8').replace('\r\n', '\n')
    for current, original in item['chunks']:
        assert text.count(current) == 1, 'Writing delta no longer exact'
        text = text.replace(current, original, 1)
    restored = (text.replace('\n', '\r\n') if item['crlf'] else text).encode('utf-8')
    assert hashlib.sha256(restored).hexdigest() == item['old_hash']
    return restored


def historical_targeted(inventory):
    from four_skill_test_support import before_four_skill_inventory
    inventory = before_four_skill_inventory(inventory)
    return {name: DELTAS[name]['old_hash'] if name in DELTAS and digest == DELTAS[name]['before'] else digest
            for name, digest in inventory.items()}


def historical_tracked_paths(root):
    """Freeze HEAD's historical scope independently of newly staged additions.

    Complete inventory tests independently cover every current production file.
    """
    # This was HEAD when these historical comparisons were approved. A new
    # checkpoint must not add later modules to a pre-existing snapshot scope.
    # Current complete source inventories are checked independently.
    return subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', '258e73bb57575b088ecc2f1deb1b3bf7347a6b9a',
        'backend/app', 'frontend/src', 'supabase'], cwd=root, text=True).splitlines()


def historical_parser_code(function):
    name = 'backend/app/services/learning_review.py'
    from architecture_repair_test_support import before_architecture
    raw = before_architecture(name, (Path(__file__).resolve().parents[2] / name).read_bytes())
    if hashlib.sha256(raw).hexdigest() != DELTAS[name]['before']:
        return function.__code__
    original = without_writing_targeted(name, raw)
    module = compile(original, '<historical-writing-parser>', 'exec')
    return next(value for value in module.co_consts
                if hasattr(value, 'co_name') and value.co_name == function.__name__)
