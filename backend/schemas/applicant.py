"""Applicant signup + login. Signup is a two-step flow — send OTP
then verify OTP — routed through the identity verifier facade so
stub / real UIDAI provider swap is transparent to the frontend."""
from pydantic import BaseModel, Field


class SignupSendOtpRequest(BaseModel):
    mobile: str = Field(min_length=10, max_length=15)
    # Optional at facade layer; the real Aadhaar OTP flow requires it.
    aadhaar_last_4: str | None = Field(default=None, max_length=4)


class SignupSendOtpResponse(BaseModel):
    session_id: str
    # Present on real providers ("OTP sent to +91 ******7890"), None on stub.
    delivery_hint: str | None = None
    # Test-mode banner in the SPA when this is true.
    is_stub: bool


class SignupVerifyOtpRequest(BaseModel):
    session_id: str
    otp: str = Field(min_length=4, max_length=8)
    full_name: str = Field(min_length=2, max_length=150)
    # Applicants pick their own password. Enforced ≥12 chars server-side.
    password: str = Field(min_length=12, max_length=200)


class SignupVerifyOtpResponse(BaseModel):
    token: str
    role: str
    portal: str
    user_id: int
    full_name: str | None
    must_change_password: bool
