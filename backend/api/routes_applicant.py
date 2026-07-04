"""Applicant signup — two-step OTP flow via the identity facade.

Flow (Phase 1):
  POST /apply/signup/send-otp
     → StubIdentityVerifier.send_otp() returns a session_id
  POST /apply/signup/verify-otp
     → StubIdentityVerifier.verify_otp() succeeds when otp == mobile[-4:]
     → creates User row (role='applicant'), returns JWT

Session state is held in the process-wide facade singleton for now
(fine at MVP scale — signup is low-volume + session_id is short-
lived). Phase 11 will move it to Redis for horizontal scale.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import create_token, hash_password
from database import get_db
from models.user import User
from schemas.applicant import (
    SignupSendOtpRequest,
    SignupSendOtpResponse,
    SignupVerifyOtpRequest,
    SignupVerifyOtpResponse,
)
from services.identity import OtpSession, get_identity_verifier


router = APIRouter(prefix="/api/v1/apply/signup")


# The facade caches sessions in memory. We hold a small parallel
# dict here keyed by session_id → OtpSession so `verify-otp` can
# reconstruct the handle without asking the frontend to pass mobile
# back again (which would defeat the point of the session).
_pending_sessions: dict[str, OtpSession] = {}


@router.post("/send-otp", response_model=SignupSendOtpResponse)
async def signup_send_otp(body: SignupSendOtpRequest):
    if not body.mobile.isdigit():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mobile must be digits only.")
    verifier = get_identity_verifier()
    try:
        session = await verifier.send_otp(body.mobile, body.aadhaar_last_4)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    _pending_sessions[session.session_id] = session
    # is_stub flag → SPA shows a "Test mode: OTP is the last 4 of your
    # mobile" banner while the facade is unwired.
    from services.identity import StubIdentityVerifier
    return SignupSendOtpResponse(
        session_id=session.session_id,
        delivery_hint=session.delivery_hint,
        is_stub=isinstance(verifier, StubIdentityVerifier),
    )


@router.post("/verify-otp", response_model=SignupVerifyOtpResponse)
async def signup_verify_otp(body: SignupVerifyOtpRequest, db: AsyncSession = Depends(get_db)):
    session = _pending_sessions.get(body.session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unknown or expired OTP session — please request a fresh OTP.",
        )
    verifier = get_identity_verifier()
    try:
        identity = await verifier.verify_otp(session=session, otp=body.otp)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Username = mobile — applicants never see it (they log in by
    # mobile + password); we just need something unique + stable.
    # Uniqueness collision → "already registered" 409.
    existing = (
        await db.execute(select(User).where(User.username == identity.mobile))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account already exists for this mobile number. Please log in.",
        )

    new_user = User(
        username=identity.mobile,
        hashed_password=hash_password(body.password),
        full_name=body.full_name.strip(),
        mobile=identity.mobile,
        role="applicant",
        is_active=True,
        # Applicants set their own password at signup → no forced change.
        must_change_password=False,
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    # Cleanup: session_id can't be reused.
    _pending_sessions.pop(body.session_id, None)

    token = create_token(user_id=new_user.id, role="applicant", portal="applicant")
    return SignupVerifyOtpResponse(
        token=token,
        role="applicant",
        portal="applicant",
        user_id=new_user.id,
        full_name=new_user.full_name,
        must_change_password=False,
    )
