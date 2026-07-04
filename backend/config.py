"""eParole configuration.

All settings live in .env with the EPRL_ prefix. Two hardening rules
inherited from CyberFraud lessons and applied from day one:

  1. JWT_SECRET is REQUIRED — the process refuses to start if it's
     missing, the default placeholder, or shorter than 32 chars.
  2. All future secret drift (bcrypt version, provider config,
     CORS) is caught at import time via Pydantic Settings.
"""
from urllib.parse import quote_plus
from typing import Literal

from pydantic_settings import BaseSettings


_DEFAULT_JWT_SECRET = "REPLACE-ME-WITH-64-CHAR-HEX"
_JWT_MIN_LENGTH = 32


class Settings(BaseSettings):
    # ── Database ────────────────────────────────────────────────────
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "eparole"

    # ── JWT ─────────────────────────────────────────────────────────
    JWT_SECRET: str = _DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    STAFF_JWT_EXPIRE_MINUTES: int = 480       # 8 hours
    APPLICANT_JWT_EXPIRE_MINUTES: int = 120   # 2 hours

    # ── CORS ────────────────────────────────────────────────────────
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174"

    # ── Docs ────────────────────────────────────────────────────────
    DISABLE_DOCS: bool = False

    # ── Facades (Phase 0 + 1.5). Real providers land in Phase 12. ───
    ESIGN_PROVIDER: Literal["stub", "aadhaar", "class3_dsc"] = "stub"
    IDENTITY_VERIFIER: Literal["stub", "aadhaar_otp"] = "stub"
    # Third facade — added Phase 1.5 after NIC screenshot review. The
    # prisoner master lives in the upstream ePrisons system; eParole
    # pulls it through this facade rather than owning it.
    PRISONER_REGISTRY_PROVIDER: Literal["stub", "eprisons_api"] = "stub"

    class Config:
        env_prefix = "EPRL_"
        env_file = ".env"

    @property
    def database_url(self) -> str:
        pwd = quote_plus(self.DB_PASSWORD)
        return (
            f"mysql+asyncmy://{self.DB_USER}:{pwd}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )


settings = Settings()

# Fail-loud on a weak JWT secret. Never ship with a default value.
# Enforced from day one — no repeat of the CyberFraud silent-insecure
# regression where the app ran for weeks on the public placeholder.
if settings.JWT_SECRET == _DEFAULT_JWT_SECRET:
    raise RuntimeError(
        "EPRL_JWT_SECRET is using the placeholder default. "
        "Set it in .env to a strong random value before starting the backend. "
        "Generate one with:  openssl rand -hex 32"
    )
if len(settings.JWT_SECRET) < _JWT_MIN_LENGTH:
    raise RuntimeError(
        f"EPRL_JWT_SECRET is too short ({len(settings.JWT_SECRET)} chars). "
        f"Minimum {_JWT_MIN_LENGTH} characters. "
        f"Generate a stronger one with:  openssl rand -hex 32"
    )
