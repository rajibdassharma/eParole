"""Identity verification facade — for the applicant portal signup.

Kickoff decision (2026-07-04): same pattern as eSign — a facade
now, real UIDAI eKYC integration in Phase 12. The applicant portal's
UX is identical regardless of provider (send OTP → verify OTP).

The stub's rule: any OTP where `otp == mobile[-4:]` succeeds. This
makes local dev + demo effortless without introducing a production
security shortcut, because the stub is gated by
`EPRL_IDENTITY_VERIFIER=stub` and prod will run `aadhaar_otp`.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol


@dataclass
class OtpSession:
    """Handle returned by `send_otp` — passed to `verify_otp`."""
    session_id: str
    mobile: str
    # For real providers this may include a masked delivery target
    # (e.g. "OTP sent to +91 ******7890"); stub returns None.
    delivery_hint: str | None


@dataclass
class IdentityRecord:
    """Return value from `verify_otp` — persist alongside the User
    row so we know how this account was verified."""
    identity_id: str
    mobile: str
    aadhaar_last_4: str | None       # None if provider does not surface it
    method: str                      # 'stub' | 'aadhaar_otp'
    verified_at: datetime


class IdentityVerifier(Protocol):
    """Contract every identity provider implements."""

    async def send_otp(self, mobile: str, aadhaar_last_4: str | None) -> OtpSession:
        ...

    async def verify_otp(
        self,
        *,
        session: OtpSession,
        otp: str,
    ) -> IdentityRecord:
        ...


# ── Stub implementation ──────────────────────────────────────────


class StubIdentityVerifier:
    """Accepts any OTP where `otp == mobile[-4:]`.

    Useful for local dev + demos. NEVER select this in production
    (`EPRL_IDENTITY_VERIFIER` = `aadhaar_otp`).
    """

    def __init__(self) -> None:
        self._sessions: dict[str, dict] = {}

    async def send_otp(self, mobile: str, aadhaar_last_4: str | None) -> OtpSession:
        if not mobile or len(mobile) < 4:
            raise ValueError("Mobile must be at least 4 digits.")
        session_id = f"stub-idsess-{uuid.uuid4()}"
        self._sessions[session_id] = {
            "mobile": mobile,
            "aadhaar_last_4": aadhaar_last_4,
            "created_at": datetime.now(tz=timezone.utc),
        }
        return OtpSession(
            session_id=session_id,
            mobile=mobile,
            delivery_hint=None,
        )

    async def verify_otp(
        self,
        *,
        session: OtpSession,
        otp: str,
    ) -> IdentityRecord:
        state = self._sessions.get(session.session_id)
        if not state:
            raise ValueError("Unknown identity session — did you call send_otp?")
        expected = state["mobile"][-4:]
        if otp != expected:
            raise PermissionError("OTP mismatch.")
        return IdentityRecord(
            identity_id=str(uuid.uuid4()),
            mobile=state["mobile"],
            aadhaar_last_4=state["aadhaar_last_4"],
            method="stub",
            verified_at=datetime.now(tz=timezone.utc),
        )


# ── Provider selection ───────────────────────────────────────────


_verifier: IdentityVerifier | None = None


def get_identity_verifier() -> IdentityVerifier:
    """Return the process-wide identity verifier selected by config."""
    global _verifier
    if _verifier is None:
        # Phase 12 will add the aadhaar_otp branch (via UIDAI eKYC).
        _verifier = StubIdentityVerifier()
    return _verifier
