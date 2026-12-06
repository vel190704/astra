"""Solar System bodies available in DE440s, by display name.

DE440s contains planet centres only for Mercury (199) and Venus (299), plus the Moon (301)
and Earth (399). For Mars to Neptune it holds only the system barycentres (NAIF 4-8), so
those are what we use. The offset from the planet's centre is under 0.05 arcsec for
Jupiter (largest) and negligible for observing (docs/science/sources.md).
"""

SUN = "sun"
MOON = "moon"
# Display name -> DE440s kernel key, in order from the Sun.
PLANETS: dict[str, str] = {
    "mercury": "mercury",
    "venus": "venus",
    "mars": "mars barycenter",
    "jupiter": "jupiter barycenter",
    "saturn": "saturn barycenter",
    "uranus": "uranus barycenter",
    "neptune": "neptune barycenter",
}
INNER_PLANETS = ("mercury", "venus")
OUTER_PLANETS = ("mars", "jupiter", "saturn", "uranus", "neptune")
KERNEL_KEYS: dict[str, str] = {SUN: "sun", MOON: "moon", **PLANETS}


def kernel_key(name: str) -> str:
    """DE440s key for a display name (``"jupiter"`` -> ``"jupiter barycenter"``)."""
    try:
        return KERNEL_KEYS[name]
    except KeyError:
        raise ValueError(f"unknown body {name!r}; known: {', '.join(KERNEL_KEYS)}") from None
