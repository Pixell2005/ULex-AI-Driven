"""
ULex Backend — Application configuration.

Development reads the environment and .env. Local staging uses a separate file.
"""

import os
import re
from pathlib import Path

from dotenv import dotenv_values
from pydantic_settings import BaseSettings, SettingsConfigDict


STAGING_URL = "https://ykliudmkzuisbuesopel.supabase.co"
STAGING_ENV_FILE = Path(__file__).resolve().parents[2] / ".env.staging.local"
MOCK_AI_ENV = "local-mock-ai"
MOCK_AI_SUPABASE_URL = "http://127.0.0.1:54321"
MOCK_AI_ENV_FILE = STAGING_ENV_FILE.with_name(".env.mock-ai.local")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Server ─────────────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    GENERATION_DIAGNOSTICS: bool = True  # additionally gated to development/test
    GENERATION_PRODUCTION_DIAGNOSTICS: bool = False  # stdout, generation_invalid only
    EVALUATION_PRODUCTION_DIAGNOSTICS: bool = False  # stdout, productive evaluation failures only
    GENERATION_DEEP_DIAGNOSTICS: bool = False  # sensitive local excerpts; never production
    # Requires reviewed migration 012 and a coordinated ALL-worker rollout.
    # No fallback to unclaimed work if enabled but its RPCs are unavailable.
    GENERATION_SINGLE_FLIGHT_ENABLED: bool = False
    PANELIST_SAVED_ONLY_MODE: bool = False
    STAGING_LIVE_AI_ENABLED: bool = False
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # ── CORS ───────────────────────────────────────────────────────────────────
    # Comma-separated list of allowed origins.
    # Default includes the Vite frontend dev server.
    CORS_ORIGINS_STR: str = "http://localhost:8443"

    @property
    def CORS_ORIGINS(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS_STR.split(",") if o.strip()]

    # ── Supabase (future server-side use only) ─────────────────────────────────
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""  # Never expose to frontend

    # Registration decisions use application email, separate from Supabase Auth.
    RESEND_API_KEY: str = ""
    REGISTRATION_EMAIL_FROM: str = ""

    # ── OpenAI (future AI phase — not used yet) ────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    # Independent Writing roles; OPENAI_MODEL remains the other skills' setting.
    WRITING_GENERATION_MODEL: str = "gpt-5.5"
    WRITING_VERIFIER_MODEL: str = "gpt-5.5"
    WRITING_EVALUATION_MODEL: str = "gpt-5.5"
    # Independent Speaking assessment roles; STT remains a specialized model.
    SPEAKING_GENERATION_MODEL: str = "gpt-5.5"
    SPEAKING_VERIFIER_MODEL: str = "gpt-5.5"
    SPEAKING_EVALUATION_MODEL: str = "gpt-5.5"
    READING_GENERATION_MODEL: str = "gpt-5.5"
    READING_VERIFIER_MODEL: str = "gpt-5.5"
    READING_EVALUATION_MODEL: str = "gpt-5.5"
    LISTENING_GENERATION_MODEL: str = "gpt-5.5"
    # Keep new Listening exercises closed until V3 is explicitly released.
    LISTENING_NEW_GENERATION_DISABLED: bool = True
    # Opt-in request-local pilot. Never enabled by client input or automatic fallback.
    LISTENING_HYBRID_PILOT: bool = False
    LISTENING_VERIFIER_MODEL: str = "gpt-5.5"
    # Objective MCQs are graded locally; reserved for explicitly semantic answers.
    LISTENING_EVALUATION_MODEL: str = "gpt-5.5"
    # TTS settings — configurable via .env without hardcoding
    # Supported models: tts-1, tts-1-hd
    # Supported voices: alloy, echo, fable, onyx, nova, shimmer
    OPENAI_TTS_MODEL: str = "tts-1"
    OPENAI_TTS_VOICE: str = "alloy"
    # Listening-only expressive speech. Generic TTS/generation remain unchanged.
    LISTENING_TTS_MODEL: str = "gpt-4o-mini-tts"
    LISTENING_TTS_EXPRESSIVE: bool = True
    LISTENING_NARRATOR_VOICE: str = ""  # inherit existing narrator voice
    LISTENING_DIALOGUE_VOICES: str = "nova,onyx,alloy,echo,shimmer,fable"
    LISTENING_TTS_SPEED: float = 1.0
    LISTENING_TTS_DELIVERY_INSTRUCTIONS: str = ""
    # Completed Speaking recordings only; independent of text generation/TTS.
    SPEAKING_STT_MODEL: str = "gpt-transcribe"


class StagingSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, hide_input_in_errors=True)

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        return (init_settings,)


def load_staging_settings(path: Path, *, full: bool = False) -> Settings:
    if any(name.upper() == "OPENAI_API_KEY" and value for name, value in os.environ.items()):
        raise RuntimeError("Clear OPENAI_API_KEY from the shell before starting ULex staging.")
    if not path.is_file():
        raise RuntimeError("Missing backend/.env.staging.local for ULex staging.")
    try:
        with path.open(encoding="utf-8-sig") as stream:
            values = dotenv_values(stream=stream, interpolate=False)
    except (OSError, UnicodeError):
        raise RuntimeError("Could not read backend/.env.staging.local for ULex staging.") from None
    if values.keys() - {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "STAGING_LIVE_AI_ENABLED",
                        "OPENAI_API_KEY", "GENERATION_DIAGNOSTICS"}:
        raise RuntimeError("Backend staging config contains an unsupported setting.")
    if values.get("SUPABASE_URL") != STAGING_URL:
        raise RuntimeError("Backend staging SUPABASE_URL must match the pinned staging project.")
    key = values.get("SUPABASE_SERVICE_ROLE_KEY") or ""
    if not re.fullmatch(r"sb_secret_[A-Za-z0-9_-]+", key):
        raise RuntimeError("Supply a staging sb_secret_ key in backend/.env.staging.local.")
    opt_in = values.get("STAGING_LIVE_AI_ENABLED", "false")
    if opt_in not in ("true", "false"):
        raise RuntimeError("STAGING_LIVE_AI_ENABLED must be true or false in backend/.env.staging.local.")
    diagnostics = values.get("GENERATION_DIAGNOSTICS", "false")
    if diagnostics not in ("true", "false"):
        raise RuntimeError("GENERATION_DIAGNOSTICS must be true or false in backend/.env.staging.local.")
    if "OPENAI_API_KEY" in values and "STAGING_LIVE_AI_ENABLED" not in values:
        raise RuntimeError("Set STAGING_LIVE_AI_ENABLED explicitly when configuring an OpenAI key for staging.")
    live_ai = full and opt_in == "true"
    openai_key = values.get("OPENAI_API_KEY") or ""
    if live_ai and (not openai_key or any(char.isspace() for char in openai_key)):
        raise RuntimeError("Full Staging live AI requires an OpenAI key in backend/.env.staging.local.")
    return StagingSettings(
        APP_ENV="staging-full" if full else "staging",
        SUPABASE_URL=STAGING_URL,
        SUPABASE_SERVICE_ROLE_KEY=key,
        API_HOST="127.0.0.1",
        API_PORT=8101 if full else 8100,
        CORS_ORIGINS_STR=f"http://127.0.0.1:{8544 if full else 8543}",
        STAGING_LIVE_AI_ENABLED=live_ai,
        OPENAI_API_KEY=openai_key if live_ai else "",
        PANELIST_SAVED_ONLY_MODE=not full,
        GENERATION_SINGLE_FLIGHT_ENABLED=live_ai,
        LISTENING_NEW_GENERATION_DISABLED=not live_ai,
        LISTENING_HYBRID_PILOT=False,
        GENERATION_DIAGNOSTICS=full and diagnostics == "true",
        GENERATION_DEEP_DIAGNOSTICS=False,
    )


def load_mock_ai_settings(path: Path) -> Settings:
    if any(name.upper() == "OPENAI_API_KEY" and value for name, value in os.environ.items()):
        raise RuntimeError("Clear OPENAI_API_KEY before starting the offline AI profile.")
    try:
        with path.open(encoding="utf-8-sig") as stream:
            values = dotenv_values(stream=stream, interpolate=False)
    except (OSError, UnicodeError):
        raise RuntimeError("Create backend/.env.mock-ai.local for the disposable local Supabase stack.") from None
    if values.keys() != {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"} or values["SUPABASE_URL"] != MOCK_AI_SUPABASE_URL:
        raise RuntimeError("The offline AI profile accepts only the pinned loopback Supabase URL and its local key.")
    key = values["SUPABASE_SERVICE_ROLE_KEY"] or ""
    if not re.fullmatch(r"sb_secret_[A-Za-z0-9_-]+|[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", key):
        raise RuntimeError("Supply the service credential from the disposable local Supabase stack.")
    return StagingSettings(
        APP_ENV=MOCK_AI_ENV, SUPABASE_URL=MOCK_AI_SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY=key,
        API_HOST="127.0.0.1", API_PORT=8102, CORS_ORIGINS_STR="http://127.0.0.1:8545",
        OPENAI_API_KEY="", GENERATION_SINGLE_FLIGHT_ENABLED=True, LISTENING_NEW_GENERATION_DISABLED=False,
        LISTENING_HYBRID_PILOT=False, GENERATION_DIAGNOSTICS=False, GENERATION_DEEP_DIAGNOSTICS=False,
    )


def load_settings() -> Settings:
    environment = os.environ.get("APP_ENV", "").strip().lower()
    if environment == MOCK_AI_ENV:
        return load_mock_ai_settings(MOCK_AI_ENV_FILE)
    if environment in {"staging", "staging-full"}:
        return load_staging_settings(STAGING_ENV_FILE, full=environment == "staging-full")
    normal = Settings()
    if normal.APP_ENV.strip().lower() == MOCK_AI_ENV:
        raise RuntimeError("Start the offline AI profile with backend/run_mock_ai.py.")
    if normal.APP_ENV.strip().lower() in {"staging", "staging-full"}:
        raise RuntimeError("Select staging with APP_ENV=staging in the process or use backend/run_staging.py.")
    return normal


# Module-level singleton used by the rest of the app
settings = load_settings()
