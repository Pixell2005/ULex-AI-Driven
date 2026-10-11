"""Bounded overlapping windows, stable for an action even if history changes."""
import hashlib
import re
import uuid
from app.core import generation_diagnostics as diagnostics

MAX_SOURCE = 12000
OVERLAP = 600


def source_windows(text: str, *, _ranges=None) -> list[str]:
    if len(text) <= MAX_SOURCE:
        if _ranges is not None:
            _ranges.append((0, len(text)))
        return [text]
    windows = []
    start = 0
    while start < len(text):
        end = min(start + MAX_SOURCE, len(text))
        if end < len(text):
            boundaries = list(re.finditer(r'\n\s*\n|(?<=[.!?])\s+', text[start + MAX_SOURCE // 2:end]))
            if boundaries:
                end = start + MAX_SOURCE // 2 + boundaries[-1].end()
        if text[start:end].strip():
            windows.append(text[start:end])
            if _ranges is not None:
                _ranges.append((start, end))
        if end == len(text):
            break
        next_start = max(start + 1, end - OVERLAP)
        boundary = re.search(r'\n\s*\n|(?<=[.!?])\s+', text[next_start:end])
        start = next_start + boundary.end() if boundary else next_start
    if not windows and _ranges is not None:
        _ranges.append((0, min(MAX_SOURCE, len(text))))
    return windows or [text[:MAX_SOURCE]]


def select_source(text: str, owner: str, material: str, skill: str, action: str) -> str:
    ranges = []
    windows = source_windows(text, _ranges=ranges)
    scope = int.from_bytes(hashlib.sha256(f'{owner}:{material}:{skill}'.encode()).digest()[:8], 'big')
    # Action is immutable. Reading mutable recent history here would break retry
    # stability. New random actions sample all regions; sequential actions rotate.
    index = (scope + uuid.UUID(action).int) % len(windows)
    start, end = ranges[index]
    diagnostics.note(window_start=start, window_end=end, window_length=len(windows[index]))
    return windows[index]
