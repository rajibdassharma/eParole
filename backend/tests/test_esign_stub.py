"""Stub eSign provider — asserts the facade contract holds so real
providers in Phase 12 can drop in without workflow-code changes."""
import hashlib

import pytest

from services.esign import StubESignProvider, get_esign_provider


@pytest.mark.asyncio
async def test_stub_initiate_returns_ready_session():
    provider = StubESignProvider()
    session = await provider.initiate(
        pdf_bytes=b"pretend this is a release order PDF",
        actor_user_id=42,
        actor_role="dg_pcs",
        purpose="release_order",
    )
    assert session.session_id.startswith("stub-sess-")
    assert session.redirect_url is None
    assert session.ready_to_complete is True


@pytest.mark.asyncio
async def test_stub_complete_produces_signature_record():
    provider = StubESignProvider()
    pdf = b"a signed order"
    expected_hash = hashlib.sha256(pdf).hexdigest()

    session = await provider.initiate(
        pdf_bytes=pdf,
        actor_user_id=7,
        actor_role="dg_pcs",
        purpose="release_order",
    )
    record = await provider.complete(session=session, callback_payload={})

    assert record.document_sha256 == expected_hash
    assert record.signer_user_id == 7
    assert record.signer_role == "dg_pcs"
    assert record.signature_method == "stub"
    assert record.signature_txn_id.startswith("stub-txn-")


@pytest.mark.asyncio
async def test_stub_complete_rejects_unknown_session():
    provider = StubESignProvider()
    fake_session = type(
        "S", (), {"session_id": "stub-sess-does-not-exist"}
    )()
    with pytest.raises(ValueError, match="Unknown eSign session"):
        await provider.complete(session=fake_session, callback_payload={})


@pytest.mark.asyncio
async def test_stub_verify_returns_unknown_before_db_row():
    """Phase 0: verify has no DB to look at yet. It returns a
    well-shaped 'unknown' verdict rather than blowing up."""
    provider = StubESignProvider()
    result = await provider.verify("00000000-0000-0000-0000-000000000000")
    assert result.status == "unknown"
    assert result.method == "stub"


def test_default_selector_returns_stub():
    """Config default is EPRL_ESIGN_PROVIDER=stub."""
    provider = get_esign_provider()
    assert isinstance(provider, StubESignProvider)
