"""Visual and imaging optics from equipment profiles (PLAN.md, Observation Journal).

Standard first-order relations (e.g. Sidgwick, *Amateur Astronomer's Handbook*; any
telescope optics primer):

- magnification M = F_telescope * barlow / F_eyepiece
- true field of view TFOV = AFOV / M  (the "apparent field" approximation; a field-stop
  measurement is more exact, but eyepiece makers quote AFOV)
- exit pupil = D / M  (mm)
- maximum useful magnification ~ 2 x D (mm); minimum useful ~ D / 7 mm (exit pupil equal
  to a dark-adapted pupil). Both are rules of thumb that PLAN.md asks to warn about, not
  hard limits.
- limiting magnitude m_lim = NELM + 5 log10(D / 7 mm): light grasp relative to the eye
  (PLAN.md: "a starting estimate ... treat it as rough").
- focal ratio N = F / D
- image scale (arcsec/pixel) = 206264.806 * pixel_um * 1e-3 / F_mm
- sensor field of view = 2 atan(size / 2F) per axis.

All lengths in mm except pixel size (um); angles in degrees unless stated.
"""

import math
from dataclasses import dataclass

ARCSEC_PER_RAD = 180.0 * 3600.0 / math.pi  # 206264.806...
PUPIL_MM = 7.0  # dark-adapted pupil used by the rules below (PLAN.md)
MAX_USEFUL_PER_MM = 2.0  # x per mm of aperture (PLAN.md: "about 2xD(mm)")
MIN_EXIT_PUPIL_MM = 0.5  # below this the image is too dim to be useful (rule of thumb)


def _positive(**values: float) -> None:
    for name, v in values.items():
        if not v > 0:
            raise ValueError(f"{name} must be positive, got {v}")


def magnification(
    telescope_focal_mm: float, eyepiece_focal_mm: float, barlow: float = 1.0
) -> float:
    _positive(
        telescope_focal_mm=telescope_focal_mm, eyepiece_focal_mm=eyepiece_focal_mm, barlow=barlow
    )
    return telescope_focal_mm * barlow / eyepiece_focal_mm


def true_fov_deg(apparent_fov_deg: float, mag: float) -> float:
    _positive(apparent_fov_deg=apparent_fov_deg, mag=mag)
    return apparent_fov_deg / mag


def exit_pupil_mm(aperture_mm: float, mag: float) -> float:
    _positive(aperture_mm=aperture_mm, mag=mag)
    return aperture_mm / mag


def max_useful_magnification(aperture_mm: float) -> float:
    _positive(aperture_mm=aperture_mm)
    return MAX_USEFUL_PER_MM * aperture_mm


def min_useful_magnification(aperture_mm: float, pupil_mm: float = PUPIL_MM) -> float:
    _positive(aperture_mm=aperture_mm, pupil_mm=pupil_mm)
    return aperture_mm / pupil_mm


def limiting_magnitude(nelm: float, aperture_mm: float, pupil_mm: float = PUPIL_MM) -> float:
    """m_lim = NELM + 5 log10(D / pupil); apertures below the pupil give NELM (PLAN.md)."""
    _positive(aperture_mm=aperture_mm, pupil_mm=pupil_mm)
    return nelm + 5.0 * math.log10(max(aperture_mm, pupil_mm) / pupil_mm)


def focal_ratio(focal_mm: float, aperture_mm: float) -> float:
    _positive(focal_mm=focal_mm, aperture_mm=aperture_mm)
    return focal_mm / aperture_mm


def image_scale_arcsec_per_px(pixel_um: float, focal_mm: float) -> float:
    _positive(pixel_um=pixel_um, focal_mm=focal_mm)
    return ARCSEC_PER_RAD * pixel_um * 1e-3 / focal_mm


def sensor_fov_deg(pixels: int, pixel_um: float, focal_mm: float) -> float:
    """Field of view along one sensor axis."""
    _positive(pixels=pixels, pixel_um=pixel_um, focal_mm=focal_mm)
    size_mm = pixels * pixel_um * 1e-3
    return math.degrees(2.0 * math.atan(size_mm / (2.0 * focal_mm)))


@dataclass(frozen=True)
class VisualSetup:
    """A telescope + eyepiece (+ Barlow) combination with its derived optics."""

    magnification: float
    true_fov_deg: float
    exit_pupil_mm: float
    focal_ratio: float
    max_useful_magnification: float
    min_useful_magnification: float
    warnings: tuple[str, ...]


def visual_setup(
    aperture_mm: float,
    telescope_focal_mm: float,
    eyepiece_focal_mm: float,
    apparent_fov_deg: float,
    barlow: float = 1.0,
) -> VisualSetup:
    m = magnification(telescope_focal_mm, eyepiece_focal_mm, barlow)
    pupil = exit_pupil_mm(aperture_mm, m)
    mmax = max_useful_magnification(aperture_mm)
    mmin = min_useful_magnification(aperture_mm)
    warnings = []
    if m > mmax:
        warnings.append(f"{m:.0f}x is above the ~{mmax:.0f}x useful maximum for {aperture_mm:g} mm")
    if pupil > PUPIL_MM:
        warnings.append(
            f"exit pupil {pupil:.1f} mm is larger than a {PUPIL_MM:g} mm eye pupil: light is wasted"
        )
    if pupil < MIN_EXIT_PUPIL_MM:
        warnings.append(f"exit pupil {pupil:.2f} mm: the image will be very dim")
    return VisualSetup(
        magnification=m,
        true_fov_deg=true_fov_deg(apparent_fov_deg, m),
        exit_pupil_mm=pupil,
        focal_ratio=focal_ratio(telescope_focal_mm * barlow, aperture_mm),
        max_useful_magnification=mmax,
        min_useful_magnification=mmin,
        warnings=tuple(warnings),
    )
