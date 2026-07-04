"""Health + feature-flag endpoints.

`/health` — liveness probe for nginx / systemd / uptime monitor.
`/api/v1/features` — public config surface for the frontends. Used
by the applicant and staff SPAs to know which providers are wired
(so, e.g., the signup form can say "OTP will be sent to your
mobile" only when real Aadhaar OTP is on).
"""
from fastapi import APIRouter

from config import settings


router = APIRouter()


@router.get("/health")
async def health():
    return {"ok": True, "service": "eParole"}


@router.get("/api/v1/features")
async def features():
    """Public — no auth. Both SPAs read this on mount."""
    return {
        "esign_provider": settings.ESIGN_PROVIDER,
        "identity_verifier": settings.IDENTITY_VERIFIER,
        "prisoner_registry_provider": settings.PRISONER_REGISTRY_PROVIDER,
        "esign_is_stub": settings.ESIGN_PROVIDER == "stub",
        "identity_is_stub": settings.IDENTITY_VERIFIER == "stub",
        "prisoner_registry_is_stub": settings.PRISONER_REGISTRY_PROVIDER == "stub",
    }
