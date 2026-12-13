"""Optics: exact hand-calculated cases (PLAN.md: "Optics formulas | Hand-calculated | Exact").

Reference setup: 150 mm f/8 (F = 1200 mm) with a 25 mm, 52 deg eyepiece.
  M = 1200 / 25 = 48x; with a 2x Barlow 96x
  TFOV = 52 / 48 = 1.08333 deg
  exit pupil = 150 / 48 = 3.125 mm
  max useful = 2 x 150 = 300x; min useful = 150 / 7 = 21.428571x
  m_lim (NELM 5) = 5 + 5 log10(150 / 7) = 11.654966
Camera: 3.76 um pixels, 6248 px across, at F = 1000 mm:
  scale = 206264.806 x 3.76e-3 / 1000 = 0.775556 arcsec/px
  width = 23.49248 mm -> FOV = 2 atan(23.49248 / 2000) = 1.345958 deg
"""

import pytest

from astra_science import optics
from astra_science.targets import DEFAULT_CONSTANTS, limiting_magnitude


def test_visual_relations() -> None:
    assert optics.magnification(1200, 25) == 48.0
    assert optics.magnification(1200, 25, barlow=2) == 96.0
    assert optics.true_fov_deg(52, 48) == pytest.approx(1.0833333333333333, abs=1e-12)
    assert optics.exit_pupil_mm(150, 48) == 3.125
    assert optics.max_useful_magnification(150) == 300.0
    assert optics.min_useful_magnification(150) == pytest.approx(21.428571428571427, abs=1e-12)
    assert optics.focal_ratio(1200, 150) == 8.0


def test_limiting_magnitude() -> None:
    assert optics.limiting_magnitude(5.0, 150) == pytest.approx(11.654966095207122, abs=1e-12)
    assert optics.limiting_magnitude(5.0, 7) == 5.0
    assert optics.limiting_magnitude(5.0, 3) == 5.0  # below the pupil: no gain
    # targets.py uses the same formula (moved here in M4a).
    assert limiting_magnitude(5.0, 150, DEFAULT_CONSTANTS) == optics.limiting_magnitude(5.0, 150)


def test_camera_relations() -> None:
    assert pytest.approx(206264.80624709636, abs=1e-9) == optics.ARCSEC_PER_RAD
    assert optics.image_scale_arcsec_per_px(3.76, 1000) == pytest.approx(
        0.7755556714890823, abs=1e-12
    )
    assert optics.sensor_fov_deg(6248, 3.76, 1000) == pytest.approx(1.3459580540982432, abs=1e-12)


def test_visual_setup_and_warnings() -> None:
    ok = optics.visual_setup(150, 1200, 25, 52)
    assert ok.magnification == 48.0
    assert ok.true_fov_deg == pytest.approx(1.0833333333333333)
    assert ok.exit_pupil_mm == 3.125
    assert ok.focal_ratio == 8.0
    assert ok.warnings == ()
    high = optics.visual_setup(150, 1200, 3, 52, barlow=2)  # 800x, exit pupil 0.1875 mm
    assert high.magnification == 800.0
    assert any("useful maximum" in w for w in high.warnings)
    assert any("very dim" in w for w in high.warnings)
    wide = optics.visual_setup(150, 600, 40, 68)  # 15x, exit pupil 10 mm
    assert any("light is wasted" in w for w in wide.warnings)


@pytest.mark.parametrize(
    ("fn", "args"),
    [
        (optics.magnification, (1200, 0)),
        (optics.exit_pupil_mm, (-1, 48)),
        (optics.sensor_fov_deg, (0, 3.76, 1000)),
        (optics.limiting_magnitude, (5.0, 0)),
    ],
)
def test_rejects_non_positive(fn: object, args: tuple[float, ...]) -> None:
    with pytest.raises(ValueError, match="must be positive"):
        fn(*args)  # type: ignore[operator]
