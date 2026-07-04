"""District — a Karnataka district. Small lookup table used by every
tier of the workflow: prisons live in a district, police stations
serve a district, and copy-marking recipients (DC/DM, CJM/CMM, DLSA)
are per-district."""
from sqlalchemy import Boolean, Column, DateTime, Integer, String, func

from database import Base


class District(Base):
    __tablename__ = "districts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    # Short slug used to build usernames + URLs (e.g. "bengaluru_urban").
    code = Column(String(50), nullable=False, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
