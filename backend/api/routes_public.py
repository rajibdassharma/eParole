"""Public dropdown / lookup endpoints — no auth required.

Two families:
  /api/v1/apply/districts/public  — for the applicant portal (targets
                                    district picker on signup).
  /api/v1/staff/districts/public  — for the staff portal login form
  /api/v1/staff/prisons/public    — District → Prison cascade
  /api/v1/staff/users/public      — Prison → User ID dropdown

Same design as CyberFraud's public login endpoints. Exposing
usernames on the staff portal is intentional — KSWAN is internal
and the User-ID-dropdown UX is worth the trade-off.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.district import District
from models.police_station import PoliceStation
from models.prison import Prison
from models.user import User
from schemas.master_data import (
    DistrictPublic,
    PoliceStationPublic,
    PrisonPublic,
    UserOptionPublic,
)


router = APIRouter(prefix="/api/v1")


# Applicant portal — one endpoint, the districts list. The signup
# form uses this to pick which prison the applicant's convict is in.
@router.get("/apply/districts/public", response_model=list[DistrictPublic])
async def apply_districts_public(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(District).where(District.is_active == True).order_by(District.name)  # noqa: E712
        )
    ).scalars().all()
    return [DistrictPublic(id=d.id, name=d.name) for d in rows]


@router.get("/apply/prisons/public", response_model=list[PrisonPublic])
async def apply_prisons_public(
    district_id: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Prison)
            .where(Prison.district_id == district_id, Prison.is_active == True)  # noqa: E712
            .order_by(Prison.kind, Prison.name)
        )
    ).scalars().all()
    return [PrisonPublic(id=p.id, name=p.name, kind=p.kind, district_id=p.district_id) for p in rows]


# Staff portal — full District → Prison → User ID chain.
@router.get("/staff/districts/public", response_model=list[DistrictPublic])
async def staff_districts_public(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(District).where(District.is_active == True).order_by(District.name)  # noqa: E712
        )
    ).scalars().all()
    return [DistrictPublic(id=d.id, name=d.name) for d in rows]


@router.get("/staff/prisons/public", response_model=list[PrisonPublic])
async def staff_prisons_public(
    district_id: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Prison)
            .where(Prison.district_id == district_id, Prison.is_active == True)  # noqa: E712
            .order_by(Prison.kind, Prison.name)
        )
    ).scalars().all()
    return [PrisonPublic(id=p.id, name=p.name, kind=p.kind, district_id=p.district_id) for p in rows]


@router.get("/staff/police-stations/public", response_model=list[PoliceStationPublic])
async def staff_police_stations_public(
    district_id: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(PoliceStation)
            .where(PoliceStation.district_id == district_id, PoliceStation.is_active == True)  # noqa: E712
            .order_by(PoliceStation.name)
        )
    ).scalars().all()
    return [PoliceStationPublic(id=p.id, name=p.name, district_id=p.district_id) for p in rows]


# Users-per-prison — the User ID dropdown for prison staff.
_ROLE_ORDER = (
    "(CASE role "
    "WHEN 'super_admin' THEN 0 "
    "WHEN 'chief_superintendent' THEN 1 "
    "WHEN 'superintendent' THEN 2 "
    "WHEN 'asp' THEN 3 "
    "WHEN 'jailor' THEN 4 "
    "WHEN 'case_worker' THEN 5 "
    "ELSE 9 END)"
)


@router.get("/staff/users/public", response_model=list[UserOptionPublic])
async def staff_users_public(
    prison_id: int | None = Query(None, ge=1, description="For prison staff"),
    ps_id: int | None = Query(None, ge=1, description="For police staff (SHO)"),
    hq: bool = Query(False, description="For HQ staff — all state-wide roles"),
    db: AsyncSession = Depends(get_db),
):
    """Return the active user IDs at the selected anchor so the
    login form can render a dropdown. Exactly one of prison_id /
    ps_id / hq=true should be set; if none are, we return [] rather
    than 400 to keep the SPA render simple."""
    from sqlalchemy import text

    if prison_id is not None:
        rows = (
            await db.execute(
                select(User.username, User.role)
                .where(User.prison_id == prison_id, User.is_active == True)  # noqa: E712
                .order_by(text(_ROLE_ORDER), User.username)
            )
        ).all()
        return [UserOptionPublic(username=u, role=r) for u, r in rows]

    if ps_id is not None:
        rows = (
            await db.execute(
                select(User.username, User.role)
                .where(User.ps_id == ps_id, User.is_active == True)  # noqa: E712
                .order_by(User.username)
            )
        ).all()
        return [UserOptionPublic(username=u, role=r) for u, r in rows]

    if hq:
        HQ_ROLES = ("hq_case_worker", "office_superintendent", "hq_asp", "aig", "dg_pcs", "super_admin")
        rows = (
            await db.execute(
                select(User.username, User.role)
                .where(User.role.in_(HQ_ROLES), User.is_active == True)  # noqa: E712
                .order_by(User.role, User.username)
            )
        ).all()
        return [UserOptionPublic(username=u, role=r) for u, r in rows]

    return []
