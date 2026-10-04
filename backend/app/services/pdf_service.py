"""
ULex Backend — PDF extraction service.

Downloads a PDF and extracts its text using pypdf.
Supports both public URLs and private Supabase Storage objects.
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


def _extract_text_from_bytes(content: bytes) -> PDFExtractionResult:
    """
    Extract text from raw PDF bytes.

    Raises:
        RuntimeError  – size exceeded.
        ValueError    – pypdf cannot parse the PDF bytes.
    """
    if len(content) > MAX_PDF_BYTES:
        raise RuntimeError(
            f"PDF is {len(content):,} bytes, which exceeds the "
            f"{MAX_PDF_BYTES // (1024*1024)} MB limit."
        )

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

    if len(full_text) > MAX_TEXT_CHARS:
        full_text = full_text[:MAX_TEXT_CHARS] + "\n\n[... text truncated ...]"

    return PDFExtractionResult(page_count=page_count, text=full_text)


def download_and_extract(file_url: str) -> PDFExtractionResult:
    """
    Download a PDF from *file_url* (public URL) and return its extracted text.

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

    content = response.content

    # ── Step 2: Content-type check (soft — Storage may not set it reliably) ───
    content_type = response.headers.get("content-type", "")
    if content_type and "pdf" not in content_type and not content.startswith(b"%PDF"):
        raise RuntimeError(
            f"Downloaded file does not appear to be a PDF "
            f"(content-type: {content_type!r})."
        )

    return _extract_text_from_bytes(content)


def extract_from_private_storage(bucket: str, object_path: str) -> PDFExtractionResult:
    """
    Download a PDF from a PRIVATE Supabase Storage bucket (using service-role)
    and return its extracted text.

    This is used after buckets are made private in Phase 16A.2.

    Raises:
        RuntimeError  – download failure or size exceeded.
        ValueError    – pypdf cannot parse the PDF bytes.
    """
    from app.services.supabase_service import supabase_download_object

    try:
        content = supabase_download_object(bucket, object_path)
    except RuntimeError as exc:
        raise RuntimeError(f"Could not download private PDF: {exc}") from exc

    if not content.startswith(b"%PDF"):
        raise RuntimeError("Downloaded object does not appear to be a PDF.")

    return _extract_text_from_bytes(content)
