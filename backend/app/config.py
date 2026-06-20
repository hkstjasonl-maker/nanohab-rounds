"""Runtime configuration. Everything is env-driven so swapping a mock for
a real client is a one-line env change — never a code change."""
from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- database ---------------------------------------------------------
    database_url: str = "postgresql://rounds:rounds@localhost:5432/rounds"
    # Role the backend assumes for its trusted (service) operations.
    # service_role bypasses RLS, mirroring Supabase's service key.
    db_service_role: str = "service_role"

    # --- LLM --------------------------------------------------------------
    # Provider is selected at startup. Default "auto" promotes to the real
    # client iff ANTHROPIC_API_KEY is present, else uses the credential-free
    # mock so the whole loop runs with no secrets. Force with "mock"/"anthropic".
    llm_provider: str = "auto"          # "auto" | "mock" | "anthropic"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-4-8"
    anthropic_max_tokens: int = 1024

    # --- speech (front-end lip-sync) -------------------------------------
    speech_provider: str = "auto"       # "auto" | "mock" | "azure"
    azure_speech_key: str | None = None
    azure_speech_region: str | None = None
    azure_speech_voice: str = "zh-HK-HiuMaanNeural"

    # --- app --------------------------------------------------------------
    demo_user_id: str = "00000000-0000-0000-0000-0000000000aa"
    cors_origins: str = "*"

    def resolved_llm_provider(self) -> str:
        """mock unless a key is present and the operator hasn't forced mock."""
        if self.llm_provider == "mock":
            return "mock"
        if self.anthropic_api_key:
            return "anthropic"
        return "mock"  # "auto"/"anthropic" with no key -> safe fallback

    def resolved_speech_provider(self) -> str:
        if self.speech_provider == "mock":
            return "mock"
        if self.azure_speech_key and self.azure_speech_region:
            return "azure"
        return "mock"


@lru_cache
def get_settings() -> Settings:
    return Settings()
