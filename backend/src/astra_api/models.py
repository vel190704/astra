"""Import every module's ORM models so `Base.metadata` is complete (used by Alembic)."""

from astra_api.modules.catalogue.models import CatalogueSource, CelestialObject, ObjectAlias
from astra_api.modules.equipment.models import Barlow, Camera, Eyepiece, Filter, Telescope
from astra_api.modules.journal.models import Blob, Observation, ObservationMedia, ObservingSession
from astra_api.modules.locations.models import Location
from astra_api.modules.settings.models import AppSetting

__all__ = [
    "AppSetting",
    "Barlow",
    "Blob",
    "Camera",
    "CatalogueSource",
    "CelestialObject",
    "Eyepiece",
    "Filter",
    "Location",
    "ObjectAlias",
    "Observation",
    "ObservationMedia",
    "ObservingSession",
    "Telescope",
]
