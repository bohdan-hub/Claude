from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import audit
from app.api.crud import commit_or_409, flush_or_409, get_or_404
from app.db import get_db
from app.models import AssetColumn, Classification, DataAsset, GlossaryTerm
from app.schemas import AssetCreate, AssetRead, AssetSummary, AssetUpdate, ColumnIn

router = APIRouter(prefix="/assets", tags=["catalog"])


def _to_read(asset: DataAsset) -> AssetRead:
    return AssetRead(
        **AssetSummary.model_validate(asset).model_dump(),
        description=asset.description,
        source_id=asset.source_id,
        columns=asset.columns,
        glossary_term_ids=[t.id for t in asset.glossary_terms],
        created_at=asset.created_at,
    )


def _load_terms(db: Session, term_ids: list[int]) -> list[GlossaryTerm]:
    terms = db.scalars(select(GlossaryTerm).where(GlossaryTerm.id.in_(term_ids))).all()
    missing = set(term_ids) - {t.id for t in terms}
    if missing:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Невідомі терміни: {missing}")
    return list(terms)


def _build_columns(columns: list[ColumnIn]) -> list[AssetColumn]:
    return [AssetColumn(**c.model_dump()) for c in columns]


@router.get("", response_model=list[AssetSummary])
def search_assets(
    q: str | None = None,
    domain_id: int | None = None,
    classification: Classification | None = None,
    owner_id: int | None = None,
    contains_pii: bool | None = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Пошук у каталозі: за назвою/описом і фільтрами."""
    stmt = select(DataAsset)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                DataAsset.name.ilike(like),
                DataAsset.qualified_name.ilike(like),
                DataAsset.description.ilike(like),
            )
        )
    if domain_id is not None:
        stmt = stmt.where(DataAsset.domain_id == domain_id)
    if classification is not None:
        stmt = stmt.where(DataAsset.classification == classification)
    if owner_id is not None:
        stmt = stmt.where(DataAsset.owner_id == owner_id)
    if contains_pii is not None:
        stmt = stmt.where(DataAsset.contains_pii == contains_pii)
    stmt = stmt.order_by(DataAsset.qualified_name).limit(min(limit, 500)).offset(offset)
    return db.scalars(stmt).all()


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, db: Session = Depends(get_db)):
    return _to_read(get_or_404(db, DataAsset, asset_id))


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
    actor: str | None = Depends(audit.current_actor),
):
    data = payload.model_dump(exclude={"columns", "glossary_term_ids"})
    asset = DataAsset(**data)
    asset.columns = _build_columns(payload.columns)
    asset.glossary_terms = _load_terms(db, payload.glossary_term_ids)
    # PII в будь-якій колонці робить PII весь актив.
    asset.contains_pii = payload.contains_pii or any(c.is_pii for c in payload.columns)
    db.add(asset)
    flush_or_409(db)
    audit.record(db, actor, "data_assets", asset.id, "create", jsonable_encoder(payload))
    commit_or_409(db)
    return _to_read(asset)


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: int,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    actor: str | None = Depends(audit.current_actor),
):
    asset = get_or_404(db, DataAsset, asset_id)
    changes = payload.model_dump(exclude_unset=True)
    columns = changes.pop("columns", None)
    term_ids = changes.pop("glossary_term_ids", None)
    for key, value in changes.items():
        setattr(asset, key, value)
    if columns is not None:
        asset.columns = _build_columns(payload.columns or [])
        flush_or_409(db)
        if any(c.is_pii for c in asset.columns):
            asset.contains_pii = True
    if term_ids is not None:
        asset.glossary_terms = _load_terms(db, term_ids)
    audit.record(
        db,
        actor,
        "data_assets",
        asset.id,
        "update",
        jsonable_encoder(payload.model_dump(exclude_unset=True)),
    )
    commit_or_409(db)
    return _to_read(asset)


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    actor: str | None = Depends(audit.current_actor),
):
    asset = get_or_404(db, DataAsset, asset_id)
    db.delete(asset)
    audit.record(db, actor, "data_assets", asset_id, "delete", {})
    commit_or_409(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
