"""Демо-дані для локальної розробки: python -m app.seed"""

from fastapi.testclient import TestClient

from app.main import app

API = "/api/v1"


def main() -> None:
    c = TestClient(app)

    def post(path: str, body: dict) -> dict:
        r = c.post(API + path, json=body, headers={"X-User": "seed"})
        r.raise_for_status()
        return r.json()

    owner = post(
        "/users", {"email": "owner@example.com", "full_name": "Ірина Коваль", "role": "data_owner"}
    )
    steward = post(
        "/users",
        {"email": "steward@example.com", "full_name": "Андрій Шевчук", "role": "data_steward"},
    )
    sales = post("/domains", {"name": "Продажі", "owner_id": owner["id"]})
    post("/domains", {"name": "Фінанси"})
    dwh = post(
        "/sources",
        {
            "name": "Corporate DWH",
            "source_type": "postgres",
            "connection_info": {"host": "dwh.local", "database": "dwh"},
        },
    )
    term = post(
        "/glossary",
        {
            "name": "Клієнт",
            "status": "approved",
            "definition": "Фізична або юридична особа з активним договором.",
            "domain_id": sales["id"],
            "owner_id": owner["id"],
        },
    )
    post(
        "/glossary",
        {"name": "Виручка", "definition": "Сума реалізації без ПДВ.", "domain_id": sales["id"]},
    )

    common = {
        "domain_id": sales["id"],
        "source_id": dwh["id"],
        "owner_id": owner["id"],
        "steward_id": steward["id"],
    }
    raw = post(
        "/assets",
        {
            "name": "orders",
            "qualified_name": "lake.raw.orders",
            "asset_type": "file",
            "description": "Сирі замовлення з CRM",
            **common,
        },
    )
    customers = post(
        "/assets",
        {
            "name": "customers",
            "qualified_name": "dwh.sales.customers",
            "description": "Довідник клієнтів",
            "classification": "confidential",
            "glossary_term_ids": [term["id"]],
            **common,
            "columns": [
                {"name": "customer_id", "data_type": "bigint", "position": 0},
                {"name": "full_name", "data_type": "text", "position": 1, "is_pii": True},
                {"name": "email", "data_type": "text", "position": 2, "is_pii": True},
            ],
        },
    )
    orders = post(
        "/assets",
        {
            "name": "orders",
            "qualified_name": "dwh.sales.orders",
            "description": "Замовлення",
            **common,
            "columns": [
                {"name": "order_id", "data_type": "bigint", "position": 0},
                {"name": "customer_id", "data_type": "bigint", "position": 1},
                {"name": "amount", "data_type": "numeric(12,2)", "position": 2},
            ],
        },
    )
    mart = post(
        "/assets",
        {
            "name": "sales_by_month",
            "qualified_name": "dwh.mart.sales_by_month",
            "asset_type": "view",
            "description": "Продажі по місяцях",
            **common,
        },
    )
    post(
        "/assets",
        {
            "name": "Sales dashboard",
            "qualified_name": "powerbi.sales.dashboard",
            "asset_type": "report",
            "domain_id": sales["id"],
            "owner_id": owner["id"],
        },
    )

    post(
        "/lineage",
        {
            "upstream_id": raw["id"],
            "downstream_id": orders["id"],
            "transformation": "ETL job load_orders",
        },
    )
    post("/lineage", {"upstream_id": orders["id"], "downstream_id": mart["id"]})
    post("/lineage", {"upstream_id": customers["id"], "downstream_id": mart["id"]})

    rule = post(
        "/quality/rules",
        {
            "asset_id": orders["id"],
            "name": "amount >= 0",
            "rule_type": "range",
            "params": {"min": 0},
            "severity": "high",
        },
    )
    post(f"/quality/rules/{rule['id']}/results", {"status": "passed", "observed_value": "0"})
    post(
        "/policies",
        {
            "name": "Продажі: читання",
            "asset_id": customers["id"],
            "principal": "sg-sales-analysts",
            "masked_columns": ["email"],
        },
    )
    post(
        "/policies",
        {
            "name": "Restricted: лише адміни",
            "classification": "restricted",
            "principal": "sg-dg-admins",
            "permission": "admin",
        },
    )
    print("Демо-дані створено.")


if __name__ == "__main__":
    main()
