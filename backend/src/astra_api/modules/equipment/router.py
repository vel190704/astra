"""CRUD for /equipment/{telescopes,eyepieces,barlows,cameras,filters} and GET /equipment/setups."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from astra_api.core.db import get_session
from astra_api.core.errors import DomainError, problem_responses
from astra_api.modules.equipment import schemas as s
from astra_api.modules.equipment import service
from astra_api.modules.equipment.models import Barlow, Camera, Eyepiece, Filter, Telescope

router = APIRouter(
    prefix="/equipment", tags=["equipment"], responses=problem_responses(404, 409, 422)
)
SessionDep = Annotated[Session, Depends(get_session)]


class _BadValueError(DomainError):
    status = 422
    type_slug = "validation-error"


def _crud(path: str, model: Any, create_s: Any, update_s: Any, read_s: Any, op: str) -> None:
    """Register list/get/create/update/delete for one equipment kind."""

    @router.get(f"/{path}", response_model=list[read_s], operation_id=f"list{op}s")
    def list_items(session: SessionDep) -> list[BaseModel]:
        return [read_s.model_validate(x) for x in service.list_all(session, model)]

    @router.get(f"/{path}/{{item_id}}", response_model=read_s, operation_id=f"get{op}")
    def get_item(item_id: uuid.UUID, session: SessionDep) -> BaseModel:
        return read_s.model_validate(service.get(session, model, item_id))  # type: ignore[no-any-return]

    @router.post(
        f"/{path}",
        response_model=read_s,
        status_code=status.HTTP_201_CREATED,
        operation_id=f"create{op}",
    )
    def create_item(body: create_s, session: SessionDep) -> BaseModel:
        created: BaseModel = read_s.model_validate(
            service.create(session, model, body.model_dump())
        )
        return created

    @router.patch(f"/{path}/{{item_id}}", response_model=read_s, operation_id=f"update{op}")
    def update_item(item_id: uuid.UUID, body: update_s, session: SessionDep) -> BaseModel:
        try:
            item = service.update(session, model, item_id, body.changes())
        except ValueError as exc:
            raise _BadValueError(str(exc)) from exc
        return read_s.model_validate(item)  # type: ignore[no-any-return]

    @router.delete(
        f"/{path}/{{item_id}}", status_code=status.HTTP_204_NO_CONTENT, operation_id=f"delete{op}"
    )
    def delete_item(item_id: uuid.UUID, session: SessionDep) -> Response:
        service.delete(session, model, item_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)


_crud("telescopes", Telescope, s.TelescopeCreate, s.TelescopeUpdate, s.TelescopeRead, "Telescope")
_crud("eyepieces", Eyepiece, s.EyepieceCreate, s.EyepieceUpdate, s.EyepieceRead, "Eyepiece")
_crud("barlows", Barlow, s.BarlowCreate, s.BarlowUpdate, s.BarlowRead, "Barlow")
_crud("cameras", Camera, s.CameraCreate, s.CameraUpdate, s.CameraRead, "Camera")
_crud("filters", Filter, s.FilterCreate, s.FilterUpdate, s.FilterRead, "Filter")


@router.get("/setups", response_model=s.SetupsRead, operation_id="listSetups")
def list_setups(session: SessionDep) -> s.SetupsRead:
    return service.setups(session)
