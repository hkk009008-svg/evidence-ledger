from __future__ import annotations

import concurrent.futures
import copy
import json
import os
import re
import sys
import uuid
from pathlib import Path

import psycopg
import pytest


OWNER = "11111111-1111-4111-8111-111111111111"
VIEWER = "22222222-2222-4222-8222-222222222222"
NONMEMBER = "33333333-3333-4333-8333-333333333333"
REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_ROOT = REPO_ROOT / ".superpowers/sdd/ppl-offer-decision-m1"

FIELD_VALUES = {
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

CONSTRAINTS = (
    "inventory_available",
    "timing_operationally_usable",
    "regulatory_approved",
    "target_audience_fit",
    "price_promotion_compatible",
    "competing_promotion_clear",
    "category_exclusivity_clear",
    "required_deliverables_complete",
    "make_good_refund_adequate",
    "outcome_measurable",
)


def cmd(body: dict, *, head: int | None = None,
        request_id: str | None = None) -> dict:
    return {
        "schema_version": 1,
        "request_id": request_id or str(uuid.uuid4()),
        "expected_head_id": head,
        "body": body,
    }


def auth(db, user_id: str) -> None:
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (user_id,))
    db.execute(
        "select set_config('request.jwt.claims',%s,false)",
        (json.dumps({"sub": user_id, "email": "synthetic@example.test"}),),
    )


def reset_auth(db) -> None:
    db.execute("reset role")
    db.execute("select set_config('request.jwt.claim.sub','',false)")
    db.execute("select set_config('request.jwt.claims','',false)")


def rpc(db, operation: str, payload: dict | None = None) -> dict:
    if payload is None:
        response = db.execute(f"select biz.{operation}()").fetchone()[0]
    else:
        response = db.execute(
            f"select biz.{operation}(%s::jsonb)",
            (json.dumps(payload, ensure_ascii=False, separators=(",", ":")),),
        ).fetchone()[0]
    return response


def data(envelope: dict, *, command: bool = True) -> dict:
    expected = (
        {"schema_version", "request_id", "replayed", "data", "warnings"}
        if command
        else {"schema_version", "data", "warnings"}
    )
    assert set(envelope) == expected
    assert envelope["schema_version"] == 1
    assert envelope["warnings"] == []
    return envelope["data"]


def seed_references(db) -> dict:
    reset_auth(db)
    channel_ids = [
        db.execute(
            "insert into biz.channels(code,name_ko) values(%s,%s) returning id",
            (code, name),
        ).fetchone()[0]
        for code, name in (("SYN1", "합성 채널 1"), ("SYN2", "합성 채널 2"))
    ]
    product_ids = [
        db.execute(
            "insert into biz.products(name_ko) values(%s) returning id",
            (name,),
        ).fetchone()[0]
        for name in ("합성 상품 1", "합성 상품 2")
    ]
    show_ids = [
        db.execute(
            "insert into biz.tv_shows(name_ko,broadcaster_ko) values(%s,%s) returning id",
            (name, "합성 채널 1"),
        ).fetchone()[0]
        for name in ("합성 프로그램 1", "합성 프로그램 2")
    ]
    slot_ids = [
        db.execute(
            """insert into biz.broadcast_slots(
                 broadcast_date,start_time,channel_id,product_id,
                 commission_model,source,source_ref,entered_by)
               values('2099-12-01',%s,%s,%s,'정률','form',%s,'합성 소유자')
               returning id""",
            (f"{10 + index:02d}:00", channel_ids[0], product_ids[0],
             f"synthetic://slot/{index + 1}"),
        ).fetchone()[0]
        for index in range(2)
    ]
    auth(db, OWNER)
    return {
        "channel_ids": channel_ids,
        "product_ids": product_ids,
        "show_ids": show_ids,
        "slot_ids": slot_ids,
    }


def vendor_choice(db, refs: dict) -> tuple[dict, dict]:
    vendor = data(rpc(db, "create_ppl_vendor", cmd({
        "vendor_key": "vendor_m1_acceptance",
        "name_ko": "합성 공급자",
        "vendor_type": "other",
        "contact_note": None,
        "source_ref": "synthetic://vendor/m1",
        "confirmation_reason": "합성 공급자 확인",
    })))
    choice = data(rpc(db, "create_ppl_choice_set", cmd({
        "choice_set_key": "choice_m1_acceptance",
        "vendor_id": vendor["vendor_id"],
        "product_id": refs["product_ids"][0],
        "title": "합성 PPL 선택",
        "objective": "direct_sales",
        "target_window_start": "2099-12-01T01:00:00Z",
        "target_window_end": "2099-12-02T01:00:00Z",
        "decision_deadline": "2099-11-30T01:00:00Z",
        "choice_set_budget_amount": "3000",
        "downside_limit_amount": "1000",
        "experimental_allowed": True,
        "target_audience_description": "합성 대상",
        "source_ref": "synthetic://choice/m1",
        "confirmation_reason": "합성 선택 확인",
        "targets": [{
            "client_ref": "target_m1",
            "slot_id": refs["slot_ids"][0],
            "window_label": None,
            "weight": "1",
            "primary_target": True,
            "commission_model_assumption": None,
            "source_ref": "synthetic://target/m1",
            "confirmation_reason": "합성 대상 확인",
        }],
    })))
    return vendor, choice


def _offer_body(refs: dict, choice: dict, index: int) -> dict:
    suffix = str(index)
    return {
        "mode": "create",
        "choice_set_id": choice["choice_set_id"],
        "option_id": None,
        "offer_revision_id": None,
        "option_key": f"option_m1_{suffix}",
        "quote_expiry": "2099-12-31",
        "source_quoted_amount": "50",
        "quoted_base_amount": "50",
        "quote_vat_basis": "not_applicable",
        "quoted_vat_amount": "0",
        "nonrecoverable_vat_amount": "0",
        "agency_fee": "0",
        "production_cost": "0",
        "other_cost": "0",
        "currency": "KRW",
        "state": "confirmed",
        "source_document_sha256": None,
        "source_ref": f"synthetic://offer/{suffix}",
        "revision_reason": "합성 제안 확인",
        "deliverables": [{
            "client_ref": f"deliverable_m1_{suffix}",
            "channel_id": refs["channel_ids"][0],
            "program": {
                "mode": "canonical",
                "program_id": refs["show_ids"][0],
                "raw_title": None,
                "reason": None,
            },
            "proposed_air_start": "2099-12-01T01:00:00Z",
            "proposed_air_end": "2099-12-01T02:00:00Z",
            "placement_mode": "studio",
            "integration_level": "demonstration",
            "duration_seconds": 60,
            "exposure_count": 1,
            "product_used_by_cast": True,
            "brand_name_spoken": True,
            "close_up_guaranteed": True,
            "category_exclusivity": None,
            "replay_included": False,
            "ott_included": False,
            "online_clip_included": False,
            "clip_usage_rights": None,
            "make_good_terms": "합성 보완",
            "cancellation_terms": "합성 취소",
            "guarantee_text": "합성 보장",
            "notes": "합성 제공 항목",
        }],
        "constraint_facts": [{
            "constraint_code": code,
            "value": "pass",
            "scope_type": "offer",
            "target_id": None,
            "deliverable_client_ref": None,
            "source_ref": f"synthetic://constraint/{suffix}/{code}",
            "confirmation_reason": "합성 제약 확인",
        } for code in CONSTRAINTS],
    }


def create_offers(db, refs: dict, choice: dict) -> list[dict]:
    created = []
    for index in range(1, 4):
        body = _offer_body(refs, choice, index)
        created.append({
            "body": body,
            "data": data(rpc(db, "record_ppl_offer_revision", cmd(body))),
        })
    return created


def _owner_status(db) -> dict:
    return data(rpc(db, "get_owner_settings_status"), command=False)


def activate_synthetic_policy(db) -> dict:
    for field_code, value in FIELD_VALUES.items():
        status = _owner_status(db)
        data(rpc(db, "save_owner_settings_field", cmd({
            "field_code": field_code,
            "state": "value",
            "value": value,
        }, head=status["draft_revision_id"])))
    status = _owner_status(db)
    assert status["draft_state"] == "complete"
    draft = data(rpc(db, "get_owner_settings_draft", {
        "schema_version": 1,
        "draft_revision_id": status["draft_revision_id"],
    }), command=False)
    review = data(rpc(db, "review_owner_settings_draft", cmd({
        "draft_revision_id": status["draft_revision_id"],
        "fields_sha256": draft["fields_sha256"],
        "review_reason": "합성 설정 검토",
    }, head=status["draft_revision_id"])))
    activated = data(rpc(db, "activate_owner_settings_draft", cmd({
        "draft_revision_id": status["draft_revision_id"],
        "review_id": review["review_id"],
        "review_digest": review["review_digest"],
        "activation_reason": "합성 단일 소유자 활성화",
    }, head=status["active_policy_activation_id"])))
    assert activated["approval_quorum"] == "single_owner_v1"
    assert activated["format_status"] == "manual_only"
    return activated


def record_scenario(db, choice: dict, offer: dict) -> dict:
    requirements = data(rpc(db, "get_ppl_scenario_requirements", {
        "schema_version": 1,
        "choice_set_revision_id": choice["choice_set_revision_id"],
        "offer_revision_id": offer["offer_revision_id"],
        "limit": 50,
        "after": None,
    }), command=False)
    assert requirements["feature_status"] == "active"
    assert requirements["scenario_mode"] == "target_lines"
    assert requirements["next_cursor"] is None
    [requirement] = requirements["items"]
    assert requirement["target_id"] == choice["target_ids"][0]["target_id"]
    assert requirement["input_allowed"] is True
    assert requirement["blocked_reason_code"] is None
    baseline = f"baseline_{offer['offer_revision_id']}"
    return data(rpc(db, "record_ppl_manual_scenarios", cmd({
        "choice_set_revision_id": choice["choice_set_revision_id"],
        "offer_revision_id": offer["offer_revision_id"],
        "formula_version_id": requirements["formula_version_id"],
        "scenario_mode": requirements["scenario_mode"],
        "uncertainty_rationale": "합성 불확실성",
        "baselines": [{
            "client_ref": baseline,
            "target_id": requirement["target_id"],
            "formula_rule_id": requirement["rule_id"],
            "counterfactual_method": requirements["counterfactual_method"],
            "metric_code": requirement["metric_code"],
            "unit_code": requirement["unit_code"],
            "source_ref": f"synthetic://baseline/{offer['offer_revision_id']}",
            "assumption_rationale": "합성 기준선",
        }],
        "values": [{
            "baseline_client_ref": baseline,
            "scenario": scenario,
            "value": value,
        } for scenario, value in (
            ("downside", "900"), ("base", "1200"), ("upside", "1500")
        )],
        "confirmation_reason": "합성 시나리오 확인",
    }, head=offer["offer_revision_id"])))


def exhaust_read(db, operation: str, request: dict,
                 identity_key: str) -> tuple[list[dict], dict]:
    current = {**request, "limit": 1, "after": None}
    items: list[dict] = []
    identities: set[object] = set()
    stable_header: dict | None = None
    for _ in range(256):
        page = data(rpc(db, operation, current), command=False)
        header = {key: value for key, value in page.items()
                  if key not in {"items", "next_cursor"}}
        if stable_header is None:
            stable_header = header
        else:
            assert header == stable_header
        assert len(page["items"]) <= 1
        for item in page["items"]:
            identity = item[identity_key]
            assert identity not in identities
            identities.add(identity)
            items.append(item)
        cursor = page["next_cursor"]
        if cursor is None:
            assert stable_header is not None
            return items, stable_header
        current = {**current, "after": cursor}
    raise AssertionError(f"{operation} pagination did not terminate")


def write_artifact(comparison_response: dict) -> None:
    output = os.environ.get("PPL_E2E_OUTPUT")
    if output is None:
        return
    path = Path(output)
    assert path.is_absolute()
    assert not path.exists()
    assert not path.is_symlink()
    lexical_root = ARTIFACT_ROOT
    assert lexical_root.is_absolute()
    assert not lexical_root.is_symlink()
    root = lexical_root.resolve(strict=True)
    assert root == lexical_root
    lexical_path = Path(os.path.abspath(path))
    assert lexical_path == path
    assert path.parent == lexical_root or lexical_root in path.parent.parents
    parent = path.parent.resolve(strict=True)
    assert parent == root or root in parent.parents
    cursor = path.parent
    while cursor != root:
        assert not cursor.is_symlink()
        cursor = cursor.parent
    payload = {
        "artifact_schema_version": 1,
        "contract_version": "ppl-offer-api-v1",
        "source": "synthetic_db_e2e",
        "comparison_response": comparison_response,
    }
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, ensure_ascii=False, sort_keys=True,
                  separators=(",", ":"))
        stream.write("\n")


def _dsn(db) -> str:
    name = db.info.dbname
    assert re.fullmatch(r"test_[0-9a-f]{12}", name)
    return f"postgresql://postgres:postgres@127.0.0.1:54322/{name}"


def _decision_payload(batch: dict, item: dict, request_id: str) -> dict:
    action = {
        "BUY": "accept_buy",
        "TEST": "accept_test",
        "NEGOTIATE": "negotiate",
        "SKIP": "decline",
        "NEEDS_INFO": "request_info",
    }[item["manual_policy_action"]]
    return cmd({
        "evaluation_batch_id": batch["evaluation_batch_id"],
        "offer_evaluation_id": item["offer_evaluation_id"],
        "offer_revision_id": item["offer_revision_id"],
        "owner_action": action,
        "reason": "합성 소유자 결정",
    }, head=batch["evaluation_batch_id"], request_id=request_id)


def test_complete_public_rpc_milestone_is_synthetic_and_one_owner(db):
    db.execute(
        """insert into app.members(user_id,role,active,created_by)
           values(%s,'owner',true,%s)""",
        (OWNER, OWNER),
    )
    assert db.execute(
        """select count(*),count(*) filter(where role='owner')
             from app.members where active"""
    ).fetchone() == (1, 1)
    auth(db, OWNER)

    refs = seed_references(db)
    vendor, choice = vendor_choice(db, refs)
    offers = create_offers(db, refs, choice)
    reset_auth(db)
    assert db.execute("select count(*) from biz.vendors").fetchone()[0] == 1
    assert db.execute("select count(*) from biz.ppl_choice_sets").fetchone()[0] == 1
    assert db.execute("select count(*) from biz.ppl_offer_options").fetchone()[0] == 3
    assert db.execute("select count(*) from biz.ppl_offer_revisions").fetchone()[0] == 3

    auth(db, OWNER)
    activated = activate_synthetic_policy(db)
    assert activated["approval_quorum"] == "single_owner_v1"
    for offer in offers:
        record_scenario(db, choice, offer["data"])

    seal_request_id = str(uuid.uuid4())
    seal_command = cmd({
        "choice_set_id": choice["choice_set_id"],
        "choice_set_revision_id": choice["choice_set_revision_id"],
    }, head=choice["choice_set_revision_id"], request_id=seal_request_id)
    first = rpc(db, "seal_ppl_offer_evaluation", seal_command)
    replay = rpc(db, "seal_ppl_offer_evaluation", seal_command)
    assert first["replayed"] is False and replay["replayed"] is True
    assert replay["data"] == first["data"]
    first_batch = data(first)
    assert len(first_batch["items"]) == 3

    recovered = data(rpc(db, "get_ppl_command_result", {
        "schema_version": 1,
        "operation": "seal_ppl_offer_evaluation",
        "request_id": seal_request_id,
    }), command=False)
    assert recovered["state"] == "applied"
    assert recovered["response"] == replay
    absent_id = str(uuid.uuid4())
    assert data(rpc(db, "get_ppl_command_result", {
        "schema_version": 1,
        "operation": "seal_ppl_offer_evaluation",
        "request_id": absent_id,
    }), command=False) == {"state": "confirmed_absent", "response": None}

    reset_auth(db)
    batch_id = first_batch["evaluation_batch_id"]
    cutoff, snapshot_sha256 = db.execute(
        """select decision_cutoff_at,snapshot_sha256
             from decision.evaluation_batches where id=%s""",
        (batch_id,),
    ).fetchone()
    assert db.execute("select count(*) from decision.evaluation_batches").fetchone()[0] == 1
    assert db.execute(
        """select count(*) from trust.evidence
            where kind='ppl_offer_evaluation'
              and payload->>'evaluation_batch_id'=%s""",
        (str(batch_id),),
    ).fetchone()[0] == 1

    auth(db, OWNER)
    original = offers[0]
    revised_body = copy.deepcopy(original["body"])
    revised_body.update({
        "mode": "revise",
        "option_id": original["data"]["option_id"],
        "offer_revision_id": original["data"]["offer_revision_id"],
        "source_quoted_amount": "51",
        "quoted_base_amount": "51",
        "revision_reason": "합성 후속 제안",
    })
    revised = data(rpc(db, "record_ppl_offer_revision", cmd(
        revised_body, head=original["data"]["offer_revision_id"],
    )))
    assert revised["revision_no"] == 2
    assert db.execute(
        "select count(*) from biz.ppl_offer_revisions"
    ).fetchone()[0] == 4
    current_head = db.execute(
        """select r.id
             from biz.ppl_offer_revisions r
            where r.option_id=%s
              and not exists(
                    select 1 from biz.ppl_offer_revisions successor
                     where successor.supersedes_id=r.id)
        """,
        (original["data"]["option_id"],),
    ).fetchone()[0]
    assert current_head == revised["offer_revision_id"]

    reset_auth(db)
    historical = db.execute(
        "select decision._seal_ppl_offer_evaluation_at(%s,%s,%s,%s)",
        (choice["choice_set_id"], choice["choice_set_revision_id"], cutoff, OWNER),
    ).fetchone()[0]
    assert historical["snapshot_sha256"] == snapshot_sha256
    assert {item["offer_revision_id"] for item in historical["items"]} == {
        offer["data"]["offer_revision_id"] for offer in offers
    }

    auth(db, OWNER)
    stale_payload = _decision_payload(
        first_batch, first_batch["items"][0], str(uuid.uuid4())
    )
    with pytest.raises(psycopg.errors.RaiseException) as stale_error:
        rpc(db, "record_ppl_owner_decision", stale_payload)
    assert "PPL_STALE_EVALUATION" in str(stale_error.value)

    record_scenario(db, choice, revised)
    resealed = data(rpc(db, "seal_ppl_offer_evaluation", cmd({
        "choice_set_id": choice["choice_set_id"],
        "choice_set_revision_id": choice["choice_set_revision_id"],
    }, head=choice["choice_set_revision_id"])))
    assert len(resealed["items"]) == 3
    resealed_revision_ids = {
        item["offer_revision_id"] for item in resealed["items"]
    }
    assert revised["offer_revision_id"] in resealed_revision_ids
    assert original["data"]["offer_revision_id"] not in resealed_revision_ids
    assert all(item["manual_policy_action"] in {
        "BUY", "TEST", "NEGOTIATE", "SKIP", "NEEDS_INFO"
    } for item in resealed["items"])

    eligible = [item for item in resealed["items"]
                if item["manual_policy_action"] in {"BUY", "TEST"}]
    assert len(eligible) >= 2
    decision_payloads = [
        _decision_payload(resealed, item, str(uuid.uuid4()))
        for item in eligible[:2]
    ]
    for payload in decision_payloads:
        reset_auth(db)
        auth(db, OWNER)
        db.execute("begin")
        try:
            probe = data(rpc(db, "record_ppl_owner_decision", payload))
            assert probe["booking"] is not None
        finally:
            db.execute("rollback")

    def decide(payload: dict):
        try:
            with psycopg.connect(_dsn(db), autocommit=True) as connection:
                auth(connection, OWNER)
                return rpc(connection, "record_ppl_owner_decision", payload), None
        except psycopg.Error as error:
            return None, error.diag.message_primary

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(decide, decision_payloads))
    winners = [result for result, error in outcomes if result is not None]
    failures = [error for result, error in outcomes if result is None]
    assert len(winners) == 1
    assert failures == ["PPL_STALE_EVALUATION"]
    winner = data(winners[0])
    assert winner["booking"] is not None

    reset_auth(db)
    booking_count, committed_amount = db.execute(
        "select count(*),coalesce(sum(committed_amount),0) from biz.ppl_bookings"
    ).fetchone()
    assert booking_count == 1 and committed_amount <= 3000
    auth(db, OWNER)
    winning_payload = next(
        payload for payload, outcome in zip(decision_payloads, outcomes, strict=True)
        if outcome[0] is not None
    )
    assert rpc(db, "record_ppl_owner_decision", winning_payload)["replayed"] is True

    reference_items, _ = exhaust_read(db, "list_ppl_reference_data", {
        "schema_version": 1,
        "kind": "channel",
        "filters": {"query": None, "channel_id": None},
    }, "id")
    assert len(reference_items) == 2
    requirement_items, _ = exhaust_read(db, "get_ppl_scenario_requirements", {
        "schema_version": 1,
        "choice_set_revision_id": choice["choice_set_revision_id"],
        "offer_revision_id": revised["offer_revision_id"],
    }, "target_id")
    assert len(requirement_items) == 1
    card_items, _ = exhaust_read(db, "list_ppl_choice_set_cards", {
        "schema_version": 1,
        "statuses": None,
    }, "choice_set_id")
    assert len(card_items) == 1
    comparison_items, _ = exhaust_read(db, "get_ppl_offer_comparison", {
        "schema_version": 1,
        "evaluation_batch_id": resealed["evaluation_batch_id"],
    }, "offer_evaluation_id")
    assert len(comparison_items) == 3
    evidence_items, _ = exhaust_read(db, "get_ppl_offer_evidence", {
        "schema_version": 1,
        "evaluation_batch_id": resealed["evaluation_batch_id"],
        "section": "input_bindings",
    }, "id")
    assert evidence_items
    history_items, _ = exhaust_read(db, "get_ppl_revision_history", {
        "schema_version": 1,
        "entity_type": "offer",
        "entity_id": revised["option_id"],
    }, "id")
    assert len(history_items) == 2

    final_comparison = rpc(db, "get_ppl_offer_comparison", {
        "schema_version": 1,
        "evaluation_batch_id": resealed["evaluation_batch_id"],
        "limit": 50,
        "after": None,
    })
    assert len(final_comparison["data"]["items"]) == 3
    assert final_comparison["data"]["next_cursor"] is None

    reset_auth(db)
    assert db.execute("select count(*) from biz.ppl_placements").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.ppl_allocations").fetchone()[0] == 0
    assert db.execute(
        "select to_regclass('biz.ppl_outcomes'),to_regclass('biz.ppl_providers')"
    ).fetchone() == (None, None)

    auth(db, NONMEMBER)
    capabilities = data(rpc(db, "get_ppl_decision_capabilities"), command=False)
    assert capabilities["member_state"] == "nonmember"
    assert capabilities["can_read"] is False
    assert capabilities["can_mutate"] is False
    assert capabilities["can_approve_policy"] is False
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        rpc(db, "list_ppl_choice_set_cards", {
            "schema_version": 1, "statuses": None, "limit": 1, "after": None,
        })
    reset_auth(db)
    auth(db, OWNER)
    write_artifact(final_comparison)


def test_viewer_capability_uses_one_owner_and_one_viewer(
    db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    db.execute(
        """insert into app.members(user_id,role,active,created_by)
           values(%s,'owner',true,%s),(%s,'viewer',true,%s)""",
        (OWNER, OWNER, VIEWER, OWNER),
    )
    assert db.execute(
        """select count(*),count(*) filter(where role='owner'),
                  count(*) filter(where role='viewer')
             from app.members where active"""
    ).fetchone() == (2, 1, 1)
    auth(db, VIEWER)
    capability = data(rpc(db, "get_ppl_decision_capabilities"), command=False)
    assert capability["member_state"] == "viewer"
    assert capability["can_read"] is True
    assert capability["can_mutate"] is False
    assert capability["can_approve_policy"] is False

    physical_root = tmp_path / "outside"
    physical_root.mkdir()
    lexical_root = tmp_path / "ignored-root"
    lexical_root.symlink_to(physical_root, target_is_directory=True)
    output_dir = physical_root / "run"
    output_dir.mkdir()
    monkeypatch.setattr(sys.modules[__name__], "ARTIFACT_ROOT", lexical_root)
    monkeypatch.setenv("PPL_E2E_OUTPUT", str(output_dir / "e2e.json"))
    with pytest.raises(AssertionError):
        write_artifact({"schema_version": 1, "data": {}, "warnings": []})
