"""Import every model here so Base.metadata knows about all tables.

Never remove entries; use `Base.metadata.create_all` in seed.py to
create all tables in one go for dev, or Alembic from Phase 1.
"""
from models.user import User

__all__ = ["User"]
