"""Import every module's ORM models so `Base.metadata` is complete (used by Alembic)."""

from astra_api.modules.locations.models import Location
from astra_api.modules.settings.models import AppSetting

__all__ = ["AppSetting", "Location"]
