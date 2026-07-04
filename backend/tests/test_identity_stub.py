"""Stub identity verifier — OTP == mobile[-4:] rule."""
import pytest

from services.identity import StubIdentityVerifier, get_identity_verifier


@pytest.mark.asyncio
async def test_stub_otp_flow_happy_path():
    verifier = StubIdentityVerifier()
    session = await verifier.send_otp("9876543210", aadhaar_last_4="1234")
    assert session.mobile == "9876543210"
    assert session.session_id.startswith("stub-idsess-")

    record = await verifier.verify_otp(session=session, otp="3210")
    assert record.mobile == "9876543210"
    assert record.aadhaar_last_4 == "1234"
    assert record.method == "stub"


@pytest.mark.asyncio
async def test_stub_rejects_wrong_otp():
    verifier = StubIdentityVerifier()
    session = await verifier.send_otp("9876543210", aadhaar_last_4=None)
    with pytest.raises(PermissionError, match="OTP mismatch"):
        await verifier.verify_otp(session=session, otp="0000")


@pytest.mark.asyncio
async def test_stub_rejects_short_mobile():
    verifier = StubIdentityVerifier()
    with pytest.raises(ValueError, match="at least 4 digits"):
        await verifier.send_otp("12", aadhaar_last_4=None)


@pytest.mark.asyncio
async def test_stub_rejects_unknown_session():
    verifier = StubIdentityVerifier()
    fake = type(
        "S", (), {"session_id": "stub-idsess-nope", "mobile": "9876543210", "delivery_hint": None}
    )()
    with pytest.raises(ValueError, match="Unknown identity session"):
        await verifier.verify_otp(session=fake, otp="3210")


def test_default_selector_returns_stub():
    verifier = get_identity_verifier()
    assert isinstance(verifier, StubIdentityVerifier)
