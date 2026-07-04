"""User model — one row per person who can log in.

Roles (see SPEC.md §Users & Roles for details):
  Applicant (public portal):  applicant
  Prison staff:               case_worker, jailor, asp, superintendent, chief_superintendent
  HQ staff:                   hq_case_worker, office_superintendent, hq_asp, aig, dg_pcs
  Police staff:               commissioner_sp, sho
  Copy-marking recipients:    dc_dm, cjm_cmm, dlsa
  System:                     super_admin
"""
from sqlalchemy import Boolean, Column, DateTime, Integer, String, func

from database import Base


VALID_ROLES = {
    # applicant portal
    "applicant",
    # prison staff
    "case_worker", "jailor", "asp", "superintendent", "chief_superintendent",
    # HQ staff
    "hq_case_worker", "office_superintendent", "hq_asp", "aig", "dg_pcs",
    # police staff
    "commissioner_sp", "sho",
    # copy-marking recipients (they log in read-only)
    "dc_dm", "cjm_cmm", "dlsa",
    # system
    "super_admin",
}


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(80), nullable=False, unique=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=True)
    email = Column(String(200), nullable=True, unique=True)
    mobile = Column(String(20), nullable=True)

    # See VALID_ROLES above. Not an ENUM to keep migrations cheap when
    # roles are added; validated at the API layer.
    role = Column(String(40), nullable=False)

    # Prison-side scoping (nullable — applicants + HQ + super_admin
    # don't belong to a prison).
    prison_id = Column(Integer, nullable=True)
    # Police-side scoping (nullable — only SHO / COP need it).
    ps_id = Column(Integer, nullable=True)
    # District — used by COP and copy-marking recipients.
    district_id = Column(Integer, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)
    must_change_password = Column(Boolean, default=True, nullable=False, server_default="1")

    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
