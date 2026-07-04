"""Prison — one row per Karnataka State Prison institution.

Types (kind column):
  central     — Central Prison (max security, long-sentence)
  district    — District Prison (medium)
  sub_jail    — Sub Jail (short custody / awaiting trial)
  special     — Special institutions (women, borstal, etc.)

Every prison belongs to exactly one district. Prison staff (Case
Worker, Jailor, ASP, Superintendent, Chief Superintendent) are
anchored to a prison via `users.prison_id`.
"""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func

from database import Base


class Prison(Base):
    __tablename__ = "prisons"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, unique=True)
    # Short slug for username scaffolding (e.g. "cp_bengaluru").
    code = Column(String(50), nullable=False, unique=True)
    district_id = Column(Integer, ForeignKey("districts.id"), nullable=False)
    # 'central' | 'district' | 'sub_jail' | 'special'
    kind = Column(String(20), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
