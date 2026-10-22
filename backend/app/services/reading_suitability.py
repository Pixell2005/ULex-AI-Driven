"""Deterministic structural suitability; no provider, rewritten text or NLP."""
import re
import hashlib
from collections import Counter
from dataclasses import dataclass
from bisect import bisect_right

MAX_WINDOWS = 256
REASONS = frozenset(('TASK_SECTION', 'TASK_DIRECTIVE', 'CHECKLIST',
                     'HEADING_METADATA', 'INSUFFICIENT_CONTENT', 'LOW_SCORE',
                     'INSUFFICIENT_BLUEPRINT_CONTENT'))
REASONS=REASONS | {'SOURCE_LABEL_FRAGMENT','STANDALONE_NUMBER','DIALOGUE_BOUNDARY'}
SECTION = re.compile(r'^(?:(?:writing|speaking|listening)\s+(?:practice|task|exercise)|'
                     r'self[ -]?check|unit\s+summary|exercise\s+instructions|scoring\s+rubric)\b', re.I)
COMMAND = re.compile(r'^(?:[•\-*]|\d+[.)])?\s*(?:write|include|speak|listen|read|answer|'
                     r'complete|fill|choose|underline|circle|submit|check|use|discuss|describe|explain)\b', re.I)
TASK_OBJECT = re.compile(r'\b(?:words?|paragraph|essay|assignment|questions?|answers?|'
                         r'exercise|submission|grammar|present\s+simple|past\s+tense|'
                         r'writing|speaking|listening|activities|self[ -]?check)\b', re.I)
SPEAKER = re.compile(r'^[A-Z][\w -]{0,24}:\s+\S', re.I)
CHECK = re.compile(r'^(?:\[[ xX]?\]|[☐☑□]|did\s+I\b|have\s+I\b)', re.I)
CAUSAL = re.compile(r'\b(?:because|therefore|due\s+to|as\s+a\s+result|so\s+that|causes?|helps?|leads?\s+to)\b',re.I)


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    score: int
    prose_density: float
    instruction_density: float
    content_type: str
    blueprint_support: str


def unit_signals(text, in_task=False):
    words = re.findall(r'\b[\w’-]+\b', text)
    dialogue = bool(SPEAKER.match(text)) and bool(re.search(r'[.!?]["”\x27]?$', text))
    terminal = bool(re.search(r'[.!?]["”\x27]?$', text))
    bullet = bool(re.match(r'^(?:[•\-*]|\d+[.)])\s+', text))
    command = bool(COMMAND.match(text))
    task_object = bool(TASK_OBJECT.search(text))
    if SECTION.match(text):
        metadata=bool(re.match(r'^(?:self[ -]?check|unit\s+summary|scoring\s+rubric)',text,re.I))
        return 'TASK_SECTION', False, 'METADATA' if metadata else 'TASK'
    if CHECK.match(text): return 'CHECKLIST', False, in_task
    if in_task=='METADATA':
        if not terminal and len(words)<=8 and re.match(r'^(?:reading|story|dialogue|article|example)\b',text,re.I):
            return 'HEADING_METADATA',False,False
        if not dialogue:return 'HEADING_METADATA',False,'METADATA'
    # A command alone is not a ban; task objects/section provide context.
    if not dialogue and command and (task_object or in_task):
        return 'TASK_DIRECTIVE', False, in_task
    if in_task and not dialogue and re.search(r'\b(?:you|your)\b',text,re.I):
        return 'TASK_DIRECTIVE',False,in_task
    if in_task and bullet and (task_object or not terminal):
        return 'HEADING_METADATA', False, True
    title_ratio = sum(w[:1].isupper() for w in words) / max(1, len(words))
    if not dialogue and not terminal and (len(words) < 4 or
            len(words) <= 12 and (text.endswith(':') or title_ratio >= .7)):
        return 'HEADING_METADATA', False, in_task
    prose = len(words) >= 3 and (terminal or dialogue)
    return None, prose, in_task and not prose


def score_window(source, units, start_index, end_index, statistics=None):
    selected = units[start_index:end_index + 1]
    text = source[selected[0]['start']:selected[-1]['end']]
    def total(key):return statistics[key][end_index+1]-statistics[key][start_index]
    content = total('content') if statistics else sum(unit_signals(u['text'])[1] for u in selected)
    prose_density = content / len(selected)
    instruction_density = (total('instruction') if statistics else sum(bool(COMMAND.match(u['text'])) and bool(TASK_OBJECT.search(u['text']))
                              and not SPEAKER.match(u['text']) for u in selected)) / len(selected)
    sentence_count = total('sentence') if statistics else sum(bool(re.search(r'[.!?]["”\x27]?$', u['text'])) for u in selected)
    dialogue_count = total('dialogue') if statistics else sum(bool(SPEAKER.match(u['text'])) for u in selected)
    causal_count = total('causal') if statistics else sum(bool(CAUSAL.search(u['text'])) for u in selected)
    blueprint = 'STRONG' if content >= 5 and len(text) >= 250 and causal_count else 'LIMITED'
    score = round(40 * prose_density + 3 * min(sentence_count, 8)
                  + min(len(text), 1500) / 150 + (10 if content >= 2 else 0)
                  + (8 if blueprint == 'STRONG' else 0)
                  + (8 if dialogue_count >= 2 else 0) - 50 * instruction_density)
    kind = 'DIALOGUE' if dialogue_count >= 2 else 'PROSE'
    return Window(selected[0]['start'], selected[-1]['end'], min(100, max(0, score)),
                  prose_density, instruction_density, kind, blueprint)


def candidate_windows(source, units, maximum, *, dialogue_context=None):
    """Score exact contiguous runs separated by excluded source units."""
    excluded = Counter(); runs = []; beginning = None; in_task = False
    statistics={key:[0] for key in ('content','instruction','sentence','dialogue','causal')}
    for index, unit in enumerate(units):
        # A new paragraph with several non-task propositions is a safe
        # transition out of a metadata section even without a Reading heading.
        gap=source[units[index-1]['end']:unit['start']] if index else ''
        following=units[index:index+3]
        if in_task and '\n\n' in gap and len(following)==3 and all(
                unit_signals(u['text'])[1] and not TASK_OBJECT.search(u['text'])
                and not COMMAND.match(u['text']) for u in following):
            in_task=False
        artifact=boundary_artifact(units,index)
        if artifact:reason,prose=artifact,False
        else:reason, prose, in_task = unit_signals(unit['text'], in_task)
        values={'content':prose,'sentence':bool(re.search(r'[.!?]["”\x27]?$',unit['text'])),
                'dialogue':bool(SPEAKER.match(unit['text'])),'causal':bool(CAUSAL.search(unit['text'])),
                'instruction':bool(COMMAND.match(unit['text'])) and bool(TASK_OBJECT.search(unit['text'])) and not SPEAKER.match(unit['text'])}
        for key,value in values.items():statistics[key].append(statistics[key][-1]+int(value))
        if reason:
            excluded[reason] += 1
            if beginning is not None: runs.append((beginning, index - 1)); beginning = None
        elif beginning is None: beginning = index
    if beginning is not None: runs.append((beginning, len(units) - 1))
    starts = [(i, end) for start, end in runs for i in range(start, end + 1)]
    if len(starts) > MAX_WINDOWS:
        indices = {round(i * (len(starts) - 1) / (MAX_WINDOWS - 1)) for i in range(MAX_WINDOWS)}
        starts = [starts[i] for i in sorted(indices)]
    windows = []; rejected = Counter()
    ends=[u['end'] for u in units]
    # Treat a contiguous multi-speaker run as one context, not a collection of
    # interchangeable suffixes. Sentence units can split a single speaker turn.
    dialogue_runs = {}
    for first, last in runs:
        labelled = [i for i in range(first, last + 1) if SPEAKER.match(units[i]['text'])]
        if len({units[i]['text'].split(':', 1)[0].casefold() for i in labelled}) >= 2:
            if dialogue_context is not None:
                dialogue_context.append((units[labelled[0]]['start'], units[last]['end']))
            for i in range(first, last + 1):
                dialogue_runs[i] = (labelled[0], last)
    for start, run_end in starts:
        end=min(run_end,max(start,bisect_right(ends,units[start]['start']+maximum)-1))
        if start in dialogue_runs:
            opening, closing = dialogue_runs[start]
            first_turn = units[opening]['text'].split(':', 1)[1].strip()
            # These opening response markers require preceding context that is
            # absent from this run. Never fabricate it or salvage a later reply.
            orphan = re.match(r'^(?:yes|no|because|me too|so do I|that is why|that\x27s why)\b', first_turn, re.I)
            if start > opening or end < closing or orphan:
                rejected['DIALOGUE_BOUNDARY'] += 1
                continue
            start = opening
        # Keep a contiguous exact slice. Never fabricate a missing speaker label
        # or stitch content across an excluded metadata/number unit.
        speakers=[i for i in range(start,end+1) if SPEAKER.match(units[i]['text'])]
        # Repeated prose headings such as "Additional context:" are not proof
        # of dialogue. Require two distinct speaker labels before trimming.
        if len({units[i]['text'].split(':',1)[0] for i in speakers})>=2:
            start=speakers[0]
            while end>=start and not re.search(r'[.!?]["”\x27]?$',units[end]['text']):end-=1
            if end<start:rejected['DIALOGUE_BOUNDARY']+=1;continue
        window = score_window(source, units, start, end,statistics)
        if window.prose_density == 0: rejected['INSUFFICIENT_CONTENT'] += 1
        elif window.score < 40: rejected['LOW_SCORE'] += 1
        else: windows.append(window)
    # A few isolated factual-looking remnants cannot salvage a predominantly
    # labeled task/checklist source. A coherent substantive example can survive.
    if excluded['TASK_SECTION'] and sum(excluded.values()) > len(units) / 2:
        retained=[window for window in windows if window.blueprint_support=='STRONG']
        rejected['INSUFFICIENT_BLUEPRINT_CONTENT']+=len(windows)-len(retained)
        windows=retained
    return windows, len(starts), rejected, excluded


def boundary_artifact(units,index):
    """Whole-unit structural labels only, with adjacent dialogue/boundary context."""
    text=units[index]['text']
    previous=units[index-1]['text'] if index else None
    following=units[index+1]['text'] if index+1<len(units) else None
    next_section=bool(following and (SPEAKER.match(following) or SECTION.match(following)))
    if not SPEAKER.match(text) and next_section and re.fullmatch(
            r'(?:this\s+)?is\s+the\s+source\s+text\s+for\s+(?:listening|reading|speaking|writing)\s+practice[.!]?',text,re.I):
        return 'SOURCE_LABEL_FRAGMENT'
    if re.fullmatch(r'\d{1,4}[.)]',text) and (previous is None or re.search(r'[.!?]["”\x27]?$',previous)) and (following is None or next_section):
        return 'STANDALONE_NUMBER'
    return None


def task_question(question):
    """Intersect obligation, learner scope and educational action, not a ban list."""
    obligation = re.search(r'\b(?:should|must|need\s+to|required\s+to|supposed\s+to)\b', question, re.I)
    learner = re.search(r'\b(?:you|your|student|learner)\b', question, re.I)
    action = re.search(r'\b(?:write|include|submit|check|complete|follow|speak|listen)\b', question, re.I)
    return bool(obligation and learner and action and TASK_OBJECT.search(question))


def select_reading_source(text, owner, material, action):
    """Suitability precedes the existing action preference across PDF regions."""
    from app.services.source_windows import source_windows
    from app.services.reading_passage import _spans, MAX_PASSAGE
    from app.core import generation_diagnostics as diag
    ranges=[]; regions=source_windows(text[:50000],_ranges=ranges); scored=[]
    count=0;rejected=Counter();excluded=Counter()
    for region, bounds in zip(regions,ranges):
        windows,total,bad,omitted=candidate_windows(region,_spans(region,'S',max_units=12000),MAX_PASSAGE)
        count+=total;rejected.update(bad);excluded.update(omitted)
        if windows:scored.append((max(w.score for w in windows),region,bounds))
    if not scored:
        diag.passage_selection(candidate_window_count=count,suitable_window_count=0,
            selected_passage_suitable=False,passage_selection_reason='NO_SUITABLE_CONTENT',
            passage_rejection_reason_counts=rejected,excluded_source_unit_reason_counts=excluded)
        raise diag.invalid('Reading material unavailable','READING_PASSAGE_NOT_SUITABLE')
    best=max(s[0] for s in scored); preferred=[s for s in scored if s[0]>=best-2]
    index=int.from_bytes(hashlib.sha256(f'{owner}:{material}:reading:{action}'.encode()).digest()[:8],'big')%len(preferred)
    _,region,(start,end)=preferred[index]
    diag.note(window_start=start,window_end=end,window_length=len(region))
    return region
