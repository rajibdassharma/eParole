"""PoliceStation — where the SHO does ground verification.

For MVP one PS per district (jurisdiction rollup). Real deployment
expands via User Management → super_admin.
"""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func

from database import Base


class PoliceStation(Base):
    __tablename__ = "police_stations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    # Short slug for username scaffolding.
    code = Column(String(50), nullable=False, unique=True)
    district_id = Column(Integer, ForeignKey("districts.id"), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
