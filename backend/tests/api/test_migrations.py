"""The migrations round-trip and seed Chennai as the single default location."""

from alembic import command
from sqlalchemy import Engine, text

from tests.conftest import alembic_config


def _chennai(engine: Engine) -> list[tuple[object, ...]]:
    with engine.connect() as conn:
        return [
            tuple(r)
            for r in conn.execute(
                text(
                    "SELECT lat_deg, lon_deg, elevation_m, tz, bortle, nelm, is_default "
                    "FROM location WHERE name = 'Chennai'"
                )
            )
        ]


def test_seed_present(db_engine: Engine) -> None:
    assert _chennai(db_engine) == [(13.0827, 80.2707, 6.0, "Asia/Kolkata", None, None, True)]


def test_pg_trgm_enabled(db_engine: Engine) -> None:
    with db_engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM pg_extension WHERE extname='pg_trgm'")) == 1


def test_downgrade_then_upgrade(db_engine: Engine) -> None:
    with db_engine.begin() as conn:
        command.downgrade(alembic_config(conn), "base")
    with db_engine.connect() as conn:
        assert conn.scalar(text("SELECT to_regclass('location')")) is None
    with db_engine.begin() as conn:
        command.upgrade(alembic_config(conn), "head")
    assert len(_chennai(db_engine)) == 1


def test_0006_backfills_measurement_methods(db_engine: Engine) -> None:
    """Values recorded before 0006 get the only method they can have had."""
    with db_engine.begin() as conn:
        command.downgrade(alembic_config(conn), "0005")
        conn.execute(
            text(
                "INSERT INTO observing_session (id, location_id, night_date, seeing_antoniadi, "
                "nelm, sqm_mag_arcsec2) SELECT gen_random_uuid(), id, '2026-11-01', 3, 4.5, 18.7 "
                "FROM location WHERE name = 'Chennai'"
            )
        )
        command.upgrade(alembic_config(conn), "head")
        row = conn.execute(
            text(
                "SELECT seeing_antoniadi_method, transparency_method, nelm_method, "
                "sqm_mag_arcsec2_method FROM observing_session WHERE night_date = '2026-11-01'"
            )
        ).one()
        conn.execute(text("DELETE FROM observing_session WHERE night_date = '2026-11-01'"))
    assert tuple(row) == ("visual_estimate", None, "visual_estimate", "sqm_meter")
