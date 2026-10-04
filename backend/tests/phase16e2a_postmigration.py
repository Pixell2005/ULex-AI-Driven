"""Read-only post-migration probes with live Supabase and local mocked AI/writes.

Run from backend: .venv/Scripts/python.exe tests/phase16e2a_postmigration.py
No SQL, uploads, deletes, rotations, paid AI or persisted practice sessions.
Generation uses a catalog-derived Student identity, NOT an exported browser JWT.
Browser JWT authorization is verified separately by phase16e2a-live.html.
"""
import asyncio
import argparse
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import quote
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.core.auth import AuthenticatedUser
from app.routes.ai import ExerciseRequest, generate_exercise_endpoint
from app.services.openai_service import ExerciseData
from app.services.supabase_service import _headers, extract_storage_path, supabase_get_one
from app.services.pdf_service import _extract_text_from_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true", help="Read-only post-rotation checks; never invokes rotation")
    args = parser.parse_args()
    journal = json.loads(Path(".phase16e2a-rotation.json").read_text(encoding="utf-8")) if args.final else []
    output = {"mode": "live read-only Supabase; local route invocation with catalog-derived identity; AI/persistence mocked",
              "sqlExecuted": False, "storageMutations": False, "databaseMutations": False,
              "anonymousTables": {}, "materials": [], "proofs": [], "generation": []}
    anon_key = dotenv_values("../frontend/.env").get("VITE_SUPABASE_PUBLISHABLE_KEY")
    if not anon_key:
        raise RuntimeError("Anonymous configuration missing")
    with httpx.Client(timeout=30) as client:
        def rows(table, select, headers=None):
            response = client.get(f"{settings.SUPABASE_URL}/rest/v1/{table}", headers=headers or _headers(),
                                  params={"select": select, "limit": 1000})
            if response.status_code != 200:
                raise RuntimeError("Catalog read failed")
            return response.json()
        materials = rows("materials", "id,class_id,added_by,file_url")
        enrollments = rows("class_students", "class_id,student_id")
        registrations = rows("registrations", "id,payment_proof_url")
        if args.final:
            # Refresh the ignored browser catalog with current scoped paths.
            # It contains only target identifiers/paths, never credentials.
            proof_targets = []
            for row in registrations:
                if not row.get("payment_proof_url"):
                    continue
                try:
                    proof_targets.append({"id": row["id"], "path": extract_storage_path(row["payment_proof_url"], "payment-proofs")})
                except ValueError:
                    continue
            browser_targets = {"materials": [{"id": row["id"], "class_id": row["class_id"], "path": extract_storage_path(row["file_url"], "materials")} for row in materials],
                               "classes": rows("classes", "id,teacher_id"), "enrollments": enrollments, "proofs": proof_targets}
            Path("../frontend/tests/.phase16e2a-targets.json").write_text(json.dumps(browser_targets), encoding="utf-8")
            output["rotationJournal"] = {"entries": len(journal), "retired": sum(bool(row.get("retired")) for row in journal),
                                          "readOnly": True, "rotationExecuted": False}
        for table in ("profiles", "classes", "class_students", "materials", "practice_sessions", "exercise_questions", "level_recommendations", "registrations"):
            select = "class_id" if table == "class_students" else "id,correct_index" if table == "exercise_questions" else "id"
            response = client.get(f"{settings.SUPABASE_URL}/rest/v1/{table}", headers={"apikey": anon_key}, params={"select": select, "limit": 1})
            data = response.json()
            count = len(data) if isinstance(data, list) else 0
            output["anonymousTables"][table] = {"status": response.status_code, "rows": count,
                "result": "PASS" if count == 0 and response.status_code in (200, 400, 401, 403, 404) else "FAIL"}
        for bucket in ("materials", "payment-proofs"):
            response = client.get(f"{settings.SUPABASE_URL}/storage/v1/bucket/{bucket}", headers=_headers())
            output.setdefault("privateBuckets", {})[bucket] = response.status_code == 200 and response.json().get("public") is False
        for index, material in enumerate(materials, 1):
            path = extract_storage_path(material["file_url"], "materials")
            public = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/public/materials/{quote(path, safe='/')}")
            fresh = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/public/materials/{quote(path, safe='/')}",
                               params={"phase16e2a_verification": str(uuid4())}, headers={"Cache-Control": "no-cache"})
            private = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/materials/{quote(path, safe='/')}", headers=_headers())
            output["materials"].append({"targetIndex": index, "anonymousGETStatus": public.status_code,
                "pdfBytesReturned": public.content.startswith(b"%PDF"), "anonymousBytes": len(public.content),
                "cdnCacheStatus": public.headers.get("cf-cache-status"), "cacheControl": public.headers.get("cache-control"),
                "anonymousResult": "PASS" if public.status_code in (400, 401, 403, 404) else "FAIL",
                "cacheBustingAnonymousGETStatus": fresh.status_code, "cacheBustingPDFBytesReturned": fresh.content.startswith(b"%PDF"),
                "cacheBustingCDNStatus": fresh.headers.get("cf-cache-status"),
                "trustedGETStatus": private.status_code, "trustedPDFBytesReturned": private.content.startswith(b"%PDF")})
            if args.final:
                entry = next((row for row in journal if row["id"] == material["id"]), None)
                parts = path.split("/")
                scoped = len(parts) == 3 and parts[:2] == [material["class_id"], material["added_by"]] and parts[2].endswith(".pdf")
                if scoped:
                    from uuid import UUID
                    UUID(parts[2][:-4])
                locator_matches = bool(entry and material["file_url"] == entry["new_path"] and entry.get("retired"))
                extracted = _extract_text_from_bytes(private.content)
                output["materials"][-1].update({"scopedPrivateLocator": scoped, "matchesRetiredJournalDestination": locator_matches,
                    "hashMatchesRotationSource": bool(entry and hashlib.sha256(private.content).hexdigest() == entry.get("sha256")),
                    "privateExtraction": {"pages": extracted.page_count, "characters": len(extracted.text), "result": "PASS" if extracted.text.strip() else "FAIL"}})
                if not entry:
                    raise RuntimeError("Material absent from rotation journal")
                old_path = extract_storage_path(entry["old_path"], "materials")
                old_public = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/public/materials/{quote(old_path, safe='/')}")
                old_private = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/materials/{quote(old_path, safe='/')}", headers=_headers())
                output["materials"][-1]["oldObject"] = {"anonymousGETStatus": old_public.status_code, "pdfBytesReturned": old_public.content.startswith(b"%PDF"),
                    "cdnCacheStatus": old_public.headers.get("cf-cache-status"), "trustedGETStatus": old_private.status_code,
                    "trustedPDFBytesReturned": old_private.content.startswith(b"%PDF"),
                    "result": "PASS" if old_public.status_code in (400,401,403,404) and not old_public.content.startswith(b"%PDF") else "FAIL"}
        for index, registration in enumerate(registrations, 1):
            if not registration.get("payment_proof_url"):
                continue
            try:
                path = extract_storage_path(registration["payment_proof_url"], "payment-proofs")
            except ValueError:
                continue
            response = client.get(f"{settings.SUPABASE_URL}/storage/v1/object/public/payment-proofs/{quote(path, safe='/')}")
            output["proofs"].append({"targetIndex": index, "anonymousGETStatus": response.status_code,
                                   "result": "PASS" if response.status_code in (400, 401, 403, 404) else "FAIL"})
        keys = rows("exercise_questions", "correct_index")
        output["trustedAnswerKeys"] = {"rows": len(keys), "objectiveKeysPresent": sum(row.get("correct_index") is not None for row in keys),
                                       "result": "PASS" if keys else "FAIL"}
        # PostgREST does not normally expose pg_catalog. Never create an SQL RPC or
        # broaden exposed schemas to obtain the catalog for a test.
        catalog = client.get(f"{settings.SUPABASE_URL}/rest/v1/pg_policies", headers={**_headers(), "Accept-Profile": "pg_catalog"},
                             params={"select": "policyname,schemaname,tablename,with_check", "tablename": "eq.level_recommendations"})
        output["policyCatalog"] = {"status": catalog.status_code, "result": "SKIPPED" if catalog.status_code != 200 else "PASS",
                                   "reason": "Catalog read only; no SQL executor configured"}
        if catalog.status_code == 200:
            # Output policy predicates only, never credentials or file locators.
            output["policyCatalog"]["policies"] = catalog.json()

    if not enrollments:
        raise RuntimeError("No enrolled Student fixture")
    enrollment = enrollments[0]
    identity = AuthenticatedUser(enrollment["student_id"], None)
    own = next(row for row in materials if row["class_id"] == enrollment["class_id"])
    path = extract_storage_path(own["file_url"], "materials")
    for skill in ("reading", "writing", "listening", "speaking"):
        for locator_kind in ("legacy URL", "plain private object path"):
            locator = f"{settings.SUPABASE_URL}/storage/v1/object/public/materials/{quote(path, safe='/')}" if locator_kind == "legacy URL" else path
            def get_material(*args, **kwargs):
                row = supabase_get_one(*args, **kwargs)
                return {**row, "file_url": locator} if row else None
            exercise = ExerciseData(question="Verification fixture", instruction="Verification fixture",
                options=["A", "B"] if skill in ("reading", "listening") else None,
                correct_index=1 if skill in ("reading", "listening") else None,
                passage="Fixture" if skill == "reading" else None, script="Fixture" if skill == "listening" else None)
            with patch("app.routes.ai.supabase_get_one", side_effect=get_material), patch("app.services.pdf_service.httpx.get", side_effect=AssertionError("Public HTTP forbidden")), patch("app.routes.ai.generate_exercise", new_callable=AsyncMock, return_value=exercise) as ai, patch("app.routes.ai.supabase_insert", side_effect=[{"id": "00000000-0000-4000-8000-000000000001"}, {"id": "00000000-0000-4000-8000-000000000002"}]) as insert:
                response = asyncio.run(generate_exercise_endpoint(ExerciseRequest(material_id=own["id"], level="B1", skill=skill), identity))
                characters = len(ai.call_args.kwargs["material_text"]) if ai.called else 0
                success = response.success and characters > 0 and ai.await_count == 1 and insert.call_count == 2 and "correct_index" not in response.model_dump()
            output["generation"].append({"skill": skill, "locator": locator_kind, "result": "PASS" if success else "FAIL",
                "actualPrivateExtractedCharacters": characters, "mockedAIInvocations": ai.await_count,
                "mockedPersistenceCalls": insert.call_count, "publicHTTPAllowed": False})
            print(f"{skill} / {locator_kind}: {'PASS' if success else 'FAIL'}", flush=True)
    other = next((row for row in materials if row["class_id"] != enrollment["class_id"]), None)
    if other:
        with patch("app.routes.ai.extract_from_private_storage") as pdf, patch("app.routes.ai.generate_exercise", new_callable=AsyncMock) as ai, patch("app.routes.ai.supabase_insert") as insert:
            try:
                asyncio.run(generate_exercise_endpoint(ExerciseRequest(material_id=other["id"], level="B1", skill="reading"), identity))
                status = 200
            except HTTPException as exc:
                status = exc.status_code
            output["unauthorizedGeneration"] = {"status": status, "privateDownloads": pdf.call_count, "AIInvocations": ai.await_count,
                "persistenceCalls": insert.call_count, "result": "PASS" if status == 403 and not pdf.called and not ai.called and not insert.called else "FAIL"}
    filename = "phase16e2a-final-server-evidence.json" if args.final else "phase16e2a-postmigration-server-evidence.json"
    Path("../docs", filename).write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Verification stopped ({type(exc).__name__}); no provider details or credentials printed.", file=sys.stderr)
        sys.exit(1)
