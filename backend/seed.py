"""Phase 0 seed — creates the DB (if missing), all tables, and one
bootstrap super_admin so the login flow can be exercised end-to-end
before Phase 1 lands the master-data seed.

Usage:  python seed.py
"""
import asyncio
import csv
import secrets
import string
from datetime import datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from auth.security import hash_password
from config import settings
from database import Base, engine, async_session
import models  # noqa: F401 — registers all models on Base.metadata
from models.user import User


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


async def create_database():
    """Create the `eparole` DB if missing, using the same server
    connection but without the DB name in the URL."""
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
    print(f"Database '{settings.DB_NAME}' ready.")


async def seed():
    await create_database()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created.")

    async with async_session() as session:
        existing = (
            await session.execute(text("SELECT COUNT(*) FROM users WHERE role = 'super_admin'"))
        ).scalar_one()
        if existing:
            print(f"super_admin already present ({existing} row(s)); skipping bootstrap.")
            return

        pwd = generate_strong_password()
        session.add(User(
            username="super_admin",
            hashed_password=hash_password(pwd),
            full_name="System Bootstrap Admin",
            role="super_admin",
            is_active=True,
            must_change_password=True,
        ))
        await session.commit()

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        creds_path = Path(__file__).parent / f"seed_credentials_bootstrap_{stamp}.csv"
        with creds_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["username", "password", "role", "must_change_on_first_login"])
            w.writerow(["super_admin", pwd, "super_admin", "yes"])

        print("=" * 70)
        print(f"  Bootstrap super_admin created.")
        print(f"  Credentials → {creds_path}")
        print(f"  DISTRIBUTE SECURELY, then DELETE this file.")
        print(f"  super_admin MUST change password on first login.")
        print("=" * 70)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
