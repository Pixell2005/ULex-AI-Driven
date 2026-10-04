"""
ULex Backend — Health check endpoint.
"""

from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel


router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    timestamp: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """
    Returns a simple health status for the ULex backend.
    Used by monitoring, deployment checks, and frontend connectivity tests.
    """
    return HealthResponse(
        status="ok",
        service="ULex Backend",
        version="0.1.0",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
