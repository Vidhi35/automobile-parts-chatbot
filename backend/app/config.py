"""Application settings loaded from environment variables / .env file."""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory (this file lives in backend/app/config.py)
BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent
STATIC_DIR = BASE_DIR / "app" / "static"
FRONTEND_DIST_DIR = REPO_ROOT / "frontend" / "dist"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- Branding ----
    APP_NAME: str = "AutoParts Hub"
    BUSINESS_NAME: str = "AutoParts Hub"
    BUSINESS_TAGLINE: str = "Genuine spare parts for every ride"
    BUSINESS_ADDRESS: str = "Shop 14, MG Road, Pune, Maharashtra 411001"
    BUSINESS_PHONE: str = "+91 98765 43210"

    # ---- Database ----
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'automobile_parts.db').as_posix()}"

    # ---- Security ----
    JWT_SECRET_KEY: str = "change-me-to-a-long-random-secret-string-for-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    # ---- Default admin ----
    ADMIN_NAME: str = "Store Admin"
    ADMIN_EMAIL: str = "admin@autopartshub.local"
    ADMIN_PASSWORD: str = "Admin@123"

    # ---- Seeding ----
    AUTO_SEED: bool = True
    SEED_DEMO_DATA: bool = True

    # ---- Rate limiting (per minute per IP; 0 disables) ----
    RATE_LIMIT_CHAT_PER_MINUTE: int = 40
    RATE_LIMIT_TRACK_PER_MINUTE: int = 20
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 10
    RATE_LIMIT_PUBLIC_PER_MINUTE: int = 240

    # ---- Frontend hosting (production) ----
    # When True and frontend/dist/index.html exists, FastAPI serves the built React
    # SPA (and client-side routes) from the same origin as the API.
    SERVE_FRONTEND: bool = True

    # ---- CORS ----
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # ---- Optional LLM (natural-language understanding only) ----
    LLM_PROVIDER: str = "auto"  # auto | groq | gemini | none
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: float = 8.0

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
