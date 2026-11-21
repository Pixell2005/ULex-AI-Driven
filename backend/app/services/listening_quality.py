"""Bounded structural reference detection and local connected-discourse ranking."""
from dataclasses import dataclass
import re

POS = re.compile(r'^(?:noun|verb|adjective|adverb|preposition|pronoun|conjunction|interjection|n\.|v\.|adj\.|adv\.)(?:\s*\([^)]{1,20}\))?$', re.I)
ENTRY = re.compile(r'^[A-Za-z][A-Za-z\'-]*(?:\s+[A-Za-z][A-Za-z\'-]*){0,2}$')
DEFINITION = re.compile(r'^(?:to\s+\w+|an?\s+\w+|means?\b|refers?\s+to|used\s+to)\b', re.I)
LIST = re.compile(r'^\s*(?:[-*\u2022]\s+|\d+[.)]\s+|[A-Da-d][.)]\s+)')
FIELD = re.compile(r'^(?:word|term|meaning|definition|example|part of speech)\s*:', re.I)
REASONS = frozenset('GLOSSARY_PATTERN REFERENCE_LIST FRAGMENT_DENSITY LIST_DENSITY INSUFFICIENT_CONNECTED_PROSE'.split())


def reference_ranges(source):
    """Intervals, not cleaned text. No vocabulary/headword dictionary."""
    lines=[]
    for match in re.finditer(r'[^\r\n]+', source[:50000]):
        text=match.group().strip()
        if text: lines.append((match.start(),match.end(),text))
        if len(lines)>=600: break
    regions=[]; entries=[]
    for i in range(1,len(lines)-1):
        if POS.fullmatch(lines[i][2]) and ENTRY.fullmatch(lines[i-1][2]) and len(lines[i+1][2].split())>=3:
            entries.append(i)
    # A POS label alone is never a rejection. At least two neighboring
    # headword/POS/definition structures establish a reference section.
    grouped=[]
    for i in entries:
        if grouped and i-grouped[-1][-1]<=12: grouped[-1].append(i)
        else: grouped.append([i])
    for group in grouped:
        if len(group)>=2:
            for i in group: regions.append((lines[i-1][0],lines[i+1][1],'GLOSSARY_PATTERN'))
    compact=[]; fields=[]; bullets=[]; tables=[]; vertical=[]
    for i, (a,b,text) in enumerate(lines):
        match=re.match(r'^([A-Za-z][A-Za-z\'-]*(?:\s+[A-Za-z][A-Za-z\'-]*){0,2})\s*(?::|[\u2013\u2014])\s+(.+)$',text)
        if match and DEFINITION.match(match[2]) and len(match[2].split())>=3: compact.append(i)
        if FIELD.match(text): fields.append(i)
        if LIST.match(text): bullets.append(i)
        if text.count('|')>=2 or text.count('\t')>=2: tables.append(i)
        if ENTRY.fullmatch(text) and i+1<len(lines) and DEFINITION.match(lines[i+1][2]) and len(lines[i+1][2].split())>=3:
            vertical.append(i)
    for indexes, reason, minimum in [(compact,'REFERENCE_LIST',3),(vertical,'REFERENCE_LIST',3),(fields,'REFERENCE_LIST',3),(bullets,'LIST_DENSITY',2),(tables,'REFERENCE_LIST',3)]:
        groups=[]
        for i in indexes:
            if groups and i-groups[-1][-1]<=3: groups[-1].append(i)
            else: groups.append([i])
        for group in groups:
            if len(group)>=minimum:
                # Returned explicit speaker names are discourse turns, not
                # distinct dictionary headwords (e.g. Sarah / Kevin / Sarah).
                if indexes is compact:
                    headings={re.split(r'\s*(?::|[\u2013\u2014])\s*',lines[i][2],maxsplit=1)[0].casefold() for i in group}
                    if len(headings)<minimum: continue
                last=group[-1]+1 if indexes is vertical else group[-1]
                regions.append((lines[group[0]][0],lines[last][1],reason))
    # Consecutive bare terms are a list, unlike single short PDF wraps.
    from app.services.listening_source import ENGLISH
    short=[]
    for i,(_,_,text) in enumerate(lines):
        tokens=re.findall(r'[A-Za-z]+',text.lower())
        if ENTRY.fullmatch(text) and len(tokens)<=2 and not set(tokens)&ENGLISH: short.append(i)
    group=[]
    for i in short+[len(lines)+1]:
        if group and i!=group[-1]+1:
            if len(group)>=4: regions.append((lines[group[0]][0],lines[group[-1]][1],'FRAGMENT_DENSITY'))
            group=[]
        group.append(i)
    return sorted(set(regions))


def terms(text):
    from app.services.listening_source import _words, ENGLISH
    return {w[:-1] if w.endswith('s') and len(w)>4 else w for w in _words(text) if w not in ENGLISH}


def linked_paragraph(previous, following):
    from app.services.listening_source import REFERENTIAL
    words=re.findall(r'[A-Za-z]+',following)
    if not words: return False
    if words[0].lower() in REFERENTIAL: return True
    # Require continuity at the next paragraph's subject/topic opening,
    # rather than a shared incidental adjective anywhere in the paragraph.
    opening=' '.join(words[:4])
    return bool(terms(previous)&terms(opening))


@dataclass(frozen=True)
class Quality:
    kind: str
    priority: int
    score: int


def assess(text, dialogue):
    from app.services.listening_source import _words, REFERENTIAL
    if reference_ranges(text): return None
    if dialogue:
        from app.services.listening_audio import parse_turns
        turns=parse_turns(text)
        if len(turns)>=2 and len({t.speaker for t in turns})>=2:
            return Quality('NATURAL_DIALOGUE',3,min(100,50+len(turns)*2))
        return Quality('EXPLANATORY_PROSE',1,40)
    sentences=[m.group().strip() for m in re.finditer(r'.+?[.!?][\"\u201d\u2019\']?(?=\s|$)',text,re.S)]
    if not sentences: return None
    reasonable=sum(4<=len(_words(s))<=60 for s in sentences)
    if reasonable/len(sentences)<.65: return None
    seen=terms(sentences[0]); links=0
    for sentence in sentences[1:]:
        words=_words(sentence)
        if words and (words[0] in REFERENTIAL or terms(sentence)&seen): links+=1
        seen |= terms(sentence)
    continuity=links/max(1,len(sentences)-1)
    if len(sentences)>=4 and continuity<.25: return None
    explanatory=sum(bool(re.search(r'\b(?:is|are|means|refers|occurs|therefore)\b',s,re.I)) for s in sentences)>=len(sentences)/2
    unique=len({tuple(_words(s)) for s in sentences})/len(sentences)
    score=round(40+30*continuity+20*unique+10*reasonable/len(sentences))
    return Quality('EXPLANATORY_PROSE' if explanatory else 'NATURAL_PROSE',1 if explanatory else 2,score)


def observe(quality=None, *, rejections=None):
    from app.core.generation_diagnostics import _current
    trace=_current.get()
    if trace is None: return
    record={}
    if isinstance(quality,Quality):
        record={'source_kind':'DIALOGUE' if quality.kind=='NATURAL_DIALOGUE' else 'PROSE',
                'source_quality':quality.kind,'quality_score':max(0,min(100,quality.score))}
    if isinstance(rejections,dict):
        record['rejections']={k:max(0,min(600,v)) for k,v in rejections.items() if k in REASONS and type(v) is int}
    trace.data['listening_source_quality']=record
