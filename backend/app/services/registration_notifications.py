from datetime import datetime, timedelta, timezone
from typing import Literal

import httpx
from fastapi import HTTPException

from app.core.config import MOCK_AI_ENV, settings
from app.services.supabase_service import supabase_get_one, supabase_update_one

EmailStatus = Literal["pending", "uncertain", "sent", "review_required"]
# Resend retains idempotency keys for 24 hours. Stop retries before that window closes.
EMAIL_RETRY_WINDOW = timedelta(hours=23)


def send_registration_rejection(registration_id: str) -> EmailStatus:
    filters = {"id": registration_id, "status": "Rejected"}
    try:
        row = supabase_get_one(
            "registrations", filters,
            "email,reject_reason,rejection_email_status,rejection_email_started_at",
        )
    except (RuntimeError, ValueError, httpx.HTTPError):
        return "uncertain"

    if not row or not row.get("rejection_email_status") or not row.get("reject_reason"):
        raise HTTPException(409, "This registration has no rejection email to send.")
    status = row["rejection_email_status"]
    if status == "sent":
        return "sent"
    if settings.APP_ENV in ("staging", "staging-full", MOCK_AI_ENV) or settings.PANELIST_SAVED_ONLY_MODE:
        return status
    if not settings.RESEND_API_KEY or not settings.REGISTRATION_EMAIL_FROM:
        return status

    try:
        now = datetime.now(timezone.utc)
        if status == "pending":
            claimed = supabase_update_one(
                "registrations", {**filters, "rejection_email_status": "pending"},
                {"rejection_email_status": "uncertain", "rejection_email_started_at": now.isoformat()},
            )
            if not claimed:
                return "uncertain"
        else:
            started_at = datetime.fromisoformat(row["rejection_email_started_at"] or "")
            if now - started_at >= EMAIL_RETRY_WINDOW:
                return "review_required"

        response = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Idempotency-Key": f"ulex-registration-rejected/{registration_id}",
            },
            json={
                "from": settings.REGISTRATION_EMAIL_FROM,
                "to": [row["email"]],
                "subject": "Keputusan pendaftaran ULex",
                "text": (
                    "Halo,\n\nPendaftaran Anda di ULex tidak disetujui.\n\n"
                    f"Alasan dari admin:\n{row['reject_reason']}\n\n"
                    "Terima kasih,\nTim ULex"
                ),
            },
            timeout=8,
        )
        response.raise_for_status()
        receipt = response.json()
        if not isinstance(receipt, dict) or not receipt.get("id"):
            return "uncertain"
        saved = supabase_update_one(
            "registrations", filters, {"rejection_email_status": "sent"},
        )
        return "sent" if saved else "uncertain"
    except (KeyError, TypeError, RuntimeError, ValueError, httpx.HTTPError):
        return "uncertain"
