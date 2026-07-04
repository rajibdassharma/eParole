"""Auth dependencies.

Enforces two invariants:
  1. Every authenticated request carries a valid, unexpired JWT.
  2. The token's `portal` claim matches the route family it's being
     used against — an applicant token cannot call `/api/v1/staff/*`
     and vice versa. This is the containment wall between the two
     audiences even when the same DB backs both.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from auth.security import decode_token


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    user_id: int
    role: str
    portal: str


def _extract_user(credentials: HTTPAuthorizationCredentials | None) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    try:
        return CurrentUser(
            user_id=int(payload["sub"]),
            role=payload["role"],
            portal=payload["portal"],
        )
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    return _extract_user(credentials)


def require_portal(expected: str):
    """Dependency factory — reject tokens minted for a different portal."""
    def dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.portal != expected:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This endpoint is for the {expected} portal only.",
            )
        return user
    return dep


def require_role(*roles: str):
    """Dependency factory — reject users whose role isn't in the list."""
    allowed = set(roles)
    def dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' cannot access this endpoint.",
            )
        return user
    return dep
