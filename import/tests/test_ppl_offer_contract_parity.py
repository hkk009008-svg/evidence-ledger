from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import psycopg
import pytest


GATE_D = os.environ.get("PPL_GATE_D")
if GATE_D != "manual_only":
    raise RuntimeError("PPL_GATE_D must be exactly manual_only for this route")

ROOT = Path(__file__).resolve().parents[2]
OWNER = "11111111-1111-4111-8111-111111111111"
ADMIN_DSN = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
MIGRATIONS = sorted((ROOT / "supabase/migrations").glob("*.sql"))
TASK4_PATHS = (
    "import/ppl_offers/__init__.py",
    "import/ppl_offers/contracts.py",
    "import/ppl_offers/parse.py",
    "import/ppl_offers/review.py",
    "import/ppl_offers/load.py",
    "import/ppl_offers/cli.py",
    "scripts/approve_ppl_offer_import.py",
    "tests/unit/test_approve_ppl_offer_import.py",
    "import/tests/make_ppl_offer_fixture.py",
    "import/tests/test_ppl_offer_parse.py",
    "import/tests/test_ppl_offer_review.py",
    "import/tests/test_ppl_offer_import.py",
    "import/tests/test_ppl_offer_cli.py",
    "supabase/migrations/20260717000700_ppl_offer_import_evidence.sql",
)
VALUES = {
    "linear_rate_regular": "0.1",
    "linear_rate_half_special": "0.1",
    "linear_rate_full_special": "0.1",
    "linear_rate_direct_purchase": "0.1",
    "linear_rate_half_split": "0.1",
    "choice_set_budget_krw": "3000",
    "monthly_budget_krw": "3000",
    "downside_limit_krw": "1000",
    "experimental_budget_krw": "1000",
    "risk_reserve_krw": "0",
}


def command(body: dict, *, head: int | None = None) -> dict:
    return {
        "schema_version": 1,
        "request_id": str(uuid.uuid4()),
        "expected_head_id": head,
        "body": body,
    }


def auth(db) -> None:
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (OWNER,))
    db.execute(
        "select set_config('request.jwt.claims',%s,false)",
        (json.dumps({"sub": OWNER, "email": "synthetic@example.test"}),),
    )


def rpc(db, name: str, payload: dict | None = None) -> dict:
    if payload is None:
        return db.execute(f"select biz.{name}()").fetchone()[0]
    return db.execute(
        f"select biz.{name}(%s::jsonb)",
        (json.dumps(payload, separators=(",", ":")),),
    ).fetchone()[0]


def response_data(response: dict) -> dict:
    assert response["schema_version"] == 1
    assert response["warnings"] == []
    return response["data"]


@pytest.fixture()
def db():
    name = f"test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"create database {name}")
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{name}"
    connection = None
    try:
        connection = psycopg.connect(dsn, autocommit=True)
        connection.execute(
            """
            create schema if not exists auth;
            create or replace function auth.jwt() returns jsonb
            language sql stable as $$
              select coalesce(nullif(current_setting(
                'request.jwt.claims',true),'')::jsonb,'{}'::jsonb)
            $$;
            create or replace function auth.uid() returns uuid
            language sql stable as $$
              select nullif(coalesce(
                current_setting('request.jwt.claim.sub',true),
                nullif(current_setting('request.jwt.claims',true),'')::jsonb->>'sub'
              ),'')::uuid
            $$;
            """
        )
        assert MIGRATIONS
        for migration in MIGRATIONS:
            connection.execute(migration.read_text(encoding="utf-8"))
        yield connection
    finally:
        if connection is not None:
            connection.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f"drop database {name} with (force)")


def activate_manual_only(db) -> None:
    db.execute(
        """insert into app.members(user_id,role,active,created_by)
           values(%s,'owner',true,%s)""",
        (OWNER, OWNER),
    )
    auth(db)
    for code, value in VALUES.items():
        status = response_data(rpc(db, "get_owner_settings_status"))
        response_data(rpc(db, "save_owner_settings_field", command({
            "field_code": code,
            "state": "value",
            "value": value,
        }, head=status["draft_revision_id"])))
    status = response_data(rpc(db, "get_owner_settings_status"))
    draft = response_data(rpc(db, "get_owner_settings_draft", {
        "schema_version": 1,
        "draft_revision_id": status["draft_revision_id"],
    }))
    review = response_data(rpc(db, "review_owner_settings_draft", command({
        "draft_revision_id": status["draft_revision_id"],
        "fields_sha256": draft["fields_sha256"],
        "review_reason": "합성 Gate D 검토",
    }, head=status["draft_revision_id"])))
    activated = response_data(rpc(db, "activate_owner_settings_draft", command({
        "draft_revision_id": status["draft_revision_id"],
        "review_id": review["review_id"],
        "review_digest": review["review_digest"],
        "activation_reason": "합성 manual_only 활성화",
    }, head=status["active_policy_activation_id"])))
    assert activated["approval_quorum"] == "single_owner_v1"
    assert activated["format_status"] == "manual_only"


def test_manual_only_capability_and_task4_surface_are_exactly_absent(db):
    assert GATE_D == "manual_only"
    activate_manual_only(db)
    capability = response_data(rpc(db, "get_ppl_decision_capabilities"))
    assert capability["initial_format_status"] == "manual_only"
    assert capability["member_state"] == "owner"
    assert capability["can_mutate"] is True

    assert all(not (ROOT / path).exists() for path in TASK4_PATHS)
    db.execute("reset role")
    assert db.execute(
        "select to_regprocedure('biz.approve_ppl_offer_import(jsonb)')"
    ).fetchone()[0] is None
    web_source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted((ROOT / "web/src").rglob("*"))
        if path.is_file()
        and ".test." not in path.name
        and ".spec." not in path.name
    )
    assert "approve_ppl_offer_import" not in web_source
    assert "ppl-offer-import-v1" not in web_source
    api = (ROOT / "docs/domain/ppl-offer-api-v1.md").read_text(encoding="utf-8")
    assert "approve_ppl_offer_import" in api


@pytest.mark.skipif(
    GATE_D == "manual_only",
    reason="Gate D manual_only: Task 4 SKIPPED-NOT-APPLICABLE",
)
def test_manual_csv_xlsx_file_lane_parity_is_not_selected():
    pytest.fail("manual_csv_xlsx is outside the selected Task 6 route")
