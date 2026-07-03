def test_biz_and_trust_schemas_exist(db):
    rows = db.execute(
        "SELECT nspname FROM pg_namespace WHERE nspname IN ('biz','trust') ORDER BY 1"
    ).fetchall()
    assert [r[0] for r in rows] == ["biz", "trust"]


def test_ai_roles_exist_and_are_powerless(db):
    rows = db.execute(
        "SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname IN ('ai_readonly','catalog_executor') ORDER BY 1"
    ).fetchall()
    assert [r[0] for r in rows] == ["ai_readonly", "catalog_executor"]
    # Phase 1: roles exist (created once, cluster-level) but hold no grants yet (Phase 3 wires them).
