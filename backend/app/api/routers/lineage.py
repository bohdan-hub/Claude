from collections import deque
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.api.crud import commit_or_409, flush_or_409, get_or_404
from app.db import get_db
from app.models import DataAsset, LineageEdge
from app.schemas import LineageCreate, LineageGraph, LineageRead

router = APIRouter(prefix="/lineage", tags=["lineage"])


def _reachable(db: Session, start: int, direction: Literal["up", "down"], depth: int) -> set[int]:
    """BFS по графу походження від start; повертає id активів (без start)."""
    seen: set[int] = set()
    frontier = deque([(start, 0)])
    src, dst = (
        (LineageEdge.downstream_id, LineageEdge.upstream_id)
        if direction == "up"
        else (LineageEdge.upstream_id, LineageEdge.downstream_id)
    )
    while frontier:
        node, d = frontier.popleft()
        if d >= depth:
            continue
        for nxt in db.scalars(select(dst).where(src == node)):
            if nxt not in seen and nxt != start:
                seen.add(nxt)
                frontier.append((nxt, d + 1))
    return seen


@router.post("", response_model=LineageRead, status_code=status.HTTP_201_CREATED)
def create_edge(
    payload: LineageCreate,
    db: Session = Depends(get_db),
    actor: str | None = Depends(audit.current_actor),
):
    if payload.upstream_id == payload.downstream_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Актив не може залежати від себе"
        )
    get_or_404(db, DataAsset, payload.upstream_id)
    get_or_404(db, DataAsset, payload.downstream_id)
    # Захист від циклів: downstream не може бути предком upstream.
    if payload.downstream_id in _reachable(db, payload.upstream_id, "up", depth=1000):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Зв'язок створює цикл")
    edge = LineageEdge(**payload.model_dump())
    db.add(edge)
    flush_or_409(db)
    audit.record(db, actor, "lineage_edges", edge.id, "create", payload.model_dump())
    commit_or_409(db)
    return edge


@router.delete("/{edge_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_edge(
    edge_id: int,
    db: Session = Depends(get_db),
    actor: str | None = Depends(audit.current_actor),
):
    edge = get_or_404(db, LineageEdge, edge_id)
    db.delete(edge)
    audit.record(db, actor, "lineage_edges", edge_id, "delete", {})
    commit_or_409(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/assets/{asset_id}", response_model=LineageGraph)
def asset_lineage(
    asset_id: int,
    direction: Literal["up", "down", "both"] = "both",
    depth: int = 3,
    db: Session = Depends(get_db),
):
    """Граф походження активу: upstream (звідки дані) та/або downstream (куди йдуть)."""
    get_or_404(db, DataAsset, asset_id)
    ids = {asset_id}
    if direction in ("up", "both"):
        ids |= _reachable(db, asset_id, "up", depth)
    if direction in ("down", "both"):
        ids |= _reachable(db, asset_id, "down", depth)
    nodes = db.scalars(select(DataAsset).where(DataAsset.id.in_(ids))).all()
    edges = db.scalars(
        select(LineageEdge).where(
            LineageEdge.upstream_id.in_(ids), LineageEdge.downstream_id.in_(ids)
        )
    ).all()
    return LineageGraph(nodes=nodes, edges=edges)
