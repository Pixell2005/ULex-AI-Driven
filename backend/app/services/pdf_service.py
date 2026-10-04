"""
ULex Backend — PDF extraction service.

Downloads a PDF from a public URL via httpx and extracts its text using pypdf.
The extracted text is capped at MAX_TEXT_CHARS to prevent massive responses.
"""

import io

import httpx
from pypdf import PdfReader

# ── Constants ─────────────────────────────────────────────────────────────────

# Maximum characters returned in a single response.
# A typical English A-level academic page ≈ 2 500–3 000 chars.
# 50 000 chars ≈ 15–20 dense pages — plenty for exercise generation.
MAX_TEXT_CHARS = 50_000

# Timeout for downloading the PDF (seconds).
_DOWNLOAD_TIMEOUT = httpx.Timeout(30.0)

# Maximum PDF file size accepted (20 MB — matches the existing upload limit).
MAX_PDF_BYTES = 20 * 1024 * 1024


# ── Public API ────────────────────────────────────────────────────────────────

class PDFExtractionResult:
    """Holds the result of a successful PDF text extraction."""
    __slots__ = ("page_count", "text")

    def __init__(self, page_count: int, text: str) -> None:
        self.page_count = page_count
        self.text = text


def download_and_extract(file_url: str) -> PDFExtractionResult:
    """
    Download a PDF from *file_url* and return its extracted text.

    Raises:
        RuntimeError  – download failure, non-PDF content, or size exceeded.
        ValueError    – pypdf cannot parse the PDF bytes.
    """
    # ── Step 1: Download ──────────────────────────────────────────────────────
    try:
        response = httpx.get(file_url, timeout=_DOWNLOAD_TIMEOUT, follow_redirects=True)
    except httpx.RequestError as exc:
        raise RuntimeError(f"Could not download PDF: {exc}") from exc

    if response.status_code != 200:
        raise RuntimeError(
            f"PDF download returned HTTP {response.status_code} for URL: {file_url}"
        )

    # ── Step 2: Size guard ────────────────────────────────────────────────────
    content = response.content
    if len(content) > MAX_PDF_BYTES:
        raise RuntimeError(
            f"PDF is {len(content):,} bytes, which exceeds the {MAX_PDF_BYTES // (1024*1024)} MB limit."
        )

    # ── Step 3: Content-type check (soft — Storage may not set it reliably) ───
    content_type = response.headers.get("content-type", "")
    if content_type and "pdf" not in content_type and not content.startswith(b"%PDF"):
        raise RuntimeError(
            f"Downloaded file does not appear to be a PDF "
            f"(content-type: {content_type!r})."
        )

    # ── Step 4: Extract text with pypdf ──────────────────────────────────────
    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise ValueError(f"pypdf could not parse the PDF: {exc}") from exc

    page_count = len(reader.pages)
    parts: list[str] = []

    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            # Skip unreadable pages rather than failing entirely
            parts.append("")

    full_text = "\n\n".join(parts).strip()

    # ── Step 5: Cap text size ─────────────────────────────────────────────────
    if len(full_text) > MAX_TEXT_CHARS:
        full_text = full_text[:MAX_TEXT_CHARS] + "\n\n[... text truncated ...]"

    return PDFExtractionResult(page_count=page_count, text=full_text)
