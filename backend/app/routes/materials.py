"""
ULex Backend — Materials route.

GET /api/materials/{material_id}
  Retrieve material metadata from public.materials.

GET /api/materials/{material_id}/content
  Download the material PDF and return its extracted text.

GET /api/materials/{material_id}/download-url
  Generate a short-lived signed URL for the private material PDF.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from app.services.supabase_service import (
    supabase_get_one,
    extract_storage_path,
    supabase_create_signed_url,
)
from app.services.pdf_service import extract_from_private_storage
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import require_material_access

router = APIRouter(prefix="/api/materials", tags=["Materials"])

# Columns to fetch and return (safe subset — no internal timestamps returned)
_COLUMNS = "id,chapter_id,class_id,title,description,file_name,file_size_bytes,file_url,added_by"

# Storage bucket name for materials
_MATERIALS_BUCKET = "materials"


# ── Response schema ───────────────────────────────────────────────────────────

class MaterialResponse(BaseModel):
    id: str
    chapter_id: str
    class_id: str
    title: str
    description: str | None
    file_name: str
    file_size_bytes: int | None
    file_url: str
    added_by: str


# ── Helper ────────────────────────────────────────────────────────────────────

def _fetch_and_authorize(material_id: str, user: AuthenticatedUser) -> dict:
    """Validate UUID, fetch material row, run authorization. Returns the row."""
    try:
        uuid.UUID(material_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="material_id must be a valid UUID.")

    try:
        row = supabase_get_one(
            table="materials",
            filters={"id": material_id},
            columns=_COLUMNS,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if row is None:
        raise HTTPException(status_code=404, detail=f"Material '{material_id}' not found.")

    # Authorization: 404 fires first, then 403
    require_material_access(user=user, material_row=row)
    return row


# ── GET /api/materials/{material_id} ─────────────────────────────────────────

@router.get("/{material_id}", response_model=MaterialResponse)
def get_material(
    material_id: str = Path(..., description="UUID of the material to retrieve"),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> MaterialResponse:
    """
    Retrieve a single material record from public.materials.
    Returns 404 if not found, 400 if the ID is not a valid UUID.
    The Supabase service-role key is never exposed in any response.
    """
    row = _fetch_and_authorize(material_id, _user)
    return MaterialResponse(**row)


# ── GET /api/materials/{material_id}/content ─────────────────────────────────

class MaterialContentResponse(BaseModel):
    success: bool
    material_id: str
    title: str
    file_name: str
    page_count: int
    text: str


@router.get("/{material_id}/content", response_model=MaterialContentResponse)
def get_material_content(
    material_id: str = Path(..., description="UUID of the material whose PDF to extract"),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> MaterialContentResponse:
    """
    Download the material PDF from private Storage and return its extracted text.

    Error codes:
      400 — material_id is not a valid UUID
      404 — material not found in database
      422 — PDF could not be parsed by pypdf
      500 — backend configuration error
      502 — Supabase REST API error or PDF download failure
    """
    row = _fetch_and_authorize(material_id, _user)

    # Extract the object path from the stored URL (handles both old public URLs
    # and new plain paths)
    object_path = extract_storage_path(row["file_url"], _MATERIALS_BUCKET)

    # Download from private bucket using service-role
    try:
        result = extract_from_private_storage(_MATERIALS_BUCKET, object_path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"PDF parse error: {exc}")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return MaterialContentResponse(
        success=True,
        material_id=material_id,
        title=row["title"],
        file_name=row["file_name"],
        page_count=result.page_count,
        text=result.text,
    )


# ── GET /api/materials/{material_id}/download-url ────────────────────────────

class DownloadUrlResponse(BaseModel):
    url: str
    expires_in: int


@router.get("/{material_id}/download-url", response_model=DownloadUrlResponse)
def get_material_download_url(
    material_id: str = Path(..., description="UUID of the material to download"),
    _user: AuthenticatedUser = Depends(get_current_user),
) -> DownloadUrlResponse:
    """
    Generate a short-lived signed URL for the material PDF.

    The frontend uses this to open/display the PDF without exposing
    the service-role key or maintaining permanent public access.

    The signed URL expires after 5 minutes.
    """
    row = _fetch_and_authorize(material_id, _user)

    object_path = extract_storage_path(row["file_url"], _MATERIALS_BUCKET)
    expires_in = 300  # 5 minutes

    try:
        signed_url = supabase_create_signed_url(
            _MATERIALS_BUCKET, object_path, expires_in,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return DownloadUrlResponse(url=signed_url, expires_in=expires_in)
