"""One-time legacy retirement. Default is read-only dry-run.

Run from backend: .venv/Scripts/python.exe scripts/rotate_legacy_materials.py
After migration 004 and explicit operator approval, add --apply.
Keep the journal until all old objects are retired; reruns resume it safely.
Credentials are loaded server-side and never printed. No paid AI calls.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from uuid import UUID, uuid4
from urllib.parse import quote

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.services.supabase_service import (
    _headers, _validate_config, extract_storage_path, supabase_download_object,
    supabase_upload_object, supabase_delete_object, supabase_update_one,
)


def material_rows():
    # Explicit pagination prevents retiring an object whose reference was omitted.
    rows = []
    with httpx.Client(timeout=30) as client:
        for offset in range(0, 1_000_000, 100):
            response = client.get(f"{settings.SUPABASE_URL}/rest/v1/materials", headers=_headers(),
                                  params={"select": "id,class_id,added_by,file_url", "order": "id", "limit": 100, "offset": offset})
            if response.status_code != 200:
                raise RuntimeError("Material inventory failed.")
            batch = response.json()
            rows.extend(batch)
            if not batch:
                return rows
    raise RuntimeError("Material inventory exceeded safety limit.")


def anonymous_get(path):
    # Actual GET, no Authorization, no anon API key, no credential output.
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        response = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/public/materials/{quote(path, safe='/')}")
    return response.status_code


def require_private_bucket():
    with httpx.Client(timeout=30) as client:
        response = client.get(f"{settings.SUPABASE_URL}/storage/v1/bucket/materials", headers=_headers())
    if response.status_code != 200 or response.json().get("public") is not False:
        raise RuntimeError("Materials bucket privacy not confirmed; no mutation allowed.")


def save_journal(path, entries):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    temporary.replace(path)


def make_plan(rows):
    plan = []
    for row in rows:
        old = extract_storage_path(row["file_url"], "materials")
        cls, owner = str(UUID(row["class_id"])), str(UUID(row["added_by"]))
        parts = old.split("/")
        if len(parts) == 3 and parts[:2] == [cls, owner] and not row["file_url"].startswith("http"):
            continue
        plan.append({**row, "old_path": old, "new_path": f"{cls}/{owner}/{uuid4()}.pdf", "retired": False})
    return plan


def rotate(entry, rows, persist):
    # Validate journal identity and paths before any mutation; no arbitrary bucket.
    cls, owner = str(UUID(entry["class_id"])), str(UUID(entry["added_by"]))
    new = extract_storage_path(entry["new_path"], "materials")
    parts = new.split("/")
    if len(parts) != 3 or parts[:2] != [cls, owner] or not parts[2].endswith(".pdf"):
        raise RuntimeError("Invalid rotation journal destination.")
    UUID(parts[2][:-4])
    old = extract_storage_path(entry["file_url"], "materials")
    if old != entry["old_path"] or old == new:
        raise RuntimeError("Invalid rotation journal source.")
    row = next((r for r in rows if r["id"] == entry["id"]), None)
    if not row or row["class_id"] != cls or row["added_by"] != owner or row["file_url"] not in (entry["file_url"], new):
        raise RuntimeError("Material changed; manual reconciliation required.")
    if not entry.get("sha256"):
        source = supabase_download_object("materials", old)
        if not source.startswith(b"%PDF"):
            raise RuntimeError("Source is not a PDF; left untouched.")
        entry["sha256"] = hashlib.sha256(source).hexdigest()
        persist()
    else:
        source = None
    if not entry.get("uploaded"):
        if source is None:
            source = supabase_download_object("materials", old)
        if hashlib.sha256(source).hexdigest() != entry["sha256"]:
            raise RuntimeError("Source changed; left untouched.")
        # If interrupted after upload but before journaling, do not overwrite.
        try:
            supabase_upload_object("materials", new, source)
        except RuntimeError:
            if hashlib.sha256(supabase_download_object("materials", new)).hexdigest() != entry["sha256"]:
                raise RuntimeError("Destination could not be verified.")
        entry["uploaded"] = True
        persist()
    if hashlib.sha256(supabase_download_object("materials", new)).hexdigest() != entry["sha256"]:
        raise RuntimeError("Private copy verification failed; source retained.")
    if anonymous_get(new) not in (400, 401, 403, 404):
        raise RuntimeError("New object is anonymously accessible or inconclusive; source retained.")
    if row["file_url"] != new:
        updated = supabase_update_one("materials", {"id": entry["id"], "file_url": entry["file_url"],
                                                    "class_id": cls, "added_by": owner}, {"file_url": new})
        if not updated or updated.get("file_url") != new:
            raise RuntimeError("Conditional locator update not confirmed; source retained.")
    current = material_rows()
    confirmed = next((r for r in current if r["id"] == entry["id"]), None)
    if not confirmed or confirmed["file_url"] != new:
        raise RuntimeError("Locator readback failed; source retained.")
    entry["updated"] = True
    persist()
    # Shared sources retire only after ALL database references have moved.
    if any(extract_storage_path(r["file_url"], "materials") == old for r in current):
        return "deferred: source still referenced"
    supabase_delete_object("materials", old)
    entry["retired"] = True
    entry["old_anonymous_get_status"] = anonymous_get(old)
    persist()
    return "retired; old anonymous GET=" + str(entry["old_anonymous_get_status"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="LIVE MUTATION: run only after explicit approval and migration 004")
    parser.add_argument("--journal", type=Path, default=Path(".phase16e2a-rotation.json"))
    args = parser.parse_args()
    _validate_config()
    if args.apply:
        require_private_bucket()
    rows = material_rows()
    entries = json.loads(args.journal.read_text(encoding="utf-8")) if args.journal.exists() else make_plan(rows)
    print(json.dumps({"mode": "apply" if args.apply else "dry-run", "inventory": len(rows),
                      "planned": len(entries), "alreadyRetired": sum(bool(e.get("retired")) for e in entries)}))
    if not args.apply:
        for entry in entries:
            # Validate private source readability without exposing locators or bytes.
            content = supabase_download_object("materials", entry["new_path"] if entry.get("updated") else entry["old_path"])
            print(json.dumps({"materialId": entry["id"], "privateSourceReadable": content.startswith(b"%PDF"),
                              "bytes": len(content), "oldAnonymousGET": anonymous_get(entry["old_path"])}))
        return
    save_journal(args.journal, entries)  # Durable plan BEFORE first live write.
    persist = lambda: save_journal(args.journal, entries)
    for entry in entries:
        if not entry.get("retired"):
            result = rotate(entry, material_rows(), persist)
            print(json.dumps({"materialId": entry["id"], "result": result}))
    # Revisit shared sources deferred earlier in this run.
    for entry in entries:
        if not entry.get("retired"):
            result = rotate(entry, material_rows(), persist)
            print(json.dumps({"materialId": entry["id"], "result": result}))
    print("Old GET 200 after retirement indicates CDN retention. Recheck actual GET after cache TTL; deletion is not immediate CDN revocation.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Do not print provider exceptions, request URLs, headers or credentials.
        print(f"Stopped safely ({type(exc).__name__}); retain journal and inspect the failed stage.", file=sys.stderr)
        sys.exit(1)
