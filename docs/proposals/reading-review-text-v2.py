"""Offline proposal facade; paired SQL is NOT deployed by this import.

The shared Reading policy lives in semantic_review_contract for every reader and
writer. Historical whitespace, ID boundaries and numeric types are unchanged.
"""
from app.services.semantic_review_contract import (
    explanation, _REVIEW_RETAINED_PATTERN, _REVIEW_DISCLOSURE_PATTERNS,
    _REVIEW_DISCLOSURE_CASE_MAP,
)

PROHIBITED_PATTERNS = (_REVIEW_RETAINED_PATTERN, *_REVIEW_DISCLOSURE_PATTERNS)
SECURITY_CASE_MAP = _REVIEW_DISCLOSURE_CASE_MAP

def security_text(value):
    return value.translate(SECURITY_CASE_MAP)
