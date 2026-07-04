"""Import every model here so Base.metadata knows about all tables.

Never remove entries. Alembic autogenerate reads from Base.metadata,
so a model missing here is a model missing from migrations.
"""
from models.district import District
from models.prison import Prison
from models.police_station import PoliceStation
from models.user import User

__all__ = ["District", "Prison", "PoliceStation", "User"]
