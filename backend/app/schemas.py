"""Pydantic-схеми API. Для кожної сутності: *Create (вхід), *Update (часткове оновлення), *Read."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models import (
    AssetType,
    CheckStatus,
    Classification,
    Permission,
    RuleType,
    Severity,
    TermStatus,
    UserRole,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Users -----------------------------------------------------------------
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.consumer


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None


class UserRead(ORM, UserCreate):
    id: int
    is_active: bool


# --- Domains ---------------------------------------------------------------
class DomainCreate(BaseModel):
    name: str
    description: str | None = None
    owner_id: int | None = None


class DomainUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    owner_id: int | None = None


class DomainRead(ORM, DomainCreate):
    id: int


# --- Data sources ----------------------------------------------------------
class DataSourceCreate(BaseModel):
    name: str
    source_type: str
    connection_info: dict = Field(default_factory=dict)
    description: str | None = None


class DataSourceUpdate(BaseModel):
    name: str | None = None
    source_type: str | None = None
    connection_info: dict | None = None
    description: str | None = None


class DataSourceRead(ORM, DataSourceCreate):
    id: int


# --- Assets & columns ------------------------------------------------------
class ColumnIn(BaseModel):
    name: str
    data_type: str | None = None
    description: str | None = None
    position: int = 0
    is_pii: bool = False
    glossary_term_id: int | None = None


class ColumnRead(ORM, ColumnIn):
    id: int


class AssetCreate(BaseModel):
    name: str
    qualified_name: str
    asset_type: AssetType = AssetType.table
    description: str | None = None
    classification: Classification = Classification.internal
    contains_pii: bool = False
    tags: list[str] = Field(default_factory=list)
    domain_id: int | None = None
    source_id: int | None = None
    owner_id: int | None = None
    steward_id: int | None = None
    columns: list[ColumnIn] = Field(default_factory=list)
    glossary_term_ids: list[int] = Field(default_factory=list)


class AssetUpdate(BaseModel):
    name: str | None = None
    asset_type: AssetType | None = None
    description: str | None = None
    classification: Classification | None = None
    contains_pii: bool | None = None
    tags: list[str] | None = None
    domain_id: int | None = None
    source_id: int | None = None
    owner_id: int | None = None
    steward_id: int | None = None
    columns: list[ColumnIn] | None = None
    glossary_term_ids: list[int] | None = None


class AssetSummary(ORM):
    id: int
    name: str
    qualified_name: str
    asset_type: AssetType
    classification: Classification
    contains_pii: bool
    domain_id: int | None
    owner_id: int | None
    steward_id: int | None
    tags: list[str]
    updated_at: datetime


class AssetRead(AssetSummary):
    description: str | None
    source_id: int | None
    columns: list[ColumnRead]
    glossary_term_ids: list[int]
    created_at: datetime


# --- Glossary --------------------------------------------------------------
class TermCreate(BaseModel):
    name: str
    definition: str
    status: TermStatus = TermStatus.draft
    synonyms: list[str] = Field(default_factory=list)
    domain_id: int | None = None
    owner_id: int | None = None


class TermUpdate(BaseModel):
    name: str | None = None
    definition: str | None = None
    status: TermStatus | None = None
    synonyms: list[str] | None = None
    domain_id: int | None = None
    owner_id: int | None = None


class TermRead(ORM, TermCreate):
    id: int


# --- Data quality ----------------------------------------------------------
class RuleCreate(BaseModel):
    asset_id: int
    column_id: int | None = None
    name: str
    rule_type: RuleType
    params: dict = Field(default_factory=dict)
    severity: Severity = Severity.medium
    is_active: bool = True


class RuleUpdate(BaseModel):
    name: str | None = None
    params: dict | None = None
    severity: Severity | None = None
    is_active: bool | None = None


class RuleRead(ORM, RuleCreate):
    id: int


class CheckResultCreate(BaseModel):
    status: CheckStatus
    observed_value: str | None = None
    details: str | None = None


class CheckResultRead(ORM, CheckResultCreate):
    id: int
    rule_id: int
    executed_at: datetime


# --- Access policies -------------------------------------------------------
class PolicyCreate(BaseModel):
    name: str
    description: str | None = None
    asset_id: int | None = None
    classification: Classification | None = None
    principal: str
    permission: Permission = Permission.read
    masked_columns: list[str] = Field(default_factory=list)
    valid_until: datetime | None = None

    @model_validator(mode="after")
    def _scope(self):
        if (self.asset_id is None) == (self.classification is None):
            raise ValueError("Вкажіть рівно одне: asset_id або classification")
        return self


class PolicyUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    principal: str | None = None
    permission: Permission | None = None
    masked_columns: list[str] | None = None
    valid_until: datetime | None = None


class PolicyRead(ORM):
    id: int
    name: str
    description: str | None
    asset_id: int | None
    classification: Classification | None
    principal: str
    permission: Permission
    masked_columns: list[str]
    valid_until: datetime | None


# --- Lineage ---------------------------------------------------------------
class LineageCreate(BaseModel):
    upstream_id: int
    downstream_id: int
    transformation: str | None = None


class LineageRead(ORM, LineageCreate):
    id: int


class LineageGraph(BaseModel):
    nodes: list[AssetSummary]
    edges: list[LineageRead]


# --- Audit -----------------------------------------------------------------
class AuditRead(ORM):
    id: int
    at: datetime
    actor: str | None
    entity_type: str
    entity_id: int
    action: str
    changes: dict
