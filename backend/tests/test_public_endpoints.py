"""Public master-data endpoints — dropdown data for login forms.

Same in-memory sqlite fixture as test_applicant_signup so we can
insert a couple of Districts / Prisons / Users and validate the
dropdown shapes.
"""
import os

os.environ.setdefault("EPRL_JWT_SECRET", "test-secret-" + "x" * 40)
os.environ.setdefault("EPRL_DB_PASSWORD", "test")

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.fixture
async def app_with_seeded_sqlite(tmp_path):
    from auth.security import hash_password
    from database import Base
    import models  # noqa: F401
    from models.district import District
    from models.prison import Prison
    from models.user import User

    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        d = District(name="Bengaluru Urban", code="bengaluru_urban", is_active=True)
        session.add(d)
        await session.flush()
        p = Prison(name="Central Prison, Bengaluru", code="cp_bengaluru",
                   district_id=d.id, kind="central", is_active=True)
        session.add(p)
        await session.flush()
        session.add(User(
            username="cp_bengaluru_supt",
            hashed_password=hash_password("SuperSecret1234!"),
            full_name="Supt CP Bengaluru",
            role="superintendent",
            prison_id=p.id,
            district_id=d.id,
            is_active=True,
        ))
        session.add(User(
            username="cp_bengaluru_cw",
            hashed_password=hash_password("SuperSecret1234!"),
            full_name="Case Worker CP Bengaluru",
            role="case_worker",
            prison_id=p.id,
            district_id=d.id,
            is_active=True,
        ))
        session.add(User(
            username="dg_pcs",
            hashed_password=hash_password("SuperSecret1234!"),
            full_name="DG PCS",
            role="dg_pcs",
            is_active=True,
        ))
        await session.commit()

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
async def test_staff_districts_public(app_with_seeded_sqlite):
    app = app_with_seeded_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/api/v1/staff/districts/public")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["name"] == "Bengaluru Urban"


@pytest.mark.asyncio
async def test_staff_prisons_cascade(app_with_seeded_sqlite):
    app = app_with_seeded_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        d = (await ac.get("/api/v1/staff/districts/public")).json()[0]
        r = await ac.get(f"/api/v1/staff/prisons/public?district_id={d['id']}")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["name"].startswith("Central Prison")
    assert body[0]["kind"] == "central"


@pytest.mark.asyncio
async def test_users_dropdown_for_prison(app_with_seeded_sqlite):
    """Prison staff appear ordered chief_superintendent → ... → case_worker."""
    app = app_with_seeded_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        d = (await ac.get("/api/v1/staff/districts/public")).json()[0]
        p = (await ac.get(f"/api/v1/staff/prisons/public?district_id={d['id']}")).json()[0]
        r = await ac.get(f"/api/v1/staff/users/public?prison_id={p['id']}")
    assert r.status_code == 200
    usernames = [u["username"] for u in r.json()]
    assert "cp_bengaluru_supt" in usernames
    assert "cp_bengaluru_cw" in usernames
    # supt sorts before case_worker per role ordering
    assert usernames.index("cp_bengaluru_supt") < usernames.index("cp_bengaluru_cw")


@pytest.mark.asyncio
async def test_users_dropdown_for_hq(app_with_seeded_sqlite):
    app = app_with_seeded_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/api/v1/staff/users/public?hq=true")
    assert r.status_code == 200
    usernames = [u["username"] for u in r.json()]
    assert "dg_pcs" in usernames


@pytest.mark.asyncio
async def test_users_dropdown_no_anchor_returns_empty(app_with_seeded_sqlite):
    """Neither prison_id nor ps_id nor hq — returns [] rather than 400."""
    app = app_with_seeded_sqlite
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/api/v1/staff/users/public")
    assert r.status_code == 200
    assert r.json() == []
