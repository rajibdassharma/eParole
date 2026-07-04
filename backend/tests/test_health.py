"""Health + features endpoints. Exercises app boot + router mounting."""
import pytest
from httpx import ASGITransport, AsyncClient

from eparole import app


@pytest.mark.asyncio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "service": "eParole"}


@pytest.mark.asyncio
async def test_features_reports_stub_providers():
    """Phase 0 default config runs both facades in stub mode. The
    frontends read this endpoint to decide UX (e.g. show a "test
    mode" banner)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/api/v1/features")
    assert r.status_code == 200
    body = r.json()
    assert body["esign_provider"] == "stub"
    assert body["identity_verifier"] == "stub"
    assert body["prisoner_registry_provider"] == "stub"
    assert body["esign_is_stub"] is True
    assert body["identity_is_stub"] is True
    assert body["prisoner_registry_is_stub"] is True
