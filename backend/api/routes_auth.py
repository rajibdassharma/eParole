"""Auth routes — applicant + staff login and /me.

Phase 0 exposes the shape; the actual user lookup + login flow are
minimal-but-real: they hit the DB, verify bcrypt, mint a JWT with
the right portal claim. Phase 1 will add applicant signup (OTP +
identity facade), staff-user seeding, and the User Management UI.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, CurrentUser
from auth.security import create_token, verify_password
from database import get_db
from models.user import User
from schemas.auth import LoginRequest, LoginResponse, MeResponse


router = APIRouter(prefix="/api/v1")


async def _login(db: AsyncSession, body: LoginRequest, *, portal: str) -> LoginResponse:
    """Shared login flow between applicant + staff endpoints."""
    user = (
        await db.execute(select(User).where(User.username == body.username))
    ).scalar_one_or_none()

    if user is None or not user.is_active or not verify_password(body.password, user.hashed_password):
        # Do NOT leak whether the username exists — same message for
        # every kind of failure. Defence in depth against user
        # enumeration on the public applicant portal.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    # Portal guard: applicant token requests must come from the
    # /apply/login endpoint hitting a role='applicant' user; staff
    # from /staff/login hitting any other role.
    if portal == "applicant" and user.role != "applicant":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not an applicant account.")
    if portal == "staff" and user.role == "applicant":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Applicant accounts cannot log in here.")

    token = create_token(user_id=user.id, role=user.role, portal=portal)
    return LoginResponse(
        token=token,
        role=user.role,
        portal=portal,
        user_id=user.id,
        full_name=user.full_name,
        must_change_password=bool(user.must_change_password),
    )


@router.post("/apply/login", response_model=LoginResponse)
async def apply_login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    return await _login(db, body, portal="applicant")


@router.post("/staff/login", response_model=LoginResponse)
async def staff_login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    return await _login(db, body, portal="staff")


@router.get("/auth/me", response_model=MeResponse)
async def me(
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = (
        await db.execute(select(User).where(User.id == current.user_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return MeResponse(
        id=user.id,
        username=user.username,
        role=user.role,
        portal=current.portal,
        full_name=user.full_name,
        prison_id=user.prison_id,
        ps_id=user.ps_id,
        district_id=user.district_id,
    )
