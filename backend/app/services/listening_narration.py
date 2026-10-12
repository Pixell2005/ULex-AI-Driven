"""Trusted source-boundary narration chunks. No line-based pauses or rewrite."""
from dataclasses import dataclass
import math
import re

MAX_CHUNKS=6
SENTENCE_PAUSE_MS=250
PARAGRAPH_PAUSE_MS=550


@dataclass(frozen=True)
class Chunk:
    text: str
    start: int
    end: int
    pause_ms: int


def narration_chunks(script):
    from app.services.listening_source import _complete_runs, validate_script
    validate_script(script)
    runs=_complete_runs(script)
    if any(dialogue for _,dialogue in runs): raise ValueError('Narration requires prose.')
    units=runs[0][0]
    paragraphs=[]; paragraph=[]
    for start,end in units:
        if paragraph and re.search(r'\n\s*\n',script[paragraph[-1][1]:start]):
            paragraphs.append(paragraph); paragraph=[]
        paragraph.append((start,end))
    if paragraph: paragraphs.append(paragraph)
    if len(paragraphs)>MAX_CHUNKS: raise ValueError('Narration has excessive paragraph fragmentation.')
    # Reserve one chunk per paragraph; use the remaining budget for adjacent
    # complete sentence groups, never one request per tiny PDF line.
    chunks=[]; remaining=MAX_CHUNKS
    for pi,paragraph in enumerate(paragraphs):
        budget=remaining-(len(paragraphs)-pi-1)
        target=max(2,math.ceil(len(paragraph)/budget))
        grouped=[]; pending=[]
        for unit in paragraph:
            pending.append(unit)
            words=len(script[pending[0][0]:pending[-1][1]].split())
            if len(pending)>=target and words>=8:
                grouped.append(pending); pending=[]
        if pending:
            if grouped: grouped[-1]+=pending
            else: grouped=[pending]
        for gi,group in enumerate(grouped):
            start,end=group[0][0],group[-1][1]
            pause=0 if not chunks else PARAGRAPH_PAUSE_MS if gi==0 else SENTENCE_PAUSE_MS
            chunks.append(Chunk(script[start:end],start,end,pause))
        remaining-=len(grouped)
    if not chunks or len(chunks)>MAX_CHUNKS: raise ValueError('Narration chunk limit exceeded.')
    # All gaps are source whitespace: no word can disappear between chunks.
    cursor=0
    for chunk in chunks:
        if script[cursor:chunk.start].strip(): raise ValueError('Narration source discontinuity.')
        cursor=chunk.end
    if script[cursor:].strip(): raise ValueError('Narration source incomplete.')
    return tuple(chunks)
