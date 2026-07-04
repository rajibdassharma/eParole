"""Applicant signup — happy path + edge cases via the identity facade.

Uses the stub verifier (default). Exercises the full send-otp →
verify-otp → user-created round-trip against the ASGI app without a
real DB — we intercept get_db with an in-memory session factory.
"""
import os

# Point the DB at an aiosqlite file so we don't need a running MySQL.
os.environ.setdefault("EPRL_JWT_SECRET", "test-secret-" + "x" * 40)
os.environ.setdefault("EPRL_DB_PASSWORD", "test")

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.fixture
async def app_with_sqlite(monkeypatch, tmp_path):
    """Rewire database.get_db to point at a fresh sqlite file so
    signup can persist a User row without MySQL."""
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")

    # Create schema on the sqlite engine.
    from database import Base
    import models  # noqa: F401
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _get_db_override():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    from eparole import app
    from database import get_db
    app.dependency_overrides[get_db] = _get_db_override
    try:
        yield app
    finally:
        app.dependency_overrides.pop(get_db, None)
        await engine.dispose()


@pytest.mark.asyncio
async def test_full_signup_round_trip(app_with_sqlite):
    """send-otp → verify-otp (with mobile[-4:] as OTP) → token issued."""
    app = app_with_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Step 1 — send OTP
        r = await ac.post("/api/v1/apply/signup/send-otp", json={"mobile": "9876543210"})
        assert r.status_code == 200
        session_id = r.json()["session_id"]
        assert r.json()["is_stub"] is True

        # Step 2 — verify OTP with the stub rule (otp == mobile[-4:])
        r = await ac.post(
            "/api/v1/apply/signup/verify-otp",
            json={
                "session_id": session_id,
                "otp": "3210",
                "full_name": "Test Applicant",
                "password": "SuperSecret1234!",
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["role"] == "applicant"
        assert body["portal"] == "applicant"
        assert body["token"]
        assert body["must_change_password"] is False


@pytest.mark.asyncio
async def test_wrong_otp_rejected(app_with_sqlite):
    app = app_with_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.post("/api/v1/apply/signup/send-otp", json={"mobile": "9876543210"})
        session_id = r.json()["session_id"]

        r = await ac.post(
            "/api/v1/apply/signup/verify-otp",
            json={
                "session_id": session_id,
                "otp": "0000",
                "full_name": "Test",
                "password": "SuperSecret1234!",
            },
        )
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_short_password_rejected_by_schema():
    """Under the min length — Pydantic 422 before it even hits the DB."""
    from eparole import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.post(
            "/api/v1/apply/signup/verify-otp",
            json={
                "session_id": "does-not-matter",
                "otp": "3210",
                "full_name": "T",
                "password": "short",
            },
        )
        assert r.status_code == 422


@pytest.mark.asyncio
async def test_duplicate_mobile_conflicts(app_with_sqlite):
    """Second signup for the same mobile returns 409."""
    app = app_with_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        for expected in (200, 409):
            r = await ac.post("/api/v1/apply/signup/send-otp", json={"mobile": "9998887770"})
            session_id = r.json()["session_id"]
            r = await ac.post(
                "/api/v1/apply/signup/verify-otp",
                json={
                    "session_id": session_id,
                    "otp": "7770",
                    "full_name": "Dup",
                    "password": "SuperSecret1234!",
                },
            )
            assert r.status_code == expected, r.text
