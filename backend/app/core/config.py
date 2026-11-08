"""
ULex Backend — Application configuration.

All settings are read from environment variables (or a .env file).
No secrets are hardcoded here.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    GENERATION_DEEP_DIAGNOSTICS: bool = False  # sensitive local excerpts; never production
    # Requires reviewed migration 012 and a coordinated ALL-worker rollout.
    # No fallback to unclaimed work if enabled but its RPCs are unavailable.
    GENERATION_SINGLE_FLIGHT_ENABLED: bool = False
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
    # Opt-in server restriction for new exercises. Saved sessions remain available.
    LISTENING_NEW_GENERATION_DISABLED: bool = False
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


# Module-level singleton used by the rest of the app
settings = Settings()
