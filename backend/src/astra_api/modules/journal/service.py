"""Journal services: sessions (with the start snapshot), observations, tonight's plan, and the
NELM suggestion. Astronomy comes from astra_science; this module only composes it."""

import uuid
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from astra_api.core.errors import ConflictError, DomainError, NotFoundError
from astra_api.integrations.open_meteo import OpenMeteo
from astra_api.modules.catalogue.models import CelestialObject
from astra_api.modules.equipment import service as equipment
from astra_api.modules.equipment.models import Barlow, Camera, Eyepiece, Telescope
from astra_api.modules.journal import schemas as s
from astra_api.modules.journal.models import (
    MEASUREMENTS,
    Blob,
    Observation,
    ObservationMedia,
    ObservingSession,
)
from astra_api.modules.locations.models import Location
from astra_api.modules.locations.service import get_default_location, get_location
from astra_api.modules.sky import service as sky
from astra_api.modules.sky import targets_service
from astra_api.modules.sky.schemas import CloudHour, Interval, TwilightPair
from astra_science import optics
from astra_science.coordinates import Observer, altaz
from astra_science.ephemeris import Ephemeris
from astra_science.timescales import night_window
from astra_science.visibility import (
    current_night,
    dark_window,
    moon_illumination_pct,
    moon_phase,
    twilight,
)

DEFAULT_METHODS = {
    "seeing_antoniadi": "visual_estimate",
    "transparency": "visual_estimate",
    "nelm": "visual_estimate",
    "sqm_mag_arcsec2": "sqm_meter",
}
NELM_MIN_SESSIONS = 3
FUTURE_TOLERANCE = timedelta(minutes=5)  # clock skew between phone and server
NELM_MIN_CHANGE = 0.1


class BadValueError(DomainError):
    status = 422
    type_slug = "unprocessable"


# ----------------------------------------------------------------- helpers


def _location(session: Session, location_id: uuid.UUID | None) -> Location:
    return (
        get_location(session, location_id)
        if location_id is not None
        else get_default_location(session)
    )


def _observer(loc: Location) -> Observer:
    return Observer(lat_deg=loc.lat_deg, lon_deg=loc.lon_deg, elevation_m=loc.elevation_m)


def tonight(eph: Ephemeris, loc: Location, now: datetime) -> date:
    """The observing night at ``now`` (M2 rule: the local evening's date, rolling at sunrise)."""
    return current_night(eph, _observer(loc), now)


def get_session(session: Session, session_id: uuid.UUID) -> ObservingSession:
    obs = session.get(ObservingSession, session_id)
    if obs is None:
        raise NotFoundError(f"session {session_id} not found")
    return obs


def get_observation(session: Session, observation_id: uuid.UUID) -> Observation:
    o = session.get(Observation, observation_id)
    if o is None:
        raise NotFoundError(f"observation {observation_id} not found")
    return o


def _status(o: ObservingSession) -> s.SessionStatus:
    if o.start_utc is None:
        return "planned"
    return "active" if o.end_utc is None else "ended"


def _counts(session: Session, ids: list[uuid.UUID]) -> dict[tuple[uuid.UUID, str], int]:
    rows = session.execute(
        select(Observation.session_id, Observation.status, func.count())
        .where(Observation.session_id.in_(ids))
        .group_by(Observation.session_id, Observation.status)
    )
    return {(sid, st): n for sid, st, n in rows}


def _measured(o: ObservingSession, name: str) -> s.Measured | None:
    value, method = getattr(o, name), getattr(o, f"{name}_method")
    return None if value is None else s.Measured(value=value, method=method)


def session_read(
    session: Session, o: ObservingSession, counts: dict[tuple[uuid.UUID, str], int] | None = None
) -> s.SessionRead:
    counts = counts if counts is not None else _counts(session, [o.id])
    loc = session.get(Location, o.location_id)
    return s.SessionRead(
        id=o.id,
        location_id=o.location_id,
        location_name=loc.name if loc else "",
        night_date=o.night_date,
        status=_status(o),
        start_utc=o.start_utc,
        end_utc=o.end_utc,
        conditions=s.Conditions(**{m: _measured(o, m) for m in MEASUREMENTS}),
        notes=o.notes,
        snapshot=s.SessionSnapshot.model_validate(o.snapshot) if o.snapshot else None,
        planned_count=counts.get((o.id, "planned"), 0),
        logged_count=counts.get((o.id, "logged"), 0),
    )


# ----------------------------------------------------------------- sessions


def list_sessions(session: Session, location_id: uuid.UUID | None) -> list[s.SessionRead]:
    q = select(ObservingSession).order_by(ObservingSession.night_date.desc())
    if location_id is not None:
        q = q.where(ObservingSession.location_id == location_id)
    rows = list(session.scalars(q))
    counts = _counts(session, [o.id for o in rows])
    return [session_read(session, o, counts) for o in rows]


def create_session(
    session: Session, eph: Ephemeris | None, body: s.SessionCreate, now: datetime
) -> ObservingSession:
    loc = _location(session, body.location_id)
    night = body.night_date or tonight(sky.require_ephemeris(eph), loc, now)
    o = ObservingSession(location_id=loc.id, night_date=night)
    session.add(o)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(f"{loc.name} already has a session for the night of {night}") from exc
    return o


def update_session(session: Session, o: ObservingSession, body: s.SessionUpdate) -> None:
    data = body.model_dump(exclude_unset=True)
    if "notes" in data:
        if data["notes"] is None:
            raise BadValueError("notes cannot be null; send an empty string")
        o.notes = data["notes"]
    for m in MEASUREMENTS:
        key = f"{m}_method"
        value = data[m] if m in data else getattr(o, m)
        method = data.get(key) or (getattr(o, key) if m not in data else None)
        if value is None:
            if data.get(key):
                raise BadValueError(f"{key} given but {m} has no value")
            method = None
        else:
            method = method or getattr(o, key) or DEFAULT_METHODS[m]
        setattr(o, m, value)
        setattr(o, key, method)


NO_FORECAST_AFTER = "logged after the night; no forecast archived"


def take_snapshot(
    eph: Ephemeris,
    meteo: OpenMeteo,
    loc: Location,
    night: date,
    at: datetime,
    now: datetime,
) -> s.SessionSnapshot:
    """Sun and Moon at ``at`` (topocentric apparent, standard refraction), the night's
    twilight and darkness, and, while the night is not over at ``now``, the cloud forecast as
    it stood (Open-Meteo, data_class derived with model and run time). After the night's
    sunrise (or window end) the forecast is absent: forecasts are not archived. Every part
    comes from functions validated elsewhere: coordinates.altaz,
    visibility.moon_illumination_pct / twilight / dark_window; for a given night and ``at``
    the sky part is deterministic."""
    obs = _observer(loc)
    refr = sky.refraction_model("standard")
    window = night_window(obs.lon_deg, night)
    tw = twilight(eph, obs, window)
    dark = dark_window(eph, obs, window)
    after = now >= (tw.sunrise_utc or window[1])
    lo = (tw.sunset_utc or window[0]) - timedelta(hours=1)
    hi = (tw.sunrise_utc or window[1]) + timedelta(hours=1)
    forecast_part: s.ForecastSnapshot | None = None
    if not after:
        forecast = meteo.forecast(obs.lat_deg, obs.lon_deg)
        forecast_part = s.ForecastSnapshot(
            summary=targets_service.weather_summary(forecast, tuple(dark)),
            hours=[CloudHour(**vars(h)) for h in forecast.between(lo, hi)],
        )

    def pair(name: str) -> TwilightPair:
        return TwilightPair(dusk_utc=tw.dusk_utc[name], dawn_utc=tw.dawn_utc[name])

    return s.SessionSnapshot(
        taken_at_utc=at,
        computed_at_utc=now,
        after_the_night=after,
        location={"lat_deg": obs.lat_deg, "lon_deg": obs.lon_deg, "elevation_m": obs.elevation_m},
        ephemeris=eph.name,
        frame=(
            "Sun/Moon altitude: topocentric apparent, refraction "
            f"{sky.describe_refraction(refr)}; Moon illumination geocentric and topocentric; "
            "twilight -6/-12/-18 deg, sunrise/sunset -0.8333 deg"
        ),
        software=sky._software(),
        sun=s.SunSnapshot(alt_deg=altaz(eph, "sun", at, obs, refr).alt_deg),
        moon=s.MoonSnapshot(
            alt_deg=altaz(eph, "moon", at, obs, refr).alt_deg,
            illumination_geocentric_pct=moon_illumination_pct(eph, at),
            illumination_topocentric_pct=moon_illumination_pct(eph, at, obs),
            phase_name=moon_phase(eph, at).phase_name,
        ),
        twilight=s.TwilightSnapshot(
            sunset_utc=tw.sunset_utc,
            sunrise_utc=tw.sunrise_utc,
            civil=pair("civil"),
            nautical=pair("nautical"),
            astronomical=pair("astronomical"),
            dark_window=[Interval(start_utc=a, end_utc=b) for a, b in dark],
        ),
        forecast=forecast_part,
        forecast_absent_reason=NO_FORECAST_AFTER if after else None,
    )


def _session_time(
    session: Session, o: ObservingSession, at: datetime | None, now: datetime
) -> datetime:
    """``at`` (or now) checked to lie in the session's night and not in the future."""
    loc = get_location(session, o.location_id)
    start, end = night_window(loc.lon_deg, o.night_date)
    when = at or now
    if when > now + FUTURE_TOLERANCE:
        raise BadValueError(f"{when.isoformat()} is in the future")
    if not start <= when < end:
        msg = f"{when.isoformat()} is not in the night of {o.night_date}"
        if at is None:  # pressed "start now" on another night's session
            raise ConflictError(f"{msg}: give the time the session started")
        raise BadValueError(f"{msg} ({start.isoformat()} to {end.isoformat()})")
    return when


def start_session(
    session: Session,
    eph: Ephemeris | None,
    meteo: OpenMeteo,
    o: ObservingSession,
    at: datetime | None,
    now: datetime,
) -> None:
    if o.start_utc is not None:
        raise ConflictError("this session has already started")
    when = _session_time(session, o, at, now)
    loc = get_location(session, o.location_id)
    snap = take_snapshot(sky.require_ephemeris(eph), meteo, loc, o.night_date, when, now)
    o.snapshot = s.dump(snap)
    o.start_utc = when


def end_session(session: Session, o: ObservingSession, at: datetime | None, now: datetime) -> None:
    if o.start_utc is None:
        raise ConflictError("this session has not started")
    if o.end_utc is not None:
        raise ConflictError("this session has already ended")
    when = _session_time(session, o, at, now)
    if when < o.start_utc:
        raise BadValueError("a session cannot end before it started")
    o.end_utc = when


# ----------------------------------------------------------------- observations


def _optics(session: Session, o: Observation) -> None:
    """Freeze the derived optics of the observation's equipment, with their inputs."""
    o.magnification, o.optics = None, None
    if o.telescope_id is None:
        return
    t = equipment.get(session, Telescope, o.telescope_id)
    read: s.OpticsRead | None = None
    if o.eyepiece_id is not None:
        e = equipment.get(session, Eyepiece, o.eyepiece_id)
        b = equipment.get(session, Barlow, o.barlow_id) if o.barlow_id else None
        factor = b.factor if b else 1.0
        v = optics.visual_setup(
            t.aperture_mm, t.focal_length_mm, e.focal_length_mm, e.afov_deg, factor
        )
        read = s.OpticsRead(
            label=f"{t.name} + {e.name}" + (f" + {b.name}" if b else ""),
            method="astra_science.optics.visual_setup",
            inputs={
                "aperture_mm": t.aperture_mm,
                "telescope_focal_mm": t.focal_length_mm,
                "eyepiece_focal_mm": e.focal_length_mm,
                "afov_deg": e.afov_deg,
                "barlow": factor,
            },
            magnification=v.magnification,
            true_fov_deg=v.true_fov_deg,
            exit_pupil_mm=v.exit_pupil_mm,
            warnings=list(v.warnings),
        )
        o.magnification = v.magnification
    elif o.camera_id is not None:
        c = equipment.get(session, Camera, o.camera_id)
        f = t.focal_length_mm
        read = s.OpticsRead(
            label=f"{t.name} + {c.name}",
            method="astra_science.optics.image_scale_arcsec_per_px / sensor_fov_deg",
            inputs={
                "focal_mm": f,
                "pixel_um": c.pixel_um,
                "width_px": c.width_px,
                "height_px": c.height_px,
            },
            image_scale_arcsec_per_px=optics.image_scale_arcsec_per_px(c.pixel_um, f),
            fov_width_deg=optics.sensor_fov_deg(c.width_px, c.pixel_um, f),
            fov_height_deg=optics.sensor_fov_deg(c.height_px, c.pixel_um, f),
        )
    else:
        read = s.OpticsRead(label=t.name, method="profile", inputs={"aperture_mm": t.aperture_mm})
    o.optics = s.dump(read)


def _check_time(session: Session, o: Observation, now: datetime) -> None:
    if o.observed_at_utc is None:
        return
    if o.observed_at_utc > now + FUTURE_TOLERANCE:
        raise BadValueError(f"observed_at_utc {o.observed_at_utc.isoformat()} is in the future")
    night = get_session(session, o.session_id)
    loc = get_location(session, night.location_id)
    start, end = night_window(loc.lon_deg, night.night_date)
    if not start <= o.observed_at_utc < end:
        raise BadValueError(
            f"observed_at_utc {o.observed_at_utc.isoformat()} is outside the night of "
            f"{night.night_date} ({start.isoformat()} to {end.isoformat()})"
        )


def _apply(session: Session, o: Observation, data: dict[str, Any], now: datetime) -> None:
    for key in ("description", "conclusions", "status", "kind"):
        if key in data and data[key] is None:
            raise BadValueError(f"{key} cannot be null")
    for key, value in data.items():
        setattr(o, key, value)
    if o.status == "logged" and o.observed_at_utc is None:
        o.observed_at_utc = now
    _check_time(session, o, now)
    _optics(session, o)


def create_observation(session: Session, body: s.ObservationCreate, now: datetime) -> Observation:
    get_session(session, body.session_id)
    if body.object_id is not None and session.get(CelestialObject, body.object_id) is None:
        raise NotFoundError(f"object {body.object_id} not found")
    o = Observation(session_id=body.session_id, object_id=body.object_id, body=body.body)
    _apply(session, o, body.model_dump(exclude={"session_id", "object_id", "body"}), now)
    session.add(o)
    session.flush()
    return o


def update_observation(
    session: Session, o: Observation, body: s.ObservationUpdate, now: datetime
) -> None:
    _apply(session, o, body.model_dump(exclude_unset=True), now)


def _target(session: Session, o: Observation) -> s.TargetRead:
    if o.body is not None:
        kind = "planet" if o.body not in ("sun", "moon") else o.body
        return s.TargetRead(object_id=None, body=o.body, name=o.body.title(), obj_type=kind)
    obj = session.get(CelestialObject, o.object_id)
    return s.TargetRead(
        object_id=o.object_id,
        body=None,
        name=obj.primary_name if obj else str(o.object_id),
        obj_type=obj.object_type if obj else None,
    )


def blob_url(sha256: str) -> str:
    return f"/api/v1/blobs/{sha256}"


def _media(session: Session, o: Observation) -> list[s.MediaRead]:
    rows = session.execute(
        select(ObservationMedia, Blob)
        .join(Blob, Blob.sha256 == ObservationMedia.blob_sha256)
        .where(ObservationMedia.observation_id == o.id)
        .order_by(ObservationMedia.created_at, ObservationMedia.role.desc())
    )
    return [
        s.MediaRead(
            id=m.id,
            role=m.role,
            caption=m.caption,
            blob=s.BlobRead(
                sha256=b.sha256,
                size_bytes=b.size_bytes,
                mime=b.mime,
                original_filename=b.original_filename,
                display_only=b.display_only,
                derived_from_sha256=b.derived_from_sha256,
                url=blob_url(b.sha256),
            ),
        )
        for m, b in rows
    ]


def observation_read(session: Session, o: Observation) -> s.ObservationRead:
    night = get_session(session, o.session_id)
    loc = session.get(Location, night.location_id)
    return s.ObservationRead(
        id=o.id,
        session_id=o.session_id,
        night_date=night.night_date,
        location_name=loc.name if loc else "",
        target=_target(session, o),
        status=o.status,
        kind=o.kind,
        observed_at_utc=o.observed_at_utc,
        telescope_id=o.telescope_id,
        eyepiece_id=o.eyepiece_id,
        barlow_id=o.barlow_id,
        camera_id=o.camera_id,
        filter_id=o.filter_id,
        optics=s.OpticsRead.model_validate(o.optics) if o.optics else None,
        description=o.description,
        conclusions=o.conclusions,
        media=_media(session, o),
        created_at=o.created_at,
    )


def session_detail(session: Session, o: ObservingSession) -> s.SessionDetail:
    rows = session.scalars(
        select(Observation)
        .where(Observation.session_id == o.id)
        .order_by(Observation.observed_at_utc.nulls_last(), Observation.created_at)
    )
    return s.SessionDetail(
        **session_read(session, o).model_dump(),
        observations=[observation_read(session, x) for x in rows],
    )


# ----------------------------------------------------------------- plan and NELM


def add_to_plan(
    session: Session, eph: Ephemeris | None, body: s.PlanRequest, now: datetime
) -> tuple[Observation, bool]:
    """Tonight's session at the location (created if needed) gets a planned observation of the
    target; returns (observation, created). Planning the same target twice is a no-op."""
    loc = _location(session, body.location_id)
    night = tonight(sky.require_ephemeris(eph), loc, now)
    night_session = session.scalar(
        select(ObservingSession).where(
            ObservingSession.location_id == loc.id, ObservingSession.night_date == night
        )
    )
    if night_session is None:
        night_session = create_session(
            session, eph, s.SessionCreate(location_id=loc.id, night_date=night), now
        )
    existing = session.scalar(
        select(Observation).where(
            Observation.session_id == night_session.id,
            Observation.object_id.is_(None)
            if body.object_id is None
            else Observation.object_id == body.object_id,
            Observation.body.is_(None) if body.body is None else Observation.body == body.body,
        )
    )
    if existing is not None:
        return existing, False
    create = s.ObservationCreate(
        session_id=night_session.id, object_id=body.object_id, body=body.body
    )
    return create_observation(session, create, now), True


def nelm_suggestion(session: Session, location_id: uuid.UUID) -> s.NelmSuggestion:
    """Median of the NELM values recorded in this location's sessions. Suggested (never
    applied) once at least 3 sessions have one and it differs from the location's NELM."""
    loc = get_location(session, location_id)
    values: list[float] = [
        v
        for v in session.scalars(
            select(ObservingSession.nelm).where(
                ObservingSession.location_id == loc.id, ObservingSession.nelm.is_not(None)
            )
        )
        if v is not None
    ]
    med = median(values) if values else None
    suggest = (
        len(values) >= NELM_MIN_SESSIONS
        and med is not None
        and (loc.nelm is None or abs(med - loc.nelm) >= NELM_MIN_CHANGE)
    )
    return s.NelmSuggestion(
        location_id=loc.id,
        current_nelm=loc.nelm,
        sessions_with_nelm=len(values),
        median_nelm=med,
        suggest=suggest,
        min_sessions=NELM_MIN_SESSIONS,
    )


def utc_now() -> datetime:
    return datetime.now(UTC)
