"""Public schemas — served by /apply/*/public and /staff/*/public.

Deliberately minimal shape. Never leak `is_active`, `created_at`, or
internal IDs beyond what the frontend needs to render a dropdown.
"""
from pydantic import BaseModel


class DistrictPublic(BaseModel):
    id: int
    name: str


class PrisonPublic(BaseModel):
    id: int
    name: str
    kind: str
    district_id: int


class PoliceStationPublic(BaseModel):
    id: int
    name: str
    district_id: int


class UserOptionPublic(BaseModel):
    """One entry in the login-page User ID dropdown. Role is shown
    inline as a badge so the operator knows which entry is theirs.
    Exposing usernames on the login page is acceptable on the KSWAN
    staff portal (same call we made for CyberFraud). The applicant
    portal never surfaces this endpoint."""
    username: str
    role: str
