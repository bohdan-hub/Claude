from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models, schemas
from app.api.crud import crud_router
from app.api.routers import assets, audit_log, lineage, quality
from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Каталог даних, глосарій, якість даних, політики доступу та lineage.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = "/api/v1"

simple_entities = [
    (models.User, schemas.UserCreate, schemas.UserUpdate, schemas.UserRead, "/users", "users"),
    (
        models.Domain,
        schemas.DomainCreate,
        schemas.DomainUpdate,
        schemas.DomainRead,
        "/domains",
        "domains",
    ),
    (
        models.DataSource,
        schemas.DataSourceCreate,
        schemas.DataSourceUpdate,
        schemas.DataSourceRead,
        "/sources",
        "sources",
    ),
    (
        models.GlossaryTerm,
        schemas.TermCreate,
        schemas.TermUpdate,
        schemas.TermRead,
        "/glossary",
        "glossary",
    ),
    (
        models.AccessPolicy,
        schemas.PolicyCreate,
        schemas.PolicyUpdate,
        schemas.PolicyRead,
        "/policies",
        "access policies",
    ),
]
for model, create, update, read, prefix, tag in simple_entities:
    app.include_router(
        crud_router(
            model=model,
            create_schema=create,
            update_schema=update,
            read_schema=read,
            prefix=prefix,
            tag=tag,
        ),
        prefix=API,
    )

for module in (assets, lineage, quality, audit_log):
    app.include_router(module.router, prefix=API)


@app.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok"}
