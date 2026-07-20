from __future__ import annotations

import json
import uuid

import psycopg
import pytest

from test_ppl_decision_policy import OWNER2
from test_ppl_offer_api_contract import OWNER, add_member, auth, command, reset
from test_ppl_offer_evaluation import _create_private_composite_policy
from test_selling_package_evaluation import _rpc, _seal, _seed_package


READS = (
    "get_selling_package_capabilities",
    "get_selling_package_command_result",
    "list_selling_products",
    "list_selling_case_cards",
    "list_hs_offer_cards",
    "get_selling_package_scenario_requirements",
    "get_selling_package_recommendation",
    "get_selling_package_evidence",
    "get_selling_package_revision_history",
)
RECOMMENDATION_KEYS = {
    "evaluation_batch_id", "selling_case_id", "selling_case_revision_id",
    "formula_version_id", "risk_policy_id", "policy_activation_id",
    "decision_cutoff_at", "snapshot_at", "snapshot_sha256",
    "snapshot_hash_contract", "stale", "winner", "items", "next_cursor",
}
RECOMMENDATION_ITEM_KEYS = {
    "package_evaluation_id", "rank", "hs_offer_revision_id",
    "ppl_offer_revision_id", "ppl_mode", "hs_channel_id", "hs_start",
    "hs_end", "ppl_channel_id", "ppl_program_id", "ppl_start", "ppl_end",
    "ppl_timing_hours", "hs_commission_amount", "hs_fixed_fee",
    "ppl_all_in_cost", "total_committed_cost", "downside_contribution",
    "base_contribution", "upside_contribution", "downside_profit",
    "base_profit", "upside_profit", "required_contribution_to_break_even",
    "scenario_based_quote_ceiling", "manual_policy_action", "reason_codes",
    "missing_fields", "evidence_grade", "tie_break",
}
TIE_BREAK_KEYS = {
    "action_precedence", "base_profit", "downside_profit",
    "total_committed_cost", "hs_start", "hs_offer_revision_id",
    "ppl_offer_revision_id_or_zero",
}
EVIDENCE_ITEM_KEYS = {
    "evidence_item_id", "fact_key", "display_value", "entity_kind",
    "entity_id", "revision_id", "source_ref", "evidence_id",
    "disposition", "reason_code", "cutoff_at", "evidence_grade",
}
HISTORY_ITEM_KEYS = {
    "history_item_id", "kind", "entity_id", "revision_id",
    "supersedes_revision_id", "state", "reason", "actor_id", "recorded_at",
}


def _read(db, name: str, request: dict | None = None) -> dict:
    if request is None:
        envelope = db.execute(f"select biz.{name}()").fetchone()[0]
    else:
        envelope = db.execute(
            f"select biz.{name}(%s::jsonb)",
            (json.dumps(request, separators=(",", ":")),),
        ).fetchone()[0]
    assert set(envelope) == {"schema_version", "data", "warnings"}
    assert envelope["schema_version"] == 1
    assert envelope["warnings"] == []
    return envelope["data"]


def _page(**values) -> dict:
    return {"schema_version": 1, "limit": 50, "after": None, **values}


def _sealed_fixture(
    db, *, policy: tuple[dict, dict, dict], suffix: str = "api", hs_count: int = 2
):
    fixture = _seed_package(
        db, policy=policy, hs_count=hs_count, suffix=suffix
    )
    sealed = _seal(db, fixture)
    return fixture, sealed


def test_capabilities_are_exact_for_owner_viewer_and_nonmember(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    owner = _read(db, "get_selling_package_capabilities")
    assert owner == {
        "contract_id": "selling-package-api-v1",
        "feature_status": "policy_inactive",
        "member_state": "owner",
        "can_read": True,
        "can_mutate": True,
        "ppl_contract_id": "ppl-offer-api-v1",
        "active_formula_version_id": None,
        "active_risk_policy_id": None,
        "active_policy_activation_id": None,
        "owner_ruling_required": True,
    }

    reset(db)
    db.execute(
        "insert into app.members(user_id,role,active,created_by) "
        "values(%s,'viewer',true,%s)",
        (OWNER2, OWNER),
    )
    auth(db, OWNER2)
    viewer = _read(db, "get_selling_package_capabilities")
    assert set(viewer) == set(owner)
    assert (viewer["member_state"], viewer["can_read"], viewer["can_mutate"]) == (
        "viewer", True, False,
    )

    reset(db)
    auth(db, "33333333-3333-4333-8333-333333333333")
    nonmember = _read(db, "get_selling_package_capabilities")
    assert set(nonmember) == set(owner)
    assert nonmember["member_state"] == "nonmember"
    assert nonmember["can_read"] is False
    assert nonmember["can_mutate"] is False


def test_command_recovery_is_closed_lock_protected_and_actor_scoped(db):
    policy = _create_private_composite_policy(db)
    fixture, sealed = _sealed_fixture(
        db, policy=policy, suffix="recovery", hs_count=1
    )
    reset(db)
    request_id, stored = db.execute(
        "select request_id,success_envelope from app.command_receipts "
        "where actor=%s and operation='seal_selling_package_evaluation'",
        (OWNER,),
    ).fetchone()
    auth(db, OWNER)
    applied = _read(db, "get_selling_package_command_result", {
        "schema_version": 1,
        "operation": "seal_selling_package_evaluation",
        "request_id": str(request_id),
    })
    assert set(applied) == {"state", "response"}
    assert applied["state"] == "applied"
    assert applied["response"] == {**stored, "replayed": True}
    assert applied["response"]["data"]["evaluation_batch_id"] == \
        sealed["evaluation_batch_id"]

    absent = _read(db, "get_selling_package_command_result", {
        "schema_version": 1,
        "operation": "create_selling_case",
        "request_id": str(uuid.uuid4()),
    })
    assert absent == {"state": "confirmed_absent", "response": None}

    reset(db)
    auth(db, OWNER2)
    cross_actor = _read(db, "get_selling_package_command_result", {
        "schema_version": 1,
        "operation": "seal_selling_package_evaluation",
        "request_id": str(request_id),
    })
    assert cross_actor == {"state": "confirmed_absent", "response": None}

    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _read(db, "get_selling_package_command_result", {
            "schema_version": 1,
            "operation": "record_ppl_owner_decision",
            "request_id": str(uuid.uuid4()),
        })
    assert "PPL_INVALID_ENUM" in str(exc.value)


def test_product_case_and_hs_cards_have_fixed_shapes_and_bound_cursors(db):
    policy = _create_private_composite_policy(db)
    fixture, _ = _sealed_fixture(db, policy=policy, suffix="cards")
    case_revision = fixture["case"]["selling_case_revision_id"]
    reset(db)
    product_id, product_name = db.execute(
        "select c.product_id,p.name_ko from biz.selling_cases c "
        "join biz.products p on p.id=c.product_id "
        "where c.id=%s",
        (fixture["case"]["selling_case_id"],),
    ).fetchone()
    auth(db, OWNER)

    products = _read(db, "list_selling_products", _page(
        query=product_name, limit=1,
    ))
    assert set(products) == {"snapshot_at", "items", "next_cursor"}
    assert products["items"] == [{
        "product_id": product_id,
        "name_ko": product_name,
        "created_at": products["items"][0]["created_at"],
    }]

    cases = _read(db, "list_selling_case_cards", _page(
        product_id=product_id, query=None,
    ))
    assert set(cases) == {"snapshot_at", "items", "next_cursor"}
    assert len(cases["items"]) == 1
    assert set(cases["items"][0]) == {
        "selling_case_id", "selling_case_revision_id", "case_key",
        "product_id", "product_name_ko", "title", "sale_price",
        "unit_or_set_cost", "available_units", "promotion_description",
        "other_constraints", "decision_deadline", "source_ref",
        "confirmation_reason", "revision_reason", "latest_link_set_id",
        "latest_scenario_set_id", "latest_evaluation_batch_id", "created_at",
    }
    assert cases["items"][0]["selling_case_revision_id"] == case_revision

    first = _read(db, "list_hs_offer_cards", _page(
        selling_case_revision_id=case_revision, state=None, limit=1,
    ))
    assert set(first) == {
        "selling_case_id", "selling_case_revision_id", "snapshot_at",
        "items", "next_cursor",
    }
    assert first["next_cursor"] is not None
    assert set(first["items"][0]) == {
        "hs_offer_id", "hs_offer_revision_id", "selling_case_id",
        "offer_key", "channel_id", "proposed_start", "proposed_end",
        "quote_expiry", "commission_model", "commission_rate", "fixed_fee",
        "per_settled_unit_fee", "settlement_days", "returns_terms",
        "cancellation_terms", "make_good_terms", "inventory_terms",
        "exclusivity_terms", "other_terms", "state",
        "source_document_sha256", "source_ref", "confirmation_reason",
        "revision_reason", "created_at",
    }
    second = _read(db, "list_hs_offer_cards", _page(
        selling_case_revision_id=case_revision, state=None, limit=1,
        after=first["next_cursor"],
    ))
    assert second["next_cursor"] is None
    assert {first["items"][0]["hs_offer_revision_id"],
            second["items"][0]["hs_offer_revision_id"]} == {
        item["hs_offer_revision_id"] for item in fixture["hs"]
    }
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _read(db, "list_hs_offer_cards", _page(
            selling_case_revision_id=case_revision,
            state="confirmed", limit=1, after=first["next_cursor"],
        ))
    assert "PPL_INVALID_CURSOR" in str(exc.value)


def test_requirements_recommendation_and_evidence_share_exact_identity(db):
    policy = _create_private_composite_policy(db)
    fixture, sealed = _sealed_fixture(
        db, policy=policy, suffix="read_identity"
    )
    case_revision = fixture["case"]["selling_case_revision_id"]
    requirements = _read(db, "get_selling_package_scenario_requirements", _page(
        selling_case_revision_id=case_revision,
    ))
    assert set(requirements) == {
        "feature_status", "formula_version_id", "risk_policy_id",
        "policy_activation_id", "snapshot_at", "items", "next_cursor",
    }
    assert requirements["feature_status"] == "active"
    assert len(requirements["items"]) == 3
    for item in requirements["items"]:
        assert set(item) == {
            "candidate_ref", "hs_offer_revision_id", "ppl_offer_revision_id",
            "ppl_mode", "rules",
        }
        assert item["rules"]
        assert set(item["rules"][0]) == {
            "formula_rule_id", "metric_code", "unit_code", "input_allowed",
            "blocked_reason_code",
        }

    recommendation = _read(db, "get_selling_package_recommendation", _page(
        evaluation_batch_id=sealed["evaluation_batch_id"], limit=2,
    ))
    assert set(recommendation) == RECOMMENDATION_KEYS
    assert recommendation["snapshot_hash_contract"] == "pg-jsonb-text-v1"
    assert recommendation["stale"] is False
    assert recommendation["winner"] is not None
    assert set(recommendation["winner"]) == {
        "package_evaluation_id", "rank", "hs_offer_revision_id",
        "ppl_offer_revision_id", "ppl_mode", "manual_policy_action",
    }
    assert recommendation["next_cursor"] is not None
    for item in recommendation["items"]:
        assert set(item) == RECOMMENDATION_ITEM_KEYS
        assert set(item["tie_break"]) == TIE_BREAK_KEYS
        assert isinstance(item["reason_codes"], list)
        assert isinstance(item["missing_fields"], list)
    winner_id = recommendation["winner"]["package_evaluation_id"]
    winner = next(
        item for item in recommendation["items"]
        if item["package_evaluation_id"] == winner_id
    )
    assert recommendation["winner"]["rank"] == winner["rank"]

    recommendation_page_2 = _read(
        db, "get_selling_package_recommendation", _page(
            evaluation_batch_id=sealed["evaluation_batch_id"], limit=2,
            after=recommendation["next_cursor"],
        ),
    )
    page_1_ids = {
        item["package_evaluation_id"] for item in recommendation["items"]
    }
    page_2_ids = {
        item["package_evaluation_id"]
        for item in recommendation_page_2["items"]
    }
    reset(db)
    persisted_ids = {
        row[0] for row in db.execute(
            "select id from decision.selling_package_evaluations "
            "where evaluation_batch_id=%s",
            (sealed["evaluation_batch_id"],),
        ).fetchall()
    }
    auth(db, OWNER)
    assert page_1_ids.isdisjoint(page_2_ids)
    assert page_1_ids | page_2_ids == persisted_ids
    assert recommendation_page_2["next_cursor"] is None

    evidence_sections = {}
    for section in (
        "input_bindings", "hs_terms", "ppl_terms", "constraints",
        "scenarios", "historical_shadow", "calculation", "ranking",
    ):
        evidence = _read(db, "get_selling_package_evidence", _page(
            evaluation_batch_id=sealed["evaluation_batch_id"],
            package_evaluation_id=winner_id,
            section=section,
        ))
        assert set(evidence) == {
            "evaluation_batch_id", "package_evaluation_id", "section",
            "snapshot_at", "items", "next_cursor",
        }
        assert evidence["evaluation_batch_id"] == sealed["evaluation_batch_id"]
        assert evidence["package_evaluation_id"] == winner_id
        assert all(set(item) == EVIDENCE_ITEM_KEYS for item in evidence["items"])
        evidence_sections[section] = evidence["items"]
        if section == "historical_shadow":
            assert evidence["items"] == []
        if section in {"hs_terms", "scenarios", "calculation", "ranking"}:
            assert evidence["items"]

    assert winner["hs_offer_revision_id"] in {
        item["revision_id"] for item in evidence_sections["hs_terms"]
    }
    if winner["ppl_offer_revision_id"] is None:
        assert evidence_sections["ppl_terms"] == []
    else:
        assert winner["ppl_offer_revision_id"] in {
            item["revision_id"] for item in evidence_sections["ppl_terms"]
        }
    assert str(winner["rank"]) in {
        item["display_value"] for item in evidence_sections["ranking"]
    }

    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _read(db, "get_selling_package_evidence", _page(
            evaluation_batch_id=sealed["evaluation_batch_id"],
            package_evaluation_id=999999,
            section="ranking",
        ))
    assert "PPL_SCOPE_MISMATCH" in str(exc.value)


@pytest.mark.parametrize(
    ("name", "payload"),
    [
        ("get_selling_package_command_result", {
            "schema_version": 1, "operation": "create_selling_case",
            "request_id": "11111111-1111-4111-8111-111111111111",
        }),
        ("list_selling_products", _page(query=None)),
        ("list_selling_case_cards", _page(product_id=None, query=None)),
        ("list_hs_offer_cards", _page(selling_case_revision_id=1, state=None)),
        ("get_selling_package_scenario_requirements", _page(
            selling_case_revision_id=1,
        )),
        ("get_selling_package_recommendation", _page(evaluation_batch_id=1)),
        ("get_selling_package_evidence", _page(
            evaluation_batch_id=1, package_evaluation_id=None,
            section="historical_shadow",
        )),
        ("get_selling_package_revision_history", _page(
            selling_case_id=1, kind="selling_case",
        )),
    ],
)
def test_every_request_read_rejects_extra_keys_before_data_access(db, name, payload):
    add_member(db, OWNER)
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _read(db, name, {**payload, "extra": True})
    assert "PPL_UNKNOWN_FIELD" in str(exc.value)


def test_revision_history_is_normalized_for_all_six_kinds(db):
    policy = _create_private_composite_policy(db)
    fixture, sealed = _sealed_fixture(
        db, policy=policy, suffix="history", hs_count=1
    )
    reset(db)
    winner_id = db.execute(
        "select winner_package_evaluation_id "
        "from decision.selling_package_evaluation_batches where id=%s",
        (sealed["evaluation_batch_id"],),
    ).fetchone()[0]
    auth(db, OWNER)
    _rpc(db, "record_selling_package_owner_decision", command({
        "selling_case_id": fixture["case"]["selling_case_id"],
        "selling_case_revision_id": fixture["case"]["selling_case_revision_id"],
        "evaluation_batch_id": sealed["evaluation_batch_id"],
        "package_evaluation_id": winner_id,
        "owner_action": "test",
        "reason": "합성 API 이력 확인",
    }, head=sealed["evaluation_batch_id"]))

    for kind in (
        "selling_case", "hs_offer", "candidate_links", "scenario",
        "evaluation", "owner_decision",
    ):
        history = _read(db, "get_selling_package_revision_history", _page(
            selling_case_id=fixture["case"]["selling_case_id"], kind=kind,
        ))
        assert set(history) == {
            "selling_case_id", "kind", "snapshot_at", "items", "next_cursor",
        }
        assert history["kind"] == kind
        assert history["items"]
        assert all(set(item) == HISTORY_ITEM_KEYS for item in history["items"])
        assert all(item["kind"] == kind for item in history["items"])
