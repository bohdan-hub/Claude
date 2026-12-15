"""Доменна модель Data Governance.

Основні сутності:
- User            — людина в ролі власника, стюарда або споживача даних
- Domain          — бізнес-домен (Фінанси, Продажі, HR ...)
- DataSource      — система-джерело (СУБД, озеро даних, BI)
- DataAsset       — актив каталогу (таблиця, view, файл, звіт, API)
- AssetColumn     — поле активу
- GlossaryTerm    — термін бізнес-глосарія
- QualityRule     — правило якості даних, QualityCheckResult — результат перевірки
- AccessPolicy    — політика доступу до активу або до класу чутливості
- LineageEdge     — зв'язок походження даних (upstream -> downstream)
- AuditLog        — журнал змін
"""

import enum
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def _enum(cls: type[enum.Enum]) -> Enum:
    # Зберігаємо значення як рядки (без нативних ENUM у Postgres) — простіше мігрувати.
    return Enum(cls, native_enum=False, length=32, values_callable=lambda e: [m.value for m in e])


class UserRole(enum.StrEnum):
    admin = "admin"
    data_owner = "data_owner"
    data_steward = "data_steward"
    consumer = "consumer"


class AssetType(enum.StrEnum):
    table = "table"
    view = "view"
    file = "file"
    report = "report"
    api = "api"
    dataset = "dataset"


class Classification(enum.StrEnum):
    public = "public"
    internal = "internal"
    confidential = "confidential"
    restricted = "restricted"


class TermStatus(enum.StrEnum):
    draft = "draft"
    approved = "approved"
    deprecated = "deprecated"


class RuleType(enum.StrEnum):
    not_null = "not_null"
    unique = "unique"
    range = "range"
    regex = "regex"
    freshness = "freshness"
    custom_sql = "custom_sql"


class Severity(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class CheckStatus(enum.StrEnum):
    passed = "passed"
    failed = "failed"
    error = "error"


class Permission(enum.StrEnum):
    read = "read"
    write = "write"
    admin = "admin"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


asset_glossary_terms = Table(
    "asset_glossary_terms",
    Base.metadata,
    Column("asset_id", ForeignKey("data_assets.id", ondelete="CASCADE"), primary_key=True),
    Column("term_id", ForeignKey("glossary_terms.id", ondelete="CASCADE"), primary_key=True),
)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(_enum(UserRole), default=UserRole.consumer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Domain(TimestampMixin, Base):
    __tablename__ = "domains"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    owner: Mapped[User | None] = relationship()


class DataSource(TimestampMixin, Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    source_type: Mapped[str] = mapped_column(String(64))  # postgres, mssql, s3, powerbi, ...
    # Лише несекретні параметри (хост, БД). Паролі — у сховищі секретів, не в цій таблиці.
    connection_info: Mapped[dict] = mapped_column(JSON, default=dict)
    description: Mapped[str | None] = mapped_column(Text)


class DataAsset(TimestampMixin, Base):
    __tablename__ = "data_assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    qualified_name: Mapped[str] = mapped_column(String(512), unique=True)  # db.schema.table
    asset_type: Mapped[AssetType] = mapped_column(_enum(AssetType), default=AssetType.table)
    description: Mapped[str | None] = mapped_column(Text)
    classification: Mapped[Classification] = mapped_column(
        _enum(Classification), default=Classification.internal
    )
    contains_pii: Mapped[bool] = mapped_column(Boolean, default=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)

    domain_id: Mapped[int | None] = mapped_column(ForeignKey("domains.id", ondelete="SET NULL"))
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    steward_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    domain: Mapped[Domain | None] = relationship()
    source: Mapped[DataSource | None] = relationship()
    owner: Mapped[User | None] = relationship(foreign_keys=[owner_id])
    steward: Mapped[User | None] = relationship(foreign_keys=[steward_id])
    columns: Mapped[list["AssetColumn"]] = relationship(
        back_populates="asset", cascade="all, delete-orphan", order_by="AssetColumn.position"
    )
    glossary_terms: Mapped[list["GlossaryTerm"]] = relationship(secondary=asset_glossary_terms)


class AssetColumn(Base):
    __tablename__ = "asset_columns"
    __table_args__ = (UniqueConstraint("asset_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("data_assets.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    data_type: Mapped[str | None] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0)
    is_pii: Mapped[bool] = mapped_column(Boolean, default=False)
    glossary_term_id: Mapped[int | None] = mapped_column(
        ForeignKey("glossary_terms.id", ondelete="SET NULL")
    )

    asset: Mapped[DataAsset] = relationship(back_populates="columns")


class GlossaryTerm(TimestampMixin, Base):
    __tablename__ = "glossary_terms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    definition: Mapped[str] = mapped_column(Text)
    status: Mapped[TermStatus] = mapped_column(_enum(TermStatus), default=TermStatus.draft)
    synonyms: Mapped[list[str]] = mapped_column(JSON, default=list)
    domain_id: Mapped[int | None] = mapped_column(ForeignKey("domains.id", ondelete="SET NULL"))
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class QualityRule(TimestampMixin, Base):
    __tablename__ = "quality_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("data_assets.id", ondelete="CASCADE"))
    column_id: Mapped[int | None] = mapped_column(
        ForeignKey("asset_columns.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    rule_type: Mapped[RuleType] = mapped_column(_enum(RuleType))
    # Параметри правила: {"min": 0, "max": 100}, {"pattern": "..."}, {"max_age_hours": 24} ...
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    severity: Mapped[Severity] = mapped_column(_enum(Severity), default=Severity.medium)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    results: Mapped[list["QualityCheckResult"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan"
    )


class QualityCheckResult(Base):
    __tablename__ = "quality_check_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("quality_rules.id", ondelete="CASCADE"))
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[CheckStatus] = mapped_column(_enum(CheckStatus))
    observed_value: Mapped[str | None] = mapped_column(String(255))
    details: Mapped[str | None] = mapped_column(Text)

    rule: Mapped[QualityRule] = relationship(back_populates="results")


class AccessPolicy(TimestampMixin, Base):
    """Політика доступу: або до конкретного активу, або до всіх активів певної класифікації."""

    __tablename__ = "access_policies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("data_assets.id", ondelete="CASCADE"))
    classification: Mapped[Classification | None] = mapped_column(_enum(Classification))
    principal: Mapped[str] = mapped_column(String(255))  # група/роль, напр. Entra ID group
    permission: Mapped[Permission] = mapped_column(_enum(Permission), default=Permission.read)
    masked_columns: Mapped[list[str]] = mapped_column(JSON, default=list)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LineageEdge(Base):
    __tablename__ = "lineage_edges"
    __table_args__ = (UniqueConstraint("upstream_id", "downstream_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    upstream_id: Mapped[int] = mapped_column(ForeignKey("data_assets.id", ondelete="CASCADE"))
    downstream_id: Mapped[int] = mapped_column(ForeignKey("data_assets.id", ondelete="CASCADE"))
    transformation: Mapped[str | None] = mapped_column(Text)  # опис ETL / job name
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor: Mapped[str | None] = mapped_column(String(255))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(32))  # create / update / delete
    changes: Mapped[dict] = mapped_column(JSON, default=dict)
