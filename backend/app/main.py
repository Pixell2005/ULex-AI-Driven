"""
ULex Backend — FastAPI application entry point.
"""

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.panelist_saved_only import PanelistSavedOnly
from app.routes import health, ai, materials, evaluate, transcribe, tts, auth, storage, admin, teacher_ai_review

app = FastAPI(
    title="ULex Backend",
    description="Backend API for the ULex English learning platform.",
    version="0.1.0",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Allow the Vite frontend dev server and any additional origins from .env.
# Keep CORS outside the gate so preflights and blocked responses work in browsers.
app.add_middleware(PanelistSavedOnly)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(ai.router)
app.include_router(materials.router)
app.include_router(evaluate.router)
app.include_router(transcribe.router)
app.include_router(tts.router)
app.include_router(auth.router)
app.include_router(storage.router)
app.include_router(admin.router)
app.include_router(teacher_ai_review.router)

from app.routes import speaking_pilot
app.include_router(speaking_pilot.router)

from app.core.safe_errors import http_error, validation_error
from starlette.exceptions import HTTPException
from fastapi.exceptions import RequestValidationError
app.add_exception_handler(HTTPException, http_error)
app.add_exception_handler(RequestValidationError, validation_error)

@app.middleware('http')
async def controlled_failure(request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        # Never log exception bodies, request bodies, credentials or locators.
        from fastapi.responses import JSONResponse
        logging.getLogger('ulex').error('Unexpected request failure category=%s', type(exc).__name__)
        return JSONResponse(status_code=500, content={'detail': "We couldn't complete this right now. Please try again."})

# Outermost scope starts before request validation; only metadata reaches disk.
from app.core.generation_diagnostics import middleware as generation_diagnostics

@app.middleware('http')
async def observe_generation(request, call_next):
    if settings.PANELIST_SAVED_ONLY_MODE:
        return await call_next(request)
    return await generation_diagnostics(request, call_next)

from app.core.runtime_attestation import emit_startup_attestation

def startup_runtime_attestation():
    emit_startup_attestation(app)
    if settings.PANELIST_SAVED_ONLY_MODE:
        logging.getLogger('uvicorn.error').info('ULEX_PANELIST_SAVED_ONLY active=true pid=%s', os.getpid())
    if settings.APP_ENV == 'staging-full':
        logging.getLogger('uvicorn.error').info('ULEX_STAGING_FULL active=true ai=%s pid=%s',
            str(settings.STAGING_LIVE_AI_ENABLED).lower(), os.getpid())

app.add_event_handler('startup', startup_runtime_attestation)
