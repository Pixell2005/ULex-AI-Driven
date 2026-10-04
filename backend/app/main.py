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
