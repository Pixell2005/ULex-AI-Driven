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

from fastapi import APIRouter, Depends, HTTPException, Path, File, Form, UploadFile
from pydantic import BaseModel

from app.services.supabase_service import (
    supabase_get_one,
    extract_storage_path,
    supabase_create_signed_url,
    supabase_insert, supabase_delete, supabase_update_one, supabase_upload_object, supabase_delete_object,
)
from app.services.pdf_service import extract_from_private_storage
from app.core.auth import get_current_user, AuthenticatedUser
from app.core.authorization import MATERIAL_ACCESS_COLUMNS, require_material_access, require_open_material, _get_profile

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

def _fetch_and_authorize(material_id: str, user: AuthenticatedUser, allow_pending: bool = False) -> dict:
    """Validate UUID, fetch material row, run authorization. Returns the row."""
    try:
        uuid.UUID(material_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="material_id must be a valid UUID.")

    try:
        row = supabase_get_one(
            table="materials",
            filters={"id": material_id},
            columns=MATERIAL_ACCESS_COLUMNS,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if row is None:
        raise HTTPException(status_code=404, detail=f"Material '{material_id}' not found.")

    # Authorization: 404 fires first, then 403
    role = require_material_access(user=user, material_row=row, allow_pending=allow_pending)
    if role == "student":
        require_open_material(row)
    return row


def _require_teacher_class(user: AuthenticatedUser, class_id: str, *, for_upload: bool = False) -> None:
    if _get_profile(user.user_id).get("role") != "teacher":
        raise HTTPException(403, "Active Teacher role required.")
    cls = supabase_get_one("classes", {"id": class_id}, "teacher_id,status")
    if not cls or str(cls.get("teacher_id")) != user.user_id:
        raise HTTPException(403, "You do not teach this class.")
    if for_upload and cls.get("status") == "Archived":
        raise HTTPException(409, "Restore the class before uploading materials.")


@router.post("", response_model=MaterialResponse)
async def upload_material(
    class_id: uuid.UUID = Form(...), chapter_id: uuid.UUID = Form(...),
    title: str = Form(..., min_length=1, max_length=200), description: str = Form("", max_length=5000),
    file: UploadFile = File(...), user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        _require_teacher_class(user, str(class_id), for_upload=True)
        chapter = supabase_get_one("class_chapters", {"class_id": str(class_id), "chapter_id": str(chapter_id)},
                                   "chapter_id,archived_at")
        if not chapter:
            raise HTTPException(422, "Chapter does not belong to this class.")
        if chapter.get("archived_at") is not None:
            raise HTTPException(409, "Restore the chapter before uploading materials.")
        if not title.strip():
            raise HTTPException(422, "Title is required.")
        content = await file.read(20 * 1024 * 1024 + 1)
        if len(content) > 20 * 1024 * 1024:
            raise HTTPException(413, "Maximum PDF size is 20 MB.")
        if file.content_type != "application/pdf" or not content.startswith(b"%PDF"):
            raise HTTPException(422, "Please upload a PDF file.")
        path = f"{class_id}/{user.user_id}/{uuid.uuid4()}.pdf"
        supabase_upload_object(_MATERIALS_BUCKET, path, content)
        try:
            row = supabase_insert("materials", {
                "class_id": str(class_id), "chapter_id": str(chapter_id), "title": title.strip(),
                "description": description.strip() or None, "file_name": file.filename or "material.pdf",
                "file_size_bytes": len(content), "file_url": path, "added_by": user.user_id,
            })
        except (ValueError, RuntimeError):
            supabase_delete_object(_MATERIALS_BUCKET, path)
            raise
        return MaterialResponse(**row)
    except (ValueError, RuntimeError):
        raise HTTPException(502, "Material upload could not be completed.")
    finally:
        await file.close()


@router.delete("/{material_id}")
def delete_material(material_id: uuid.UUID, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        row = _fetch_and_authorize(str(material_id), user, allow_pending=True)
        _require_teacher_class(user, str(row["class_id"]))
        if str(row["added_by"]) != user.user_id:
            raise HTTPException(403, "Only the uploading Teacher may delete this material.")
        if row.get("archived_at") is not None:
            raise HTTPException(409, "Restore this material before deleting it.")
        if row.get("deletion_state") != "pending_delete":
            if supabase_get_one("practice_sessions", {"material_id": str(material_id)}, "id"):
                raise HTTPException(409, "This material is used in practice history. Archive it instead.")
        path = extract_storage_path(row["file_url"], _MATERIALS_BUCKET)
        parts = path.split("/")
        if len(parts) != 3:
            raise HTTPException(409, "Rotate this legacy material before deletion.")
        if parts[:2] != [str(row["class_id"]), user.user_id]:
            raise HTTPException(403, "Material object ownership does not match.")
        uuid.UUID(parts[2].removesuffix(".pdf"))
        if not parts[2].endswith(".pdf"):
            raise ValueError("Invalid object name")
        # Durably retire before touching Storage; missing 007 fails closed here.
        if row.get('deletion_state') != 'pending_delete':
            marked = supabase_update_one('materials',
                {'id': str(material_id), 'file_url': row['file_url'], 'added_by': user.user_id,
                 'deletion_state': 'active', 'archived_at': None},
                {'deletion_state': 'pending_delete'})
            if not marked or marked.get('deletion_state') != 'pending_delete':
                raise HTTPException(409, 'Material cleanup could not be confirmed. Reload before retrying.')
        # Storage batch delete is idempotent: absent objects return an empty list.
        # A Storage/network failure leaves the durable pending row for retry.
        supabase_delete_object(_MATERIALS_BUCKET, path)
        deleted = supabase_delete("materials", {"id": str(material_id), "file_url": row["file_url"], "added_by": user.user_id, "deletion_state": "pending_delete"})
        if not deleted or str(deleted.get("id")) != str(material_id):
            raise HTTPException(409, "Storage cleanup completed, but metadata deletion was not confirmed. Reload and retry if the material remains.")
        return {"success": True, "id": str(material_id)}
    except (ValueError, RuntimeError):
        raise HTTPException(502, "Material cleanup is pending. Reload and retry cleanup; this material is unavailable for practice.")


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
    # Download from private bucket using service-role
    try:
        object_path = extract_storage_path(row["file_url"], _MATERIALS_BUCKET)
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

    expires_in = 300  # 5 minutes

    try:
        object_path = extract_storage_path(row["file_url"], _MATERIALS_BUCKET)
        signed_url = supabase_create_signed_url(
            _MATERIALS_BUCKET, object_path, expires_in,
        )
    except ValueError:
        raise HTTPException(422, "Invalid Storage locator.")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return DownloadUrlResponse(url=signed_url, expires_in=expires_in)
