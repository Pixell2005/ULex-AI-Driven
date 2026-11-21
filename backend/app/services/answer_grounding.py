"""Bounded objective fact support, not general semantic entailment.
Grammar is normalized with closed rules; unknown content is never guessed.
"""
import re
from app.core import generation_diagnostics as diag
from app.core import deep_generation_diagnostics as deep

GRAMMAR = set('a an the he she they it them his her their its i we you is are was were be been being do does did has have had of to in on at and or for from with by what which why how when who whose where according based passage script sentence main subject mean inferred best describes about can will because'.split())
ALIASES = {}
for root, forms in {
    'walk':'walk walks walked walking', 'study':'study studies studied studying',
    'carry':'carry carries carried carrying', 'visit':'visit visits visited visiting',
    'begin':'begin begins began begun beginning start starts started starting',
    'purchase':'purchase purchases purchased purchasing buy buys bought buying',
    'live':'live lives lived living reside resides resided residing',
    'build':'build builds built building construct constructs constructed constructing',
    'decide':'decide decides decided deciding decision decisions',
    'develop':'develop develops developed developing development developments',
    'plant':'plant plants planted planting', 'join':'join joins joined joining',
    'cancel':'cancel cancels cancelled canceled cancelling canceling',
    'flood':'flood floods flooded flooding', 'improve':'improve improves improved improving',
    'help':'help helps helped helping benefit benefits benefited benefiting',
    'like':'like likes liked liking enjoy enjoys enjoyed enjoying',
    'calm':'calm quiet peaceful', 'open':'open opens opened opening',
    'grow':'grow grows grew grown growing', 'work':'work works worked working',
    'use':'use uses used using', 'arrive':'arrive arrives arrived arriving',
    'choice':'choice choices choosing',
    'go':'go goes went going',
    'teacher':'teacher teachers', 'student':'student students', 'book':'book books',
    'bag':'bag bags', 'garden':'garden gardens', 'flower':'flower flowers',
    'morning':'morning mornings', 'vegetable':'vegetable vegetables',
    'skill':'skill skills', 'umbrella':'umbrella umbrellas',
}.items():
    ALIASES.update({form:root for form in forms.split()})
NUMBERS = dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split(),map(str,range(21))))
NOUNS = {}
for forms in ['visitor visitors','bird birds','tree trees','animal animals','friend friends',
              'neighbor neighbors','person people','child children','library libraries',
              'river rivers','room rooms','house houses','lesson lessons','event events',
              'parent parents','reader readers','plant plants','color colors']:
    root,*variants=forms.split();NOUNS.update({word:root for word in [root,*variants]})
ALIASES.update(NOUNS)
NEGATION = set('not never no without neither nor avoid avoids avoided dislike dislikes disliked'.split())
VERBS = set('walk study carry visit begin purchase live build decide develop plant join cancel flood improve help like open grow work use arrive possess'.split())
COMMON = (set(ALIASES.values())-set(NOUNS.values())) | set('school program road class english color blue red rain atmosphere time preference purpose possession capital sentence noun verb answer fact located make made happen happened went go'.split())
COMMON |= set('monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december'.split())
COMMON |= set('earlier later after before during every each'.split())


def tokens(text):
    text = re.sub(r"\bwon['’]t\b", 'will not',text,flags=re.I)
    text = re.sub(r"\bcan['’]t\b|\bcannot\b", 'can not',text,flags=re.I)
    text = re.sub(r"\b(\w+)n['’]t\b",r'\1 not',text,flags=re.I)
    text = re.sub(r'\blocated\s+in\b','in',text,flags=re.I)
    text = re.sub(r'\b(?:made|make|makes|making)\s+(?:a|the)\s+decision\b','decide',text,flags=re.I)
    text = re.sub(r'\b(book|bag|garden|school|umbrella)s?\s+belonging\s+to\s+(\w+)',r'\2 possess \1',text,flags=re.I)
    # Possessives are explicit relations, not ignored wording. Borrowing a book
    # does not support ownership just because the owner and book tokens occur.
    text = re.sub(r"\b(\w+)['’]s\s+(?=(?:book|bag|garden|school|umbrella)s?\b)",r'\1 possess ',text,flags=re.I)
    text = re.sub(r"(\w)['’]s\b",r'\1',text)
    return [NUMBERS.get(word,ALIASES.get(word,word)) for word in re.findall(r'\w+',text.casefold())]


def facts(text):
    return set(tokens(text)) - GRAMMAR - NEGATION


def entities(text):
    found=set()
    for match in re.finditer(r'\b[A-Z][A-Za-z]*\b',text):
        word=match.group().lower()
        if word in GRAMMAR|set(NUMBERS) or ALIASES.get(word,word) in COMMON:continue
        # A bare/sentence-initial common noun option is not a proper name.
        # A noun-shaped name acting as a subject or used mid-question stays named.
        prefix=text[:match.start()].strip().lower()
        following=tokens(text[match.end():])
        subject=bool(following and (following[0] in VERBS|{'is','was','has','had','does','did'}))
        if word in NOUNS and prefix in ('','a','an','the') and not subject:continue
        found.add(word)
    return found


def subject_body(text):
    match=re.match(r'^(?:earlier|later|after|before|during|every|each|on|in|at)\b[^,;.!?\n]{0,70},\s*(.*)$',text,re.I)
    if match and not entities(text[:match.start(1)]):return match.group(1)
    return text


def clauses(text):
    result=[]
    for sentence in re.split(r'(?<=[.!?;])\s+|\n+|\s+(?:but|whereas|while|although|though|when|if|so that|that(?=\s+(?:he|she|they|it)\b))\s+|\s+(?=because\s)',text,flags=re.I):
        parts=re.split(r'\s+and\s+',sentence,flags=re.I)
        for index,part in enumerate(parts):
            if not part.strip(' ,'):continue
            if index and result and not (set(tokens(part)) & VERBS) and not entities(part):
                result[-1]+=' and '+part  # coordinated objects, same proposition
            else:result.append(part.strip(' ,'))
    return result


def quantity_pairs(text):
    values=tokens(text);pairs=set()
    for index,value in enumerate(values):
        if value.isdigit():
            following=[word for word in values[index+1:index+4] if word not in GRAMMAR and word not in {'blue','red','calm'}]
            if following and following[0] not in VERBS and not following[0].isdigit():pairs.add((value,following[0]))
    return pairs


def agent(text,verb):
    values=tokens(subject_body(text))
    if verb not in values:return set()
    index=values.index(verb)
    if verb=='visit' and index==len(values)-1 and re.search(r'\bvisit[.!]?$',text,re.I):return set()
    if 'by' in values[index+1:] and any(word in {'is','are','was','were','be','been'} for word in values[:index]):
        start=values.index('by',index+1)+1;chunk=values[start:]
    else:
        start=max([i+1 for i,word in enumerate(values[:index]) if word in {'because','but','and'}],default=0)
        chunk=values[start:index]
    return set(chunk) - GRAMMAR - NEGATION - VERBS


def causal(text):
    return bool(re.search(r'\b(?:because|due to|therefore|so|in order to|to improve|to learn|to help)\b',text,re.I) or set(tokens(text)) & {'help'})


def question_predicate(question):
    # Only explicit factual subject/predicate patterns. A nominal "garden
    # visit" or a metalinguistic "word used" is not an asserted action.
    match=re.search(r'\b(?:do|does|did)\s+(?:(?:a|an|the)\s+)?\w+\s+(?:not\s+)?(\w+)',question,re.I)
    if not match:match=re.search(r'^\s*who\s+(\w+)',question,re.I)
    word=ALIASES.get(match.group(1).lower(),match.group(1).lower()) if match else None
    return word if word in VERBS else None


def fail(reason,total,supported,category='ANSWER_NOT_SUPPORTED'):
    deep.failure(reason,category)
    diag.answer_check(total,supported,reason)
    message='Answer contradicts evidence' if category=='NEGATION_MISMATCH' else 'Evidence unrelated to question' if category=='QUESTION_NOT_RELEVANT' else 'Answer not supported by quoted evidence'
    raise diag.invalid(message,category)


def resolved_names(clause,context):
    body=subject_body(clause)
    body=re.sub(r'^because\s+','',body,flags=re.I)
    if not re.match(r'^(?:he|she|they|it)\b',body,re.I):return set()
    offset=context.find(clause)
    if offset<0:return set()
    previous=clauses(context[max(0,offset-250):offset])
    if not previous:return set()
    # At most two immediately adjacent propositions; context supplies identity
    # only. Require a named SUBJECT, not an object/owner/location mention.
    for prior in reversed(previous[-2:]):
        names=entities(prior);head=subject_body(prior)
        if names:
            return names if len(names)==1 and re.match(r'^'+re.escape(next(iter(names)))+r'\b\s+',head,re.I) else set()
        if not re.match(r'^(?:he|she|they|it)\b',head,re.I):return set()
    return set()


def relevance_support(clause,quote,question,answer,context):
    supported=facts(clause)|resolved_names(clause,context)
    # A positive cause is linked to its explicit effect for question relevance,
    # never for adding missing answer anchors or inheriting effect polarity.
    if re.match(r'^because\b',clause,re.I) and (re.match(r'^why\b',question,re.I) or re.match(r'^because\b',answer,re.I)):
        offset=quote.find(clause)
        preceding=clauses(quote[:offset]) if offset>=0 else []
        if preceding:supported |= facts(preceding[-1])|resolved_names(preceding[-1],context)
    return supported


def representation(question,answer,quote,context):
    """Diagnostic projection only; invoked lazily on explicit local opt-in.

    Never return context/PDF text. Functions are the same normalization helpers
    used by validation, without changing or deciding candidate acceptance.
    """
    return {'visited':False,'selected_clause':None,
        'answer_anchors':facts(answer),'question_relevance_anchors':facts(question),
        'question_predicate':question_predicate(question),
        'answer_entities':entities(answer),'question_entities':entities(question),
        'answer_numbers':{word for word in tokens(answer) if word.isdigit()},
        'answer_polarity':bool(set(tokens(answer)) & NEGATION),
        'answer_quantity_pairs':sorted(quantity_pairs(answer)),
        'answer_agents':{verb:agent(answer,verb) for verb in facts(answer)&VERBS},
        'clauses':[{'clause':clause,'anchors':facts(clause),
            'unsupported_answer_anchors':facts(answer)-(facts(clause)|resolved_names(clause,context)),
            'entities':entities(clause),'resolved_names':resolved_names(clause,context),
            'numbers':{word for word in tokens(clause) if word.isdigit()},
            'polarity':bool(set(tokens(clause)) & NEGATION),
            'quantity_pairs':sorted(quantity_pairs(clause)),
            'agents':{verb:agent(clause,verb) for verb in facts(answer)&VERBS},
            'causal_link':causal(clause)} for clause in clauses(quote)]}


def supporting_clause(question,answer,quote,context):
    anchors=facts(answer);total=len(anchors)
    if not anchors:fail('ANSWER_ANCHOR_MISSING',total,0)
    options=clauses(quote)
    named_answer=entities(answer);named_question=entities(question)
    named=named_answer or named_question
    matching=[clause for clause in options if anchors <= facts(clause)|resolved_names(clause,context)]
    if named and any(named & (entities(clause)|resolved_names(clause,context)) for clause in matching):
        matching=[clause for clause in matching if not entities(clause) or named & (entities(clause)|resolved_names(clause,context))]
    predicate=question_predicate(question)
    if predicate:
        matching=[clause for clause in matching if predicate in relevance_support(clause,quote,question,answer,context)]
    deep.matching(matching)
    if not matching:
        deep.step('no_matching_clause')
        count=max((len(anchors & facts(clause)) for clause in options),default=0)
        if named_answer and not named_answer <= entities(quote)|set().union(*(resolved_names(c,context) for c in options)):
            reason='ANSWER_ENTITY_MISMATCH'
        elif {word for word in anchors if word.isdigit()} - set(tokens(quote)):
            reason='ANSWER_NUMBER_MISMATCH'
        else:reason='ANSWER_LEXICAL_SUPPORT_LOW'
        fail(reason,total,count)
    polarity=bool(set(tokens(answer)) & NEGATION)
    if any(bool(set(tokens(clause)) & NEGATION)!=polarity for clause in matching):
        deep.step('polarity_conflict',lambda:next(clause for clause in matching if bool(set(tokens(clause)) & NEGATION)!=polarity))
        fail('ANSWER_POLARITY_MISMATCH',total,total,'NEGATION_MISMATCH')
    for clause in matching:
        if quantity_pairs(answer)-quantity_pairs(clause):
            deep.step('quantity_pair_mismatch',clause)
            continue
        # Same normalized predicate, same explicit agent; pronoun-only answers
        # may reuse an unambiguous evidence subject, not invent a new actor.
        if any(agent(answer,verb) and agent(clause,verb) and agent(answer,verb)!=agent(clause,verb) for verb in anchors & VERBS):
            deep.step('actor_mismatch',clause)
            continue
        if (re.match(r'^\s*because\b',answer,re.I) or re.match(r'^\s*why\b',question,re.I)) and not causal(clause):
            deep.step('causal_link_missing',clause)
            continue
        supported=relevance_support(clause,quote,question,answer,context)
        if not facts(question) & supported:
            deep.step('question_overlap_missing',clause)
            continue
        predicate=question_predicate(question)
        if predicate and predicate not in supported:
            deep.step('question_predicate_missing',clause)
            continue
        if named_question and not named_question <= supported:
            deep.step('question_entity_missing',clause)
            continue
        deep.step('supported',clause)
        diag.answer_check(total,total)
        return clause
    if all(quantity_pairs(answer)-quantity_pairs(clause) for clause in matching):
        fail('ANSWER_NUMBER_MISMATCH',total,total)
    if named_question and not any(named_question <= relevance_support(c,quote,question,answer,context) for c in matching):
        fail('ANSWER_ENTITY_MISMATCH',total,total,'QUESTION_NOT_RELEVANT')
    if any(agent(answer,v) and agent(c,v) and agent(answer,v)!=agent(c,v) for c in matching for v in anchors & VERBS):
        fail('ANSWER_ENTITY_MISMATCH',total,total)
    fail('ANSWER_ANCHOR_MISSING',total,total,'QUESTION_NOT_RELEVANT')


def supported_answer(question,answer,source,support,passage='',source_context=''):
    deep.observe('source',lambda:representation(question,answer,source,source_context or passage or source))
    supporting_clause(question,answer,source,source_context or passage or source)
    deep.observe('passage',lambda:representation(question,answer,support,passage or support))
    supporting_clause(question,answer,support,passage or support)
