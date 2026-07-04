"""JWT + password hashing.

Two token flavours (staff / applicant) share the HS256 secret but
carry different TTLs. The `portal` claim is verified by the auth
dependency in api/deps.py so a leaked applicant token can never
call a staff endpoint (and vice versa).
"""
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from jose import jwt, JWTError
from passlib.context import CryptContext

from config import settings


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

Portal = Literal["applicant", "staff"]


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(
    *,
    user_id: int,
    role: str,
    portal: Portal,
    extra: Optional[dict] = None,
) -> str:
    """Build a JWT for the given user + portal.

    Staff tokens live longer (8h default); applicant tokens are
    intentionally short-lived (2h) because the public portal is a
    larger attack surface.
    """
    ttl_minutes = (
        settings.STAFF_JWT_EXPIRE_MINUTES
        if portal == "staff"
        else settings.APPLICANT_JWT_EXPIRE_MINUTES
    )
    now = datetime.now(tz=timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "portal": portal,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl_minutes)).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode + verify expiry. Raises JWTError on any problem."""
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
