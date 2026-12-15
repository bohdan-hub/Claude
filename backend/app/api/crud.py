"""Фабрика типових CRUD-роутерів, щоб не дублювати однаковий код для простих сутностей."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.db import Base, get_db

CONFLICT_MSG = "Конфлікт: дубль або невірне посилання"


def get_or_404(db: Session, model: type[Base], obj_id: int):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{model.__name__} {obj_id} not found")
    return obj


def _guarded(db: Session, action) -> None:
    try:
        action()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, CONFLICT_MSG) from exc


def flush_or_409(db: Session) -> None:
    _guarded(db, db.flush)


def commit_or_409(db: Session) -> None:
    _guarded(db, db.commit)


def crud_router(
    *,
    model: type[Base],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    read_schema: type[BaseModel],
    prefix: str,
    tag: str,
    order_by=None,
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=[tag])
    entity = model.__tablename__

    @router.get("", response_model=list[read_schema])
    def list_items(limit: int = 100, offset: int = 0, db: Session = Depends(get_db)):
        stmt = select(model).order_by(order_by if order_by is not None else model.id)
        return db.scalars(stmt.limit(min(limit, 500)).offset(offset)).all()

    @router.get("/{obj_id}", response_model=read_schema)
    def get_item(obj_id: int, db: Session = Depends(get_db)):
        return get_or_404(db, model, obj_id)

    @router.post("", response_model=read_schema, status_code=status.HTTP_201_CREATED)
    def create_item(
        payload: create_schema,  # type: ignore[valid-type]
        db: Session = Depends(get_db),
        actor: str | None = Depends(audit.current_actor),
    ):
        obj = model(**payload.model_dump())
        db.add(obj)
        flush_or_409(db)
        audit.record(db, actor, entity, obj.id, "create", jsonable_encoder(payload))
        commit_or_409(db)
        return obj

    @router.patch("/{obj_id}", response_model=read_schema)
    def update_item(
        obj_id: int,
        payload: update_schema,  # type: ignore[valid-type]
        db: Session = Depends(get_db),
        actor: str | None = Depends(audit.current_actor),
    ):
        obj = get_or_404(db, model, obj_id)
        changes = payload.model_dump(exclude_unset=True)
        for key, value in changes.items():
            setattr(obj, key, value)
        audit.record(db, actor, entity, obj.id, "update", jsonable_encoder(changes))
        commit_or_409(db)
        return obj

    @router.delete("/{obj_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_item(
        obj_id: int,
        db: Session = Depends(get_db),
        actor: str | None = Depends(audit.current_actor),
    ):
        obj = get_or_404(db, model, obj_id)
        db.delete(obj)
        audit.record(db, actor, entity, obj_id, "delete", {})
        commit_or_409(db)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
