"""
ULex Backend — Materials route.

GET /api/materials/{material_id}
  Retrieve material metadata from public.materials.

GET /api/materials/{material_id}/content
  Download the material PDF and return its extracted text.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from app.services.supabase_service import supabase_get_one
from app.services.pdf_service import download_and_extract
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import require_material_access

router = APIRouter(prefix="/api/materials", tags=["Materials"])

# Columns to fetch and return (safe subset — no internal timestamps returned)
_COLUMNS = "id,chapter_id,class_id,title,description,file_name,file_size_bytes,file_url,added_by"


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


# ── Endpoint ──────────────────────────────────────────────────────────────────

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
    # Validate UUID format before hitting the database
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
        # Missing env config
        raise HTTPException(status_code=500, detail=str(exc))
    except RuntimeError as exc:
        # Supabase REST API error
        raise HTTPException(status_code=502, detail=str(exc))

    if row is None:
        raise HTTPException(status_code=404, detail=f"Material '{material_id}' not found.")

    # Authorization: 404 fires first, then 403 — so unauthorized users don't
    # learn whether a material exists. Admins pass; teachers/students are checked.
    require_material_access(user=_user, material_row=row)

    return MaterialResponse(**row)


# ── GET /api/materials/{material_id}/content ─────────────────────────────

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
    Download the material PDF and return its extracted text.

    Error codes:
      400 — material_id is not a valid UUID
      404 — material not found in database
      422 — PDF could not be parsed by pypdf
      500 — backend configuration error
      502 — Supabase REST API error or PDF download failure

    The Supabase service-role key is never returned in any response.
    """
    # 1. Validate UUID format
    try:
        uuid.UUID(material_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="material_id must be a valid UUID.")

    # 2. Fetch material metadata from Supabase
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

    # Authorization: 404 first, then 403. PDF download only happens for authorized users.
    require_material_access(user=_user, material_row=row)

    # 3. Download and extract PDF text
    try:
        result = download_and_extract(row["file_url"])
    except ValueError as exc:
        # pypdf could not parse the file
        raise HTTPException(status_code=422, detail=f"PDF parse error: {exc}")
    except RuntimeError as exc:
        # Download failure, wrong content-type, or size exceeded
        raise HTTPException(status_code=502, detail=str(exc))

    return MaterialContentResponse(
        success=True,
        material_id=material_id,
        title=row["title"],
        file_name=row["file_name"],
        page_count=result.page_count,
        text=result.text,
    )
