"""Request/response schemas for equipment. Partial updates change only the fields sent."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Positive = Annotated[float, Field(gt=0)]
TelescopeKind = Literal["refractor", "reflector", "catadioptric", "binoculars", "other"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Patch(_Base):
    def changes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class _Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    notes: str
    created_at: datetime
    updated_at: datetime


class TelescopeCreate(_Base):
    name: Name
    kind: TelescopeKind
    aperture_mm: Positive
    focal_length_mm: Positive
    mount: str | None = None
    notes: str = ""


class TelescopeUpdate(_Patch):
    name: Name | None = None
    kind: TelescopeKind | None = None
    aperture_mm: Positive | None = None
    focal_length_mm: Positive | None = None
    mount: str | None = None
    notes: str | None = None


class TelescopeRead(_Read):
    kind: str
    aperture_mm: float
    focal_length_mm: float
    mount: str | None


class EyepieceCreate(_Base):
    name: Name
    focal_length_mm: Positive
    afov_deg: Annotated[float, Field(gt=0, le=120)]
    notes: str = ""


class EyepieceUpdate(_Patch):
    name: Name | None = None
    focal_length_mm: Positive | None = None
    afov_deg: Annotated[float, Field(gt=0, le=120)] | None = None
    notes: str | None = None


class EyepieceRead(_Read):
    focal_length_mm: float
    afov_deg: float


class BarlowCreate(_Base):
    name: Name
    factor: Positive
    notes: str = ""


class BarlowUpdate(_Patch):
    name: Name | None = None
    factor: Positive | None = None
    notes: str | None = None


class BarlowRead(_Read):
    factor: float


class CameraCreate(_Base):
    name: Name
    pixel_um: Positive
    width_px: Annotated[int, Field(gt=0)]
    height_px: Annotated[int, Field(gt=0)]
    notes: str = ""


class CameraUpdate(_Patch):
    name: Name | None = None
    pixel_um: Positive | None = None
    width_px: Annotated[int, Field(gt=0)] | None = None
    height_px: Annotated[int, Field(gt=0)] | None = None
    notes: str | None = None


class CameraRead(_Read):
    pixel_um: float
    width_px: int
    height_px: int


class FilterCreate(_Base):
    name: Name
    band: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    notes: str = ""


class FilterUpdate(_Patch):
    name: Name | None = None
    band: str | None = None
    notes: str | None = None


class FilterRead(_Read):
    band: str


class VisualSetupRead(BaseModel):
    """A telescope + eyepiece (+ Barlow) with its optics, computed by astra_science.optics."""

    data_class: Literal["derived"] = "derived"
    telescope_id: uuid.UUID
    eyepiece_id: uuid.UUID
    barlow_id: uuid.UUID | None
    label: str
    aperture_mm: float
    magnification: float
    true_fov_deg: float
    exit_pupil_mm: float
    focal_ratio: float
    max_useful_magnification: float
    min_useful_magnification: float
    warnings: list[str]


class CameraSetupRead(BaseModel):
    data_class: Literal["derived"] = "derived"
    telescope_id: uuid.UUID
    camera_id: uuid.UUID
    label: str
    image_scale_arcsec_per_px: float
    fov_width_deg: float
    fov_height_deg: float


class SetupsRead(BaseModel):
    visual: list[VisualSetupRead]
    imaging: list[CameraSetupRead]
