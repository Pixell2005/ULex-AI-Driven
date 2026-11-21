"""Writing-only, closed grammar operations. No stemming or semantic equivalence.

Offsets are zero-based Python/Unicode code-point offsets (not UTF-16 bytes).
Only the patterns below establish an error; an arbitrary plausible rewrite does
not. This deliberately cannot represent every legitimate English correction.
"""
import re

KINDS = ('PRESENT_AGREEMENT', 'AUXILIARY_BASE', 'DESTINATION_TO', 'SINGULAR_ARTICLE')
REASONS = frozenset(('SCHEMA', 'QUOTE', 'OCCURRENCE', 'OFFSET', 'UNSUPPORTED_KIND',
                     'PRECONDITION', 'RECONSTRUCTION', 'EXAMPLE', 'EXPLANATION'))
FIELDS = {'original', 'occurrence', 'start', 'end', 'replacement', 'kind'}
# Reviewed verb forms, not a productive suffix or lemmatization rule. In
# particular read/read, wake/woke and other tense substitutions are NOT inferred.
FORMS = dict(zip(
    'play study watch wake work cook speak start finish walk live eat drink go run ride write learn help visit open close read give think'.split(),
    'plays studies watches wakes works cooks speaks starts finishes walks lives eats drinks goes runs rides writes learns helps visits opens closes reads gives thinks'.split()))
PAST = {'play':'played','study':'studied','watch':'watched','work':'worked','cook':'cooked'}
PROGRESSIVE = {'play':'playing','study':'studying','watch':'watching','wake':'waking',
               'work':'working','cook':'cooking','speak':'speaking'}
SUBJECT = r'(?:I|You|We|They|He|She|It|The lesson|The class|The bus|The train)'
THIRD = {'He','She','It','The lesson','The class','The bus','The train'}
# Closed count-noun pairs: no suffix guessing, unknown heads, collective nouns,
# coordinated/relative subjects or arbitrary proper names. Number is explicit.
COUNT_NOUNS = dict(zip(
    'student teacher developer customer stakeholder prototype product reader writer worker visitor engineer device computer machine system tool lesson bus train person child'.split(),
    'students teachers developers customers stakeholders prototypes products readers writers workers visitors engineers devices computers machines systems tools lessons buses trains people children'.split()))
NOMINAL_THIRD = frozenset(article+' '+noun for article in ('A','An','The') for noun in COUNT_NOUNS)
NOMINAL_PLURAL = frozenset(subject for noun in COUNT_NOUNS.values() for subject in ('The '+noun,noun.capitalize()))
NOMINAL_SUBJECT = '(?:'+'|'.join(re.escape(s) for s in sorted(NOMINAL_THIRD | NOMINAL_PLURAL, key=lambda s: (-len(s),s)))+')'
BOUNDED_SUBJECT = '(?:'+SUBJECT+'|'+NOMINAL_SUBJECT+')'
NOMINAL_CONTRACT = (
    ' Additional bounded subjects are A/An/The plus ONE of these singular count nouns, '
    'or The plus its listed plural, or the capitalized bare plural: '+
    ', '.join(noun+'/'+plural for noun,plural in COUNT_NOUNS.items())+'. '
    'Singular determiners/heads require third-person present; listed plural heads require base present. '
    'For these count-noun subjects, a simple present agreement error does not need a habitual-time phrase, '
    'but past/future context is still rejected. This additional list excludes collective or ambiguous heads; '
    'unknown, coordinated and relative-clause subjects remain unsupported. Original subjects outside this list retain their existing rules. '
)
CONTRACT = (
    ' WRITING_OPERATION_V1: Every criteria_reviews row MUST include correction_operation, null when issue is null. '
    'For EVERY issue, including a GRAMMAR issue, use exactly {original:string, occurrence:integer, start:integer, end:integer, replacement:string, kind:string}. '
    'original equals evidence_from_student_answer, an exact <=250-character complete simple sentence in student_answer. '
    'occurrence is the zero-based occurrence of that exact string in student_answer (including overlapping matches). '
    'start/end are zero-based Unicode CODE POINT offsets into original, end exclusive; never UTF-16 offsets or byte offsets. '
    'Only ONE local edit is permitted. The server reconstructs original[:start]+replacement+original[end:]. '
    'correction MUST equal that reconstruction; improved_example MUST equal correction exactly. '
    'kind is PRESENT_AGREEMENT, AUXILIARY_BASE, DESTINATION_TO or SINGULAR_ARTICLE. '
    'PRESENT_AGREEMENT: one reviewed base/third-person verb error immediately after an explicit simple subject, '
    'with daily or every day/morning/evening/night/week indicating habitual present, or a bounded count-noun subject as specified below; no past/future context. '
    'AUXILIARY_BASE: one reviewed non-base verb after a subject and unchanged grammatical do/does/did/modal, optionally not, including explicit negative contractions. '
    'DESTINATION_TO: insert "to " before campus/school after a correctly agreed go/goes. '
    'SINGULAR_ARTICLE: insert "a " before a bare singular book/letter/story/report after a correctly agreed read/reads or write/writes. '
    'Supported subjects: I, You, We, They, He, She, It, The lesson, The class, The bus, The train. '
    +NOMINAL_CONTRACT+
    'Reviewed base/third pairs: '+', '.join(base+'/'+third for base,third in FORMS.items())+'. '
    'Auxiliary non-base forms additionally include '+', '.join(sorted(set(PAST.values())|set(PROGRESSIVE.values())))+'. '
    'NON-GRAMMAR ISSUES: content, vocabulary or organization rows cannot use a null operation to assert a correction. '
    'EVERY asserted correction requires one of the supported operations above; no arbitrary expansions or paraphrases. '
    'A nonlocal weakness (missing detail, incomplete coverage, limited range, weak development or organization) '
    'is coaching, not proof of a false factual statement. Never invent supporting facts or relabel a real weakness as handled well. '
    'Version 1 cannot represent such an issue without a validated local correction: if no supported operation represents it, '
    'the feedback is unrepresentable under this contract and must fail validation, not fabricate success. '
    'General future practice recommendations may use existing improvements/practice_tip fields, but these do not replace a real issue. '
    'Do not invent an issue in a correct original. Unsupported or ambiguous corrections cannot be represented as valid operations; '
    'never relabel a genuine uncorrectable issue as handled well. No synonyms, changes of tense/facts/participants, multiple edits or clause rewrites. '
    'explanation must mention the edited form and the operation (agreement/subject, base/auxiliary, destination, or article) for every asserted correction. '
    'Keep improved_version null unless it independently meets the existing whole-answer policy. '
)



class InvalidOperation(ValueError):
    def __init__(self, reason, criterion=None, kind=None):
        super().__init__('Invalid Writing correction operation.')
        self.reason = reason if reason in REASONS else 'SCHEMA'
        self.criterion = criterion if criterion in ('content','grammar','vocabulary','organization') else None
        self.kind = kind if kind in KINDS else None


def _occurrences(answer, original):
    start = 0
    while True:
        index = answer.find(original, start)
        if index < 0: return
        yield index
        start = index + 1


def reconstruct(row, answer):
    """Validate one claimed issue, returning only the authoritative correction."""
    op = row.get('correction_operation')
    criterion = row.get('criterion')
    kind = op.get('kind') if isinstance(op,dict) else None
    def reject(reason): raise InvalidOperation(reason,criterion,kind)
    if not isinstance(op,dict) or set(op)!=FIELDS: reject('SCHEMA')
    original=op['original']
    if not isinstance(original,str) or not original or len(original)>250 or original!=row.get('evidence_from_student_answer'):
        reject('QUOTE')
    found=list(_occurrences(answer,original))
    occurrence=op['occurrence']
    if type(occurrence) is not int or not 0<=occurrence<len(found): reject('OCCURRENCE')
    # A clipped phrase must not hide a subject, auxiliary, negation or another
    # clause. Require an entire sentence at an authoritative answer boundary.
    prefix=answer[:found[occurrence]].rstrip()
    if prefix and prefix[-1] not in '.!?': reject('PRECONDITION')
    if not re.fullmatch(r'[^.!?;:\n"“”]+\.',original): reject('PRECONDITION')
    start,end,replacement=op['start'],op['end'],op['replacement']
    if type(start) is not int or type(end) is not int or not 0<=start<=end<=len(original) or not isinstance(replacement,str) or len(replacement)>32:
        reject('OFFSET')
    if kind not in KINDS: reject('UNSUPPORTED_KIND')
    expected=None; target=None
    if kind=='PRESENT_AGREEMENT':
        previous=re.split(r'[.!?]',prefix)[-2] if prefix else ''
        if re.search(r'\b(?:yesterday|last|ago|tomorrow|next|used to|in [12]\d{3})\b',previous+' '+original,re.I):
            reject('PRECONDITION')
        match=re.fullmatch(r'('+BOUNDED_SUBJECT+r') ([a-z]+)( [^.!?;:\n]+)[.!?]',original)
        if match and (match[1] in NOMINAL_THIRD | NOMINAL_PLURAL or re.search(r'\b(?:daily|every (?:day|morning|evening|night|week))\b',match[3])):
            subject,verb=match[1],match[2]
            third=subject in THIRD or subject in NOMINAL_THIRD
            if third and verb in FORMS: expected=FORMS[verb]
            elif not third and verb in FORMS.values(): expected=next(base for base,third in FORMS.items() if third==verb)
            target=match.span(2)
    elif kind=='AUXILIARY_BASE':
        match=re.fullmatch(r'('+BOUNDED_SUBJECT+r") (do|does|did|can|could|will|would|should|must|may|might|don't|doesn't|didn't|can't|couldn't|won't|wouldn't|shouldn't|mustn't)(?: not)? ([a-z]+)(?: [^.!?;:\n]+)?[.!?]",original)
        third=bool(match and (match[1] in THIRD or match[1] in NOMINAL_THIRD))
        if match and not (match[2] in ('does',"doesn't") and not third or match[2] in ('do',"don't") and third):
            variants={form:base for base,form in FORMS.items()}
            variants.update({form:base for base,form in PAST.items()})
            variants.update({form:base for base,form in PROGRESSIVE.items()})
            expected=variants.get(match[3]);target=match.span(3)
    elif kind in ('DESTINATION_TO','SINGULAR_ARTICLE'):
        objects='campus|school' if kind=='DESTINATION_TO' else 'book|letter|story|report'
        verbs='go|goes' if kind=='DESTINATION_TO' else 'read|reads|write|writes'
        match=re.fullmatch(r'('+SUBJECT+r') ('+verbs+r') ('+objects+r')(?: (?:daily|every (?:day|morning|evening|night|week)))?[.!?]',original)
        if match and (match[2] in FORMS.values())==(match[1] in THIRD):
            expected='to ' if kind=='DESTINATION_TO' else 'a '
            target=(match.start(3),match.start(3))
    if expected is None or (start,end)!=target or replacement!=expected: reject('PRECONDITION')
    corrected=original[:start]+replacement+original[end:]
    if corrected==original or row.get('correction')!=corrected: reject('RECONSTRUCTION')
    if row.get('improved_example')!=corrected: reject('EXAMPLE')
    explanation=row.get('explanation')
    labels={'PRESENT_AGREEMENT':r'\b(?:agreement|subject)\b','AUXILIARY_BASE':r'\b(?:base|auxiliary)\b',
            'DESTINATION_TO':r'\bdestination\b','SINGULAR_ARTICLE':r'\barticle\b'}
    edited=set(re.findall(r'\w+',original[start:end]+' '+replacement))
    if not isinstance(explanation,str) or not re.search(labels[kind],explanation,re.I) or not {s.lower() for s in edited}&set(re.findall(r'\w+',explanation.lower())):
        reject('EXPLANATION')
    return corrected


def repair(error):
    """Only fixed enums leave the parser; never interpolate provider strings."""
    if not isinstance(error,InvalidOperation): return ''
    return (' WRITING_OPERATION_REPAIR: criterion='+str(error.criterion or 'UNKNOWN')+
            '; operation='+str(error.kind or 'UNKNOWN')+'; reason='+error.reason+'. '+CONTRACT)
