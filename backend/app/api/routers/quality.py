from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.crud import commit_or_409, crud_router, get_or_404
from app.db import get_db
from app.models import DataAsset, QualityCheckResult, QualityRule
from app.schemas import CheckResultCreate, CheckResultRead, RuleCreate, RuleRead, RuleUpdate

router = APIRouter(tags=["data quality"])
router.include_router(
    crud_router(
        model=QualityRule,
        create_schema=RuleCreate,
        update_schema=RuleUpdate,
        read_schema=RuleRead,
        prefix="/quality/rules",
        tag="data quality",
    )
)


@router.post(
    "/quality/rules/{rule_id}/results",
    response_model=CheckResultRead,
    status_code=status.HTTP_201_CREATED,
)
def report_result(rule_id: int, payload: CheckResultCreate, db: Session = Depends(get_db)):
    """Прийняти результат перевірки від зовнішнього виконавця (dbt, Great Expectations, job)."""
    get_or_404(db, QualityRule, rule_id)
    result = QualityCheckResult(rule_id=rule_id, **payload.model_dump())
    db.add(result)
    commit_or_409(db)
    return result


@router.get("/quality/rules/{rule_id}/results", response_model=list[CheckResultRead])
def list_results(rule_id: int, limit: int = 50, db: Session = Depends(get_db)):
    get_or_404(db, QualityRule, rule_id)
    stmt = (
        select(QualityCheckResult)
        .where(QualityCheckResult.rule_id == rule_id)
        .order_by(QualityCheckResult.executed_at.desc(), QualityCheckResult.id.desc())
        .limit(min(limit, 500))
    )
    return db.scalars(stmt).all()


@router.get("/assets/{asset_id}/quality")
def asset_quality_summary(asset_id: int, db: Session = Depends(get_db)) -> dict:
    """Підсумок якості активу за останнім результатом кожного активного правила."""
    get_or_404(db, DataAsset, asset_id)
    rules = db.scalars(
        select(QualityRule).where(QualityRule.asset_id == asset_id, QualityRule.is_active)
    ).all()
    summary = {"rules": len(rules), "passed": 0, "failed": 0, "error": 0, "not_run": 0}
    for rule in rules:
        last = db.scalars(
            select(QualityCheckResult)
            .where(QualityCheckResult.rule_id == rule.id)
            .order_by(QualityCheckResult.executed_at.desc(), QualityCheckResult.id.desc())
            .limit(1)
        ).first()
        summary[last.status.value if last else "not_run"] += 1
    run = summary["rules"] - summary["not_run"]
    summary["score"] = round(100 * summary["passed"] / run, 1) if run else None
    return summary
