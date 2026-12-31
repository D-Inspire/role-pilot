"""Environment-based configuration (FR-003, SEC-003).

All secrets are typed as ``SecretStr`` so they never render in reprs, logs or API
responses (FR-004). Values come from environment variables or a local ``.env`` file
in development; production must use a managed secrets solution that injects env vars.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal, get_args

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

CsvList = Annotated[list[str], NoDecode]
AIProviderName = Literal["local", "openai", "anthropic", "gemini", "groq", "openrouter", "ollama"]
AI_PROVIDER_NAMES: tuple[str, ...] = get_args(AIProviderName)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- application -------------------------------------------------------------
    app_name: str = "RolePilot"
    environment: Literal["development", "test", "staging", "production"] = "development"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    web_base_url: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000"
    cors_origins: CsvList = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- database / queue -----------------------------------------------------------
    database_url: str = "sqlite:///./rolepilot.db"
    redis_url: str = "redis://localhost:6379/0"
    celery_task_always_eager: bool = False

    # --- auth ------------------------------------------------------------------------
    secret_key: SecretStr = SecretStr("dev-only-change-me-dev-only-change-me-0000")
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 14
    allow_registration: bool = True  # only the first user may register unless enabled
    # New accounts confirm their email with a 6-digit code before they can sign in (needs SMTP_* in production).
    require_email_verification: bool = True
    email_code_ttl_minutes: int = 15
    email_code_resend_seconds: int = 60
    email_code_max_attempts: int = 5
    cookie_secure: bool = False

    # --- encryption (token vault + document storage). Keys are kept separate from DB.
    token_encryption_key: SecretStr | None = None  # Fernet key (urlsafe base64, 32 bytes)
    storage_encryption_key: SecretStr | None = None
    storage_dir: str = "./storage"

    # --- import limits (SEC-006 / SEC-007) ------------------------------------------
    max_upload_mb: int = 200
    max_archive_members: int = 2000
    max_uncompressed_mb: int = 1024
    max_compression_ratio: int = 200
    max_message_chars: int = 200_000

    # --- AI providers (provider abstraction) ----------------------------------------
    ai_provider: AIProviderName = "local"
    # Tried in order when the main provider fails or hits its quota; templates are the last resort.
    ai_fallback_providers: CsvList = Field(default_factory=list)
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4.1-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash"
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-120b"
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    ollama_base_url: str = "http://host.docker.internal:11434/v1"
    ollama_model: str = "llama3.2"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-opus-5-5"
    anthropic_effort: str = "medium"
    embedding_provider: Literal["local", "openai"] = "local"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 256
    ai_timeout_seconds: float = 45.0
    ai_max_retries: int = 2
    monthly_ai_budget_usd: float = 25.0
    ai_hard_stop_on_budget: bool = True

    # --- research providers ----------------------------------------------------------
    research_providers: CsvList = Field(default_factory=lambda: ["fixture"])
    brave_api_key: SecretStr | None = None
    research_timeout_seconds: float = 15.0

    # --- post photos: real, openly licensed photos only (never AI-generated) ------------
    # comma-separated: openverse (no key) | pexels (PEXELS_API_KEY) | fixture (tests/offline); empty = text-only
    image_providers: CsvList = Field(default_factory=lambda: ["openverse"])
    pexels_api_key: SecretStr | None = None
    image_max_bytes: int = 8_000_000

    # --- social integrations (capability flags default to disabled — §0.1 rule 9) ----
    integrations_mode: Literal["live", "sandbox"] = "sandbox"
    linkedin_enabled: bool = False
    linkedin_client_id: str | None = None
    linkedin_client_secret: SecretStr | None = None
    linkedin_api_version: str = "202510"
    facebook_enabled: bool = False
    meta_app_id: str | None = None
    meta_app_secret: SecretStr | None = None
    meta_graph_version: str = "v23.0"
    x_enabled: bool = False
    x_client_id: str | None = None
    x_client_secret: SecretStr | None = None
    publish_max_attempts: int = 3

    # --- jobs module ----------------------------------------------------------------------
    job_confirmation_ttl_minutes: int = 15
    job_manual_run_cooldown_seconds: int = 300
    job_scheduler_jitter_seconds: int = 600
    job_max_description_chars: int = 60_000
    job_fetch_timeout_seconds: float = 15.0
    job_fetch_max_bytes: int = 2_000_000
    greenhouse_boards: CsvList = Field(default_factory=list)
    lever_companies: CsvList = Field(default_factory=list)
    job_rss_feeds: CsvList = Field(default_factory=list)

    # --- PRD v1.2: apply from link / apply by email (flags default OFF until each phase ships) ------
    link_import_v2_enabled: bool = True  # Phase 1 shipped; set false to hide "Apply from link"
    email_submission_enabled: bool = False
    # Mail credentials are per user (connected in each account, encrypted at rest) — never configured here.
    mail_send_daily_cap: int = Field(default=20, ge=1, le=100)
    mail_check_mx: bool = True  # recipient domains must accept mail (DNS MX lookup); tests turn it off

    # --- notifications -----------------------------------------------------------------
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str = "rolepilot@localhost"
    fcm_project_id: str | None = None
    fcm_service_account_json: SecretStr | None = None

    @model_validator(mode="before")
    @classmethod
    def _blank_means_unset(cls, data: object) -> object:
        """`KEY=` lines (as in .env.example) mean "not set", never an empty secret/URL/id.

        An empty SECRET_KEY would otherwise break JWT signing; production still refuses to start
        without real values (validate_for_production).
        """
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if not (isinstance(v, str) and v.strip() == "")}
        return data

    @field_validator("ai_fallback_providers")
    @classmethod
    def _known_fallbacks(cls, v: list[str]) -> list[str]:
        unknown = [p for p in v if p not in AI_PROVIDER_NAMES]
        if unknown:
            raise ValueError(f"unknown AI provider(s): {', '.join(unknown)}")
        return v

    @field_validator("cors_origins", "research_providers", "image_providers", "greenhouse_boards", "lever_companies",
                     "job_rss_feeds", "ai_fallback_providers", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            stripped = v.strip()
            if stripped.startswith("["):
                import json

                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_for_production(self) -> list[str]:
        """Return a list of configuration problems that must block a production start."""
        problems: list[str] = []
        if self.secret_key.get_secret_value().startswith("dev-only"):
            problems.append("SECRET_KEY must be set to a strong random value")
        if not self.token_encryption_key:
            problems.append("TOKEN_ENCRYPTION_KEY is required")
        if not self.storage_encryption_key:
            problems.append("STORAGE_ENCRYPTION_KEY is required")
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL in production")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true in production (HTTPS only)")
        if any(not o.startswith("https://") for o in self.cors_origins):
            problems.append("CORS_ORIGINS must be HTTPS in production")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
