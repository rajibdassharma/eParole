"""Phase 1 seed — full master-data + user provisioning.

Behaviour (per memory feedback_preprod_full_reset):
  Pre-prod is DROP-ALL + rebuild. Every re-run gives a deterministic
  clean DB. Once real applications exist we switch to migrations
  (Alembic — set up alongside this seed but not the primary path
  during development).

What lands:
  1. `eparole` DB created if missing.
  2. All tables dropped, then recreated from Base.metadata.
  3. 31 Karnataka districts.
  4. ~27 prisons (9 Central + 18 District).
  5. 1 police station per district (31 total).
  6. Prison staff per prison: case_worker, jailor, asp, superintendent,
     chief_superintendent — usernames like `cp_bengaluru_supt`.
  7. HQ staff: hq_cw, hq_os, hq_asp, aig, dg_pcs.
  8. 1 SHO per PS: `<ps_code>_sho`.
  9. 1 super_admin (username `super_admin`).
 10. Every user gets a UNIQUE 16-char random password. Written to
     `seed_credentials_YYYYMMDD_HHMMSS.csv` for the operator to
     distribute securely then DELETE.

Usage:
    python seed.py               # asks for confirmation before dropping
    python seed.py --fresh       # skips confirmation, drops immediately
"""

import argparse
import asyncio
import csv
import re
import secrets
import string
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from auth.security import hash_password
from config import settings
from database import Base, engine, async_session
import models  # noqa: F401 — registers every model on Base.metadata
from models.district import District
from models.police_station import PoliceStation
from models.prison import Prison
from models.user import User
from seed_data import (
    DISTRICTS,
    HQ_STAFF_USERS,
    POLICE_STATIONS,
    PRISONS,
    PRISON_STAFF_ROLES,
)


_PWD_CHARS_LOWER = string.ascii_lowercase
_PWD_CHARS_UPPER = string.ascii_uppercase
_PWD_CHARS_DIGIT = string.digits
_PWD_CHARS_SYM = "!@#$%^&*-_=+"
_PWD_ALL = _PWD_CHARS_LOWER + _PWD_CHARS_UPPER + _PWD_CHARS_DIGIT + _PWD_CHARS_SYM


def generate_strong_password(length: int = 16) -> str:
    chars = [
        secrets.choice(_PWD_CHARS_LOWER),
        secrets.choice(_PWD_CHARS_UPPER),
        secrets.choice(_PWD_CHARS_DIGIT),
        secrets.choice(_PWD_CHARS_SYM),
    ]
    chars += [secrets.choice(_PWD_ALL) for _ in range(length - 4)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _to_code(name: str) -> str:
    """Slug that mirrors CyberFraud's `_to_code` so operators see
    predictable usernames like `cp_bengaluru`, `dp_tumakuru`."""
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def _prison_code(name: str, kind: str) -> str:
    """`Central Prison, Parappana Agrahara, Bengaluru` → `cp_bengaluru`.
    `District Prison, Tumakuru` → `dp_tumakuru`. Falls back to a
    generic prefix + full slug when the pattern doesn't match."""
    kind_prefix = {"central": "cp", "district": "dp", "sub_jail": "sj", "special": "sp"}.get(kind, "pr")
    # Take everything after the last comma as the town name.
    town = name.rsplit(",", 1)[-1].strip()
    return f"{kind_prefix}_{_to_code(town)}"


async def create_database():
    tmp_url = (
        f"mysql+asyncmy://{settings.DB_USER}:{settings.DB_PASSWORD}"
        f"@{settings.DB_HOST}:{settings.DB_PORT}"
    )
    tmp_engine = create_async_engine(tmp_url)
    async with tmp_engine.begin() as conn:
        await conn.execute(text(
            f"CREATE DATABASE IF NOT EXISTS `{settings.DB_NAME}` "
            f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        ))
    await tmp_engine.dispose()


async def drop_and_recreate_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


async def seed(fresh: bool):
    await create_database()

    # Safety gate — pre-prod full reset is fine, prod would use Alembic.
    if not fresh:
        print(f"[!] About to DROP ALL TABLES in `{settings.DB_NAME}` and reseed.")
        print(f"[!] This is safe for pre-prod but destroys all data.")
        confirm = input("    Type 'yes' to proceed: ").strip().lower()
        if confirm != "yes":
            print("Aborted.")
            sys.exit(1)

    print(f"Dropping + recreating all tables in `{settings.DB_NAME}` ...")
    await drop_and_recreate_tables()

    credentials: list[tuple[str, str, str, str]] = []  # (username, password, role, scope)

    async with async_session() as session:
        # ── 1. Districts ────────────────────────────────────────────
        district_by_name: dict[str, District] = {}
        for name in DISTRICTS:
            d = District(name=name, code=_to_code(name), is_active=True)
            session.add(d)
            district_by_name[name] = d
        await session.flush()
        print(f"  + {len(DISTRICTS)} districts")

        # ── 2. Prisons ──────────────────────────────────────────────
        prisons: list[Prison] = []
        for name, district_name, kind in PRISONS:
            d = district_by_name[district_name]
            p = Prison(
                name=name,
                code=_prison_code(name, kind),
                district_id=d.id,
                kind=kind,
                is_active=True,
            )
            session.add(p)
            prisons.append(p)
        await session.flush()
        print(f"  + {len(prisons)} prisons")

        # ── 3. Police stations ──────────────────────────────────────
        police_stations: list[PoliceStation] = []
        for ps_name, district_name in POLICE_STATIONS:
            d = district_by_name[district_name]
            ps = PoliceStation(
                name=ps_name,
                code=_to_code(ps_name),
                district_id=d.id,
                is_active=True,
            )
            session.add(ps)
            police_stations.append(ps)
        await session.flush()
        print(f"  + {len(police_stations)} police stations")

        # ── 4. Prison staff (5 per prison) ──────────────────────────
        prison_staff_added = 0
        for p in prisons:
            for role, suffix in PRISON_STAFF_ROLES:
                username = f"{p.code}_{suffix}"
                pwd = generate_strong_password()
                session.add(User(
                    username=username,
                    hashed_password=hash_password(pwd),
                    full_name=f"{role.replace('_', ' ').title()} — {p.name}",
                    role=role,
                    prison_id=p.id,
                    district_id=p.district_id,
                    is_active=True,
                    must_change_password=True,
                ))
                credentials.append((username, pwd, role, p.name))
                prison_staff_added += 1
        print(f"  + {prison_staff_added} prison staff users")

        # ── 5. HQ staff (one of each) ───────────────────────────────
        for role, username in HQ_STAFF_USERS:
            pwd = generate_strong_password()
            session.add(User(
                username=username,
                hashed_password=hash_password(pwd),
                full_name=f"{role.replace('_', ' ').title()} — Prisons HQ",
                role=role,
                is_active=True,
                must_change_password=True,
            ))
            credentials.append((username, pwd, role, "HQ"))
        print(f"  + {len(HQ_STAFF_USERS)} HQ users")

        # ── 6. SHO per PS ───────────────────────────────────────────
        for ps in police_stations:
            username = f"{ps.code}_sho"
            pwd = generate_strong_password()
            session.add(User(
                username=username,
                hashed_password=hash_password(pwd),
                full_name=f"SHO — {ps.name}",
                role="sho",
                ps_id=ps.id,
                district_id=ps.district_id,
                is_active=True,
                must_change_password=True,
            ))
            credentials.append((username, pwd, "sho", ps.name))
        print(f"  + {len(police_stations)} SHO users")

        # ── 7. Bootstrap super_admin ────────────────────────────────
        pwd = generate_strong_password()
        session.add(User(
            username="super_admin",
            hashed_password=hash_password(pwd),
            full_name="System Bootstrap Admin",
            role="super_admin",
            is_active=True,
            must_change_password=True,
        ))
        credentials.append(("super_admin", pwd, "super_admin", "System"))

        await session.commit()

    # ── 8. Write the credentials CSV ────────────────────────────────
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    creds_path = Path(__file__).parent / f"seed_credentials_{stamp}.csv"
    with creds_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["username", "password", "role", "scope", "must_change_on_first_login"])
        for row in credentials:
            w.writerow([*row, "yes"])

    print()
    print("=" * 70)
    print(f"  ✓ Seed complete.")
    print(f"    Users written  : {len(credentials)}")
    print(f"    Credentials CSV: {creds_path}")
    print(f"    DISTRIBUTE SECURELY, then DELETE this file.")
    print(f"    Every user MUST change password on first login.")
    print("=" * 70)

    await engine.dispose()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true", help="Skip confirmation and drop-all immediately.")
    args = ap.parse_args()
    asyncio.run(seed(fresh=args.fresh))
