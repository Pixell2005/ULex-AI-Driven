"""
ULex Backend — FastAPI application entry point.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routes import health, ai, materials, evaluate, transcribe, tts, auth, storage, admin

app = FastAPI(
    title="ULex Backend",
    description="Backend API for the ULex English learning platform.",
    version="0.1.0",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Allow the Vite frontend dev server and any additional origins from .env.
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
        import logging
        from fastapi.responses import JSONResponse
        logging.getLogger('ulex').error('Unexpected request failure category=%s', type(exc).__name__)
        return JSONResponse(status_code=500, content={'detail': "We couldn't complete this right now. Please try again."})

# Outermost scope starts before request validation; only metadata reaches disk.
from app.core.generation_diagnostics import middleware as generation_diagnostics
app.middleware('http')(generation_diagnostics)

from app.core.runtime_attestation import emit_startup_attestation

def startup_runtime_attestation():
    emit_startup_attestation(app)

app.add_event_handler('startup', startup_runtime_attestation)
