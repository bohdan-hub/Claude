API = "/api/v1"


def _asset(client, qn, **extra):
    body = {"name": qn.split(".")[-1], "qualified_name": qn, **extra}
    r = client.post(f"{API}/assets", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_users_and_domains_crud(client):
    u = client.post(
        f"{API}/users",
        json={"email": "steward@example.com", "full_name": "Олена", "role": "data_steward"},
    )
    assert u.status_code == 201
    uid = u.json()["id"]
    d = client.post(f"{API}/domains", json={"name": "Фінанси", "owner_id": uid})
    assert d.status_code == 201
    # дубль назви домену -> 409
    assert client.post(f"{API}/domains", json={"name": "Фінанси"}).status_code == 409
    r = client.patch(f"{API}/domains/{d.json()['id']}", json={"description": "Облік"})
    assert r.json()["description"] == "Облік"
    assert client.delete(f"{API}/domains/{d.json()['id']}").status_code == 204
    assert client.get(f"{API}/domains/{d.json()['id']}").status_code == 404


def test_asset_with_columns_terms_and_search(client):
    term = client.post(
        f"{API}/glossary", json={"name": "Клієнт", "definition": "Особа з договором"}
    ).json()
    a = _asset(
        client,
        "dwh.sales.customers",
        description="Довідник клієнтів",
        glossary_term_ids=[term["id"]],
        columns=[
            {"name": "id", "data_type": "int", "position": 0},
            {"name": "email", "data_type": "text", "position": 1, "is_pii": True},
        ],
    )
    assert a["contains_pii"] is True  # успадковано від колонки
    assert [c["name"] for c in a["columns"]] == ["id", "email"]
    assert a["glossary_term_ids"] == [term["id"]]

    _asset(client, "dwh.sales.orders")
    found = client.get(f"{API}/assets", params={"q": "клієнт"}).json()
    assert [x["qualified_name"] for x in found] == ["dwh.sales.customers"]
    assert len(client.get(f"{API}/assets", params={"contains_pii": False}).json()) == 1

    r = client.patch(f"{API}/assets/{a['id']}", json={"classification": "confidential"})
    assert r.json()["classification"] == "confidential"
    assert (
        client.post(
            f"{API}/assets", json={"name": "x", "qualified_name": "x", "glossary_term_ids": [999]}
        ).status_code
        == 422
    )


def test_lineage_graph_and_cycle_protection(client):
    raw = _asset(client, "lake.raw.orders")
    stg = _asset(client, "dwh.stg.orders")
    mart = _asset(client, "dwh.mart.sales")
    for up, down in [(raw, stg), (stg, mart)]:
        r = client.post(
            f"{API}/lineage", json={"upstream_id": up["id"], "downstream_id": down["id"]}
        )
        assert r.status_code == 201
    cyc = client.post(
        f"{API}/lineage", json={"upstream_id": mart["id"], "downstream_id": raw["id"]}
    )
    assert cyc.status_code == 422

    g = client.get(f"{API}/lineage/assets/{mart['id']}", params={"direction": "up"}).json()
    assert {n["id"] for n in g["nodes"]} == {raw["id"], stg["id"], mart["id"]}
    assert len(g["edges"]) == 2
    g1 = client.get(f"{API}/lineage/assets/{mart['id']}", params={"depth": 1}).json()
    assert {n["id"] for n in g1["nodes"]} == {stg["id"], mart["id"]}


def test_quality_rules_and_summary(client):
    a = _asset(client, "dwh.sales.orders")
    r1 = client.post(
        f"{API}/quality/rules",
        json={
            "asset_id": a["id"],
            "name": "amount >= 0",
            "rule_type": "range",
            "params": {"min": 0},
        },
    ).json()
    client.post(
        f"{API}/quality/rules",
        json={"asset_id": a["id"], "name": "fresh", "rule_type": "freshness"},
    )
    client.post(f"{API}/quality/rules/{r1['id']}/results", json={"status": "failed"})
    client.post(f"{API}/quality/rules/{r1['id']}/results", json={"status": "passed"})
    s = client.get(f"{API}/assets/{a['id']}/quality").json()
    assert s == {"rules": 2, "passed": 1, "failed": 0, "error": 0, "not_run": 1, "score": 100.0}


def test_policy_scope_validation(client):
    a = _asset(client, "dwh.hr.salaries")
    ok = client.post(
        f"{API}/policies",
        json={
            "name": "HR read",
            "asset_id": a["id"],
            "principal": "sg-hr",
            "masked_columns": ["salary"],
        },
    )
    assert ok.status_code == 201
    both = client.post(
        f"{API}/policies",
        json={"name": "bad", "asset_id": a["id"], "classification": "restricted", "principal": "x"},
    )
    assert both.status_code == 422


def test_audit_log_records_actor(client):
    a = _asset(client, "dwh.x.y")
    client.patch(
        f"{API}/assets/{a['id']}", json={"description": "new"}, headers={"X-User": "olena"}
    )
    log = client.get(f"{API}/audit", params={"entity_type": "data_assets"}).json()
    assert [e["action"] for e in log] == ["update", "create"]
    assert log[0]["actor"] == "olena"
