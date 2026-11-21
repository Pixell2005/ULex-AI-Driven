"""Local bounded source/task capability; semantic verification remains authoritative."""
import re

SELF_MODES=('PERSONAL_DESCRIPTION','PERSONAL_REFLECTION','OPINION')
CONTEXT_MODES=('CONTEXT_EXPLANATION','CONTEXT_PERSONAL_COMPARISON','ORAL_SUMMARY')
COMMUNICATIVE=re.compile(r'^(?:\d+[.)]\s*|[-*]\s*)?(?:describe|discuss|compare|tell|talk|ask|answer|give|explain|share|imagine|suggest|reflect)\b',re.I)


def signals(text,catalog):
    units=[item['quote'] for item in catalog.values()]
    turns=sum(bool(re.match(r'^[A-Z][A-Za-z -]{0,30}:\s+',unit)) for unit in units)
    instructions=sum(bool(COMMUNICATIVE.match(unit.strip())) for unit in units)
    facts=sum(not COMMUNICATIVE.match(unit.strip()) and not unit.rstrip().endswith('?') for unit in units)
    return {'usable_characters':sum(len(unit) for unit in units),'complete_sentences':len(units),
        'catalog_items':len(catalog),'factual_statements':facts,'dialogue_turns':turns,
        'communicative_instruction':bool(instructions),'rich_context':facts>=2 or turns>=2}


def compatible_modes(text,catalog):
    facts=signals(text,catalog)
    modes=list(SELF_MODES)
    if facts['rich_context']:
        modes.extend(('SCENARIO_ROLEPLAY','PROBLEM_SOLVING'))
        modes.extend(CONTEXT_MODES)
    elif re.search(r'\b(?:imagine|role.play|pretend|act as)\b',text,re.I) and facts['communicative_instruction']:
        modes.append('SCENARIO_ROLEPLAY')
    if facts['dialogue_turns']>=2:modes.append('DIALOGUE_RESPONSE')
    return tuple(modes)


def compatible(mode,form,text,catalog):
    if mode not in compatible_modes(text,catalog):return False
    if form=='CONTEXT_GROUNDED' and not signals(text,catalog)['rich_context']:return False
    return form in ('SELF_CONTAINED','CONTEXT_GROUNDED')
