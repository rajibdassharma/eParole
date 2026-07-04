"""eSign facade.

Kickoff decision (2026-07-04): eSign ships as a facade — the
workflow layer codes against `ESignProvider`, and the MVP wire-up
is `StubESignProvider` which records enough for the audit trail
without any external gateway call. Real Aadhaar eSign / Class 3
DSC providers slot in via `EPRL_ESIGN_PROVIDER` in Phase 12.

Every signature the stub produces is marked `signature_method='stub'`
so post-integration audits can distinguish pre- and post-real
signatures without touching the schema.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from config import settings


@dataclass
class ESignSession:
    """Handle returned from `initiate` — passed to `complete` to
    finalise the signature. The stub can complete immediately; real
    providers redirect the actor to an OTP page and the frontend
    calls `complete` once the callback fires."""
    session_id: str
    redirect_url: str | None       # None for stub, URL for real providers
    ready_to_complete: bool         # True for stub, False until callback for real


@dataclass
class SignatureRecord:
    """Return value from `complete` — everything the caller needs to
    persist a `signature_records` row (Phase 3+ schema)."""
    signature_id: str
    signature_txn_id: str
    document_sha256: str
    signer_user_id: int
    signer_role: str
    signature_method: str           # 'stub' | 'aadhaar_esign' | 'class3_dsc'
    signature_cert_serial: str | None
    signed_at: datetime


@dataclass
class VerificationResult:
    """Return value from `verify` — for `/api/v1/sign/verify/{id}`."""
    signature_id: str
    status: str                     # 'stub' | 'verified' | 'invalid' | 'unknown'
    signer_user_id: int | None
    signer_role: str | None
    signed_at: datetime | None
    method: str
    cert_serial: str | None
    notes: str | None


class ESignProvider(Protocol):
    """The contract every provider (stub or real) implements.
    Workflow code depends on this Protocol only — never on a concrete
    class — so swapping providers is a config change."""

    async def initiate(
        self,
        *,
        pdf_bytes: bytes,
        actor_user_id: int,
        actor_role: str,
        purpose: str,
    ) -> ESignSession:
        ...

    async def complete(
        self,
        *,
        session: ESignSession,
        callback_payload: dict,
    ) -> SignatureRecord:
        ...

    async def verify(self, signature_id: str) -> VerificationResult:
        ...


# ── Stub implementation ──────────────────────────────────────────


class StubESignProvider:
    """MVP — computes a hash + synthetic txn id. No gateway calls.

    Notes:
      * The stub's in-memory session store is *not* the source of
        truth. It exists so `complete` can echo back a plausible
        session_id in dev. Real providers use the callback_payload
        instead.
      * A `signature_id` is generated in `complete` and expected to
        be persisted by the caller into `signature_records`. Later
        `verify` reads from that table (not from this store).
    """

    def __init__(self) -> None:
        self._sessions: dict[str, dict] = {}

    async def initiate(
        self,
        *,
        pdf_bytes: bytes,
        actor_user_id: int,
        actor_role: str,
        purpose: str,
    ) -> ESignSession:
        session_id = f"stub-sess-{uuid.uuid4()}"
        self._sessions[session_id] = {
            "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
            "actor_user_id": actor_user_id,
            "actor_role": actor_role,
            "purpose": purpose,
            "initiated_at": datetime.now(tz=timezone.utc),
        }
        # Stub can finalise straight away — no OTP redirect.
        return ESignSession(
            session_id=session_id,
            redirect_url=None,
            ready_to_complete=True,
        )

    async def complete(
        self,
        *,
        session: ESignSession,
        callback_payload: dict,
    ) -> SignatureRecord:
        # For the stub, callback_payload is ignored; real providers
        # pass the gateway's signed response here.
        state = self._sessions.get(session.session_id, {})
        if not state:
            raise ValueError(
                f"Unknown eSign session {session.session_id!r} — did you call initiate?"
            )
        return SignatureRecord(
            signature_id=str(uuid.uuid4()),
            signature_txn_id=f"stub-txn-{uuid.uuid4()}",
            document_sha256=state["sha256"],
            signer_user_id=state["actor_user_id"],
            signer_role=state["actor_role"],
            signature_method="stub",
            signature_cert_serial=None,
            signed_at=datetime.now(tz=timezone.utc),
        )

    async def verify(self, signature_id: str) -> VerificationResult:
        # In Phase 3+ this reads from `signature_records`. For now
        # (no DB row exists yet) we return an "unknown" verdict —
        # tests exercise the shape, not the lookup path.
        return VerificationResult(
            signature_id=signature_id,
            status="unknown",
            signer_user_id=None,
            signer_role=None,
            signed_at=None,
            method="stub",
            cert_serial=None,
            notes=(
                "Stub provider; DB-backed verify path lands in Phase 3 "
                "when signature_records is added."
            ),
        )


# ── Provider selection ───────────────────────────────────────────


_provider: ESignProvider | None = None


def get_esign_provider() -> ESignProvider:
    """Return the process-wide eSign provider selected by config.

    Real providers (Aadhaar eSign via NSDL/CDAC, Class 3 DSC via
    emsigner) are added in Phase 12 and wired via
    `EPRL_ESIGN_PROVIDER`. Until then this always returns the stub.
    """
    global _provider
    if _provider is None:
        # Phase 12 will add elif branches here for the real backends.
        # We keep the config value validated by Pydantic Settings, so
        # anything unexpected is caught at import time.
        _provider = StubESignProvider()
    return _provider
