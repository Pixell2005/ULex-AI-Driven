"""Bounded lexical variety after unchanged suitability; no provider or DB writes."""
from collections import OrderedDict, Counter
from dataclasses import dataclass
import hashlib
import json
import re
import threading
import uuid

from app.core import generation_diagnostics as diag
from app.services.supabase_service import supabase_select
from app.services.source_windows import source_windows
from app.services.reading_passage import ReadingPassage, _spans, MAX_PASSAGE
from app.services.reading_suitability import candidate_windows

HISTORY_LIMIT = 8
SNAPSHOT_LIMIT = 128
MAX_SOURCE = 50000
_snapshots = OrderedDict()
_lock = threading.Lock()


def load_recent_passages(owner, material):
    """Reuse one server-owned question-0 passage per completed durable session."""
    sessions = supabase_select('practice_sessions', {
        'student_id': f'eq.{owner}', 'material_id': f'eq.{material}', 'skill': 'eq.reading',
        'score': 'not.is.null', 'select': 'id,created_at',
        'order': 'created_at.desc,id.desc', 'limit': str(HISTORY_LIMIT)})
    ids = [str(uuid.UUID(row['id'])) for row in sessions[:HISTORY_LIMIT]]
    if not ids:
        return []
    rows = supabase_select('exercise_questions', {
        'session_id': 'in.(' + ','.join(ids) + ')', 'skill': 'eq.reading',
        'question_index': 'eq.0', 'reading_passage': 'not.is.null',
        'select': 'session_id,reading_passage', 'order': 'session_id.asc',
        'limit': str(HISTORY_LIMIT)})
    by_session = {row.get('session_id'): row['reading_passage'][:12000] for row in rows
                  if row.get('session_id') in ids and isinstance(row.get('reading_passage'), str)
                  and row['reading_passage'].strip()}
    return [by_session[sid] for sid in ids if sid in by_session]


def normalized(text):
    # Ignore only presentation whitespace. Keep words, punctuation and casing.
    return ' '.join(text[:12000].split())


def fingerprint(text):
    return hashlib.sha256(normalized(text).encode('utf-8')).hexdigest()


def shingles(text):
    tokens = re.findall(r'\w+', text[:12000].casefold())
    width = min(5, len(tokens))
    return frozenset(tuple(tokens[i:i + width]) for i in range(len(tokens) - width + 1)) if width else frozenset()


def overlap(left, right):
    if not left or not right:
        return 0.0
    shared = len(left & right)
    union = shared / len(left | right)
    # Direction matters: a cropped suffix contains no new content, while a
    # longer passage can add meaningful new details around an older excerpt.
    candidate_coverage = shared / len(left)
    return max(union, candidate_coverage)


@dataclass(frozen=True)
class Match:
    tier: int  # fresh, moderate, high lexical overlap, exact
    penalty: float
    bucket: str
    exact: bool


def match_history(text, history):
    value = fingerprint(text); units = shingles(text)
    tier = 0; penalty = 0.0; exact = False
    for index, old in enumerate(history[:HISTORY_LIMIT]):
        same = value == fingerprint(old)
        closeness = overlap(units, shingles(old))
        current = 3 if same else 2 if closeness >= .85 else 1 if closeness >= .35 else 0
        tier = max(tier, current); exact |= same
        penalty = max(penalty, (current + closeness) / (index + 1))
    bucket = 'HIGH_OVERLAP_REUSE' if tier >= 2 else 'MODERATE_OVERLAP' if tier else 'FRESH'
    return Match(tier, round(penalty, 6), bucket, exact)


@dataclass(frozen=True)
class Choice:
    source: str
    passage: ReadingPassage
    source_digest: str
    metadata: dict
    region_start: int
    region_end: int


def choose_passage(text, level, owner, material, action, history):
    """Quality gate → structural blueprint → lexical freshness → action tie-break."""
    ranges = []; regions = source_windows(text[:MAX_SOURCE], _ranges=ranges)
    # Region overlap must not turn the tail of a long dialogue into a new
    # apparently complete conversation. Check boundaries against the full PDF
    # text cap as well as each 12k region; never join separate excerpts.
    dialogue_context = []
    candidate_windows(text[:MAX_SOURCE], _spans(text[:MAX_SOURCE], 'S', max_units=12000),
                      MAX_PASSAGE, dialogue_context=dialogue_context)
    all_windows = []; rejected = Counter(); excluded = Counter(); count = 0
    for region_index, region in enumerate(regions):
        spans = _spans(region, 'S', max_units=12000)
        windows, total, bad, omitted = candidate_windows(region, spans, MAX_PASSAGE)
        safe = []
        for window in windows:
            start, end = ranges[region_index][0] + window.start, ranges[region_index][0] + window.end
            if any(start < right and end > left and not (start <= left and end >= right)
                   for left, right in dialogue_context):
                bad['DIALOGUE_BOUNDARY'] += 1
            else:
                safe.append(window)
        windows = safe
        count += total; rejected.update(bad); excluded.update(omitted)
        all_windows.extend((region_index, window, len(spans)) for window in windows
                           if 0 < window.end - window.start <= MAX_PASSAGE)
    if not all_windows:
        diag.passage_selection(candidate_window_count=count, suitable_window_count=0,
            selected_passage_suitable=False, passage_selection_reason='NO_SUITABLE_CONTENT',
            passage_rejection_reason_counts=rejected, excluded_source_unit_reason_counts=excluded)
        raise diag.invalid('Reading material unavailable', 'READING_PASSAGE_NOT_SUITABLE')
    best = max(window.score for _, window, _ in all_windows)
    good = [item for item in all_windows if item[1].score >= best - 2]
    strong = [item for item in good if item[1].blueprint_support == 'STRONG']
    if strong:
        good = strong
    # Deduplicate the same absolute span where the 12k PDF regions overlap.
    unique = {}
    for item in good:
        index, window, _ = item
        unique.setdefault((ranges[index][0] + window.start, ranges[index][0] + window.end), item)
    good = list(unique.values())
    history = [old[:12000] for old in history[:HISTORY_LIMIT] if isinstance(old, str) and old.strip()]
    ranked = [(item, match_history(regions[item[0]][item[1].start:item[1].end], history)) for item in good]
    best_tier = min(match.tier for _, match in ranked)
    preferred = [(item, match) for item, match in ranked if match.tier == best_tier]
    lowest_penalty = min(match.penalty for _, match in preferred)
    preferred = [(item, match) for item, match in preferred if match.penalty <= lowest_penalty + .05]
    # Favor a substantive contiguous passage within the winning novelty band;
    # never shorten to dodge a duplicate before comparing meaningful alternatives.
    longest = max(item[1].end - item[1].start for item, _ in preferred)
    preferred = [(item, match) for item, match in preferred if item[1].end - item[1].start >= longest * .95]
    scope = json.dumps([owner, material, level, action], separators=(',', ':'))
    index = int.from_bytes(hashlib.sha256(scope.encode()).digest()[:8], 'big') % len(preferred)
    (region_index, window, source_unit_count), selected_match = preferred[index]
    region = regions[region_index]; passage = region[window.start:window.end]
    reason = ('ONLY_SUITABLE_CONTENT_REUSED' if selected_match.tier >= 2
              else 'BEST_AVAILABLE_SIMILAR_CONTENT' if selected_match.tier == 1 else 'FRESH_SUITABLE_CONTENT')
    metadata = dict(candidate_window_count=count, suitable_window_count=len(all_windows),
        selected_passage_suitable=True, passage_selection_reason='SCORED_SUITABLE_CONTENT',
        selected_window_score_bucket='HIGH' if window.score >= 75 else 'MEDIUM' if window.score >= 55 else 'LOW',
        instruction_density_bucket='NONE' if window.instruction_density == 0 else 'LOW' if window.instruction_density <= .2 else 'HIGH',
        prose_density_bucket='HIGH' if window.prose_density >= .8 else 'MEDIUM' if window.prose_density >= .5 else 'LOW',
        content_type=window.content_type, blueprint_support_bucket=window.blueprint_support,
        passage_rejection_reason_counts=dict(rejected), excluded_source_unit_reason_counts=dict(excluded),
        recent_passage_count=len(history), passage_variety_checked=True,
        exact_recent_match_count=sum(match.exact for _, match in ranked),
        near_duplicate_candidate_count=sum(match.tier == 2 for _, match in ranked),
        selected_passage_reused=selected_match.tier >= 2,
        selected_passage_novelty_bucket=selected_match.bucket, selection_reason=reason)
    return Choice(region, ReadingPassage(passage, window.start, window.end,
        tuple(_spans(passage, 'R')), source_unit_count),
        hashlib.sha256(text[:MAX_SOURCE].encode()).hexdigest(), metadata, *ranges[region_index])


def select_for_action(text, level, owner, material, action, history_loader):
    """Process-local immutable choice; durable committed recovery stays in RPC 006.

    At most 128 choices, LRU eviction. Restart/other worker/eviction recomputes an
    uncommitted action, an explicitly accepted limitation (never an answer cache).
    """
    key = (str(owner), str(material), level, str(action))
    digest = hashlib.sha256(text[:MAX_SOURCE].encode()).hexdigest()
    with _lock:
        choice = _snapshots.get(key)
    if choice is None:
        # Network reads/scoring must not hold the global snapshot lock.
        diag.stage('HISTORY_LOAD')
        history = history_loader()
        diag.stage('SOURCE_WINDOW')
        proposed = choose_passage(text, level, *key[:2], key[3], history)
        with _lock:
            # Concurrent callers use the first stored choice for this action.
            choice = _snapshots.setdefault(key, proposed)
            if len(_snapshots) > SNAPSHOT_LIMIT:
                _snapshots.popitem(last=False)
    with _lock:
        if choice.source_digest != digest:
            # Source validity takes priority: don't silently rotate an old action.
            raise RuntimeError('Reading source changed. Start a new practice action.')
        if key in _snapshots:
            _snapshots.move_to_end(key)
    diag.passage_selection(**choice.metadata)
    diag.passage_variety(**choice.metadata)
    diag.note(window_start=choice.region_start, window_end=choice.region_end, window_length=len(choice.source))
    return choice
