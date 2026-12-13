"""Journal endpoints: /sessions, /observations (+ media and tonight's plan), /blobs. Thin."""

import uuid
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from astra_api.core.db import get_session
from astra_api.core.errors import problem_responses
from astra_api.core.storage import MAX_UPLOAD_BYTES
from astra_api.integrations.open_meteo import OpenMeteo
from astra_api.modules.journal import export, history, media
from astra_api.modules.journal import schemas as s
from astra_api.modules.journal import service as svc

router = APIRouter(tags=["journal"], responses=problem_responses(404, 409, 422, 503))
SessionDep = Annotated[Session, Depends(get_session)]


def _meteo(request: Request) -> OpenMeteo:
    meteo: OpenMeteo = request.app.state.weather
    return meteo


def _root(request: Request) -> Path:
    root: Path = request.app.state.blob_root
    return root


# ----------------------------------------------------------------- sessions


@router.get("/sessions", response_model=list[s.SessionRead], operation_id="listSessions")
def list_sessions(
    session: SessionDep, location_id: Annotated[uuid.UUID | None, Query()] = None
) -> list[s.SessionRead]:
    return svc.list_sessions(session, location_id)


@router.post(
    "/sessions",
    response_model=s.SessionDetail,
    status_code=status.HTTP_201_CREATED,
    operation_id="createSession",
)
def create_session(request: Request, body: s.SessionCreate, session: SessionDep) -> s.SessionDetail:
    o = svc.create_session(session, request.app.state.ephemeris, body, svc.utc_now())
    session.commit()
    return svc.session_detail(session, o)


@router.get(
    "/sessions/nelm-suggestion", response_model=s.NelmSuggestion, operation_id="getNelmSuggestion"
)
def nelm_suggestion(location_id: uuid.UUID, session: SessionDep) -> s.NelmSuggestion:
    return svc.nelm_suggestion(session, location_id)


@router.get("/sessions/{session_id}", response_model=s.SessionDetail, operation_id="getSession")
def get_session_detail(session_id: uuid.UUID, session: SessionDep) -> s.SessionDetail:
    return svc.session_detail(session, svc.get_session(session, session_id))


@router.patch(
    "/sessions/{session_id}", response_model=s.SessionDetail, operation_id="updateSession"
)
def update_session(
    session_id: uuid.UUID, body: s.SessionUpdate, session: SessionDep
) -> s.SessionDetail:
    o = svc.get_session(session, session_id)
    svc.update_session(session, o, body)
    session.commit()
    return svc.session_detail(session, o)


@router.post(
    "/sessions/{session_id}/start", response_model=s.SessionDetail, operation_id="startSession"
)
def start_session(
    session_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    body: s.SessionTime | None = None,
) -> s.SessionDetail:
    """Start a session, now or at a given time in its night: records the start and snapshots
    the Sun, Moon and twilight at that instant, plus the cloud forecast unless the night is
    already over (each part with its data_class)."""
    o = svc.get_session(session, session_id)
    at = body.at_utc if body else None
    svc.start_session(session, request.app.state.ephemeris, _meteo(request), o, at, svc.utc_now())
    session.commit()
    return svc.session_detail(session, o)


@router.post(
    "/sessions/{session_id}/end", response_model=s.SessionDetail, operation_id="endSession"
)
def end_session(
    session_id: uuid.UUID, session: SessionDep, body: s.SessionTime | None = None
) -> s.SessionDetail:
    o = svc.get_session(session, session_id)
    svc.end_session(session, o, body.at_utc if body else None, svc.utc_now())
    session.commit()
    return svc.session_detail(session, o)


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteSession",
)
def delete_session(session_id: uuid.UUID, session: SessionDep) -> Response:
    """Deletes the session and its observations; stored photos (blobs) are kept."""
    session.delete(svc.get_session(session, session_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------- observations


@router.post(
    "/observations",
    response_model=s.ObservationRead,
    status_code=status.HTTP_201_CREATED,
    operation_id="createObservation",
)
def create_observation(body: s.ObservationCreate, session: SessionDep) -> s.ObservationRead:
    o = svc.create_observation(session, body, svc.utc_now())
    session.commit()
    return svc.observation_read(session, o)


@router.get(
    "/observations", response_model=list[s.ObservationRead], operation_id="listObservations"
)
def list_observations(
    session: SessionDep, f: Annotated[s.HistoryFilter, Query()]
) -> list[s.ObservationRead]:
    """Observation history, newest night first (logged only unless status is given)."""
    return [svc.observation_read(session, o) for o, _ in history.find(session, f)]


@router.get(
    "/observations/export",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}, "application/pdf": {}}}},
    operation_id="exportObservations",
)
def export_observations(
    request: Request,
    session: SessionDep,
    f: Annotated[s.HistoryFilter, Query()],
    format: Annotated[Literal["csv", "pdf"], Query(description="csv (pandas) or pdf")] = "csv",
) -> Response:
    """The filtered history as CSV or PDF; every value column states its data class."""
    now = export.utc_now()
    records = export.rows(session, f)
    stamp = now.strftime("%Y%m%dT%H%MZ")
    if format == "csv":
        body: bytes = export.to_csv(records, f, now).encode()
        media_type = "text/csv; charset=utf-8"
    else:
        body = export.to_pdf(session, _root(request), records, f, now)
        media_type = "application/pdf"
    return Response(
        body,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="astra-observations-{stamp}.{format}"'
        },
    )


@router.get(
    "/observations/object-types", response_model=list[str], operation_id="listObservedTypes"
)
def observed_types(session: SessionDep) -> list[str]:
    return history.object_types(session)


@router.post(
    "/observations/plan",
    response_model=s.ObservationRead,
    responses={201: {"description": "Added to tonight's plan"}},
    operation_id="addToPlan",
)
def add_to_plan(
    body: s.PlanRequest, request: Request, response: Response, session: SessionDep
) -> s.ObservationRead:
    """Add a target to tonight's plan (201), or return it if already planned (200)."""
    o, created = svc.add_to_plan(session, request.app.state.ephemeris, body, svc.utc_now())
    session.commit()
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return svc.observation_read(session, o)


@router.get(
    "/observations/{observation_id}",
    response_model=s.ObservationRead,
    operation_id="getObservation",
)
def get_observation(observation_id: uuid.UUID, session: SessionDep) -> s.ObservationRead:
    return svc.observation_read(session, svc.get_observation(session, observation_id))


@router.patch(
    "/observations/{observation_id}",
    response_model=s.ObservationRead,
    operation_id="updateObservation",
)
def update_observation(
    observation_id: uuid.UUID, body: s.ObservationUpdate, session: SessionDep
) -> s.ObservationRead:
    o = svc.get_observation(session, observation_id)
    svc.update_observation(session, o, body, svc.utc_now())
    session.commit()
    return svc.observation_read(session, o)


@router.delete(
    "/observations/{observation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteObservation",
)
def delete_observation(observation_id: uuid.UUID, session: SessionDep) -> Response:
    """Deletes the observation and its photo links; stored photos (blobs) are kept."""
    session.delete(svc.get_observation(session, observation_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/observations/{observation_id}/media",
    response_model=s.ObservationRead,
    status_code=status.HTTP_201_CREATED,
    responses=problem_responses(413, 415),
    operation_id="addObservationMedia",
)
def add_media(
    observation_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    file: Annotated[UploadFile, File(description="JPEG, PNG or HEIC/HEIF image")],
    caption: Annotated[str, Form()] = "",
) -> s.ObservationRead:
    o = svc.get_observation(session, observation_id)
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    media.add_media(session, _root(request), o, data, file.filename, caption)
    session.commit()
    return svc.observation_read(session, o)


@router.delete(
    "/observations/{observation_id}/media/{media_id}",
    response_model=s.ObservationRead,
    operation_id="removeObservationMedia",
)
def remove_media(
    observation_id: uuid.UUID, media_id: uuid.UUID, session: SessionDep
) -> s.ObservationRead:
    o = svc.get_observation(session, observation_id)
    media.remove_media(session, o, media_id)
    session.commit()
    return svc.observation_read(session, o)


@router.get(
    "/blobs/{sha256}",
    response_class=FileResponse,
    responses={200: {"content": {"image/jpeg": {}, "image/png": {}, "image/heic": {}}}},
    operation_id="getBlob",
)
def get_blob(sha256: str, request: Request, session: SessionDep) -> FileResponse:
    path, row = media.blob_file(session, _root(request), sha256)
    return FileResponse(
        path,
        media_type=row.mime,
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )
