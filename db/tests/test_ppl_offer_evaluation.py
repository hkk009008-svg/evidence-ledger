from __future__ import annotations

import concurrent.futures
import copy
import dataclasses
import hashlib
import json
import threading
import re
import sys
import time
import uuid
from pathlib import Path

import psycopg
import pytest

IMPORT_DIR = Path(__file__).resolve().parents[2] / "import"
if str(IMPORT_DIR) not in sys.path:
    sys.path.insert(0, str(IMPORT_DIR))
import run_import  # noqa: E402

from test_ppl_decision_policy import OWNER2, formula_body, risk_body
from test_ppl_offer_api_contract import (
    OWNER, _db_dsn, _wait_for_advisory_wait,
    add_member, auth, command, reset,
)
from test_ppl_offer_write_path import _choice_body, _create_vendor, _seed_refs

FIXED_CONSTRAINTS = (
    "inventory_available", "timing_operationally_usable", "regulatory_approved",
    "target_audience_fit", "price_promotion_compatible",
    "competing_promotion_clear", "category_exclusivity_clear",
    "required_deliverables_complete", "make_good_refund_adequate",
    "outcome_measurable",
)

SUPPORTED_PACKAGE_ALLOCATION_MODE = (
    "campaign_level_action_no_target_break_even"
)

PRIVATE_ACTION_TABLE = (
    {"precedence": 1, "condition_code": "needs_info_required",
     "comparison": "is_true", "threshold_source": None,
     "action": "NEEDS_INFO"},
    {"precedence": 2, "condition_code": "hard_skip_required",
     "comparison": "is_true", "threshold_source": None, "action": "SKIP"},
    {"precedence": 3, "condition_code": "buy_eligible",
     "comparison": "is_true", "threshold_source": None, "action": "BUY"},
    {"precedence": 4, "condition_code": "test_eligible",
     "comparison": "is_true", "threshold_source": None, "action": "TEST"},
    {"precedence": 5, "condition_code": "negotiate_eligible",
     "comparison": "is_true", "threshold_source": None,
     "action": "NEGOTIATE"},
    {"precedence": 6, "condition_code": "always",
     "comparison": "is_true", "threshold_source": None, "action": "SKIP"},
)


@dataclasses.dataclass(frozen=True)
class EngineCase:
    name: str
    formula_patch: dict[str, object]
    risk_patch: dict[str, object]
    offer_patch: dict[str, object]
    scenario_values: tuple[str, str, str]
    expected_item: dict[str, object]


GATE_B_CASES: tuple[EngineCase, ...] = (
    EngineCase(
        name="synthetic_linear_rate",
        formula_patch={}, risk_patch={}, offer_patch={},
        scenario_values=("900", "1200", "1500"),
        expected_item={
            "quoted_base_amount":"1000", "all_in_cost":"1000",
            "downside_contribution":"90", "base_contribution":"120",
            "upside_contribution":"150", "downside_profit":"-910",
            "base_profit":"-880", "upside_profit":"-850",
            "downside_loss":"910",
            "required_contribution_to_break_even":"1000",
            "break_even_incremental_settled_sales":"10000",
            "break_even_incremental_settled_units":None,
            "scenario_based_quote_ceiling":"90",
            "manual_policy_action":"TEST", "probability_of_profit":None,
            "quantile_low":None, "quantile_high":None,
        },
    ),
    EngineCase(
        name="synthetic_threshold_pre_round",
        formula_patch={"rules":[{
            **formula_body()["rules"][0], "threshold_basis":"pre_round",
        }]},
        risk_patch={
            "downside_limit_amount":"99",
            "action_truth_table":[
                {"precedence":1,"condition_code":"downside_loss",
                 "comparison":"gt","threshold_source":"effective_downside_limit",
                 "action":"SKIP"},
                {"precedence":2,"condition_code":"calculation_available",
                 "comparison":"is_true","threshold_source":None,"action":"TEST"},
            ],
        },
        offer_patch={"quoted_base_amount":"100", "source_quoted_amount":"100"},
        scenario_values=("6", "6", "6"),
        expected_item={
            "downside_contribution":"1", "downside_loss":"99",
            "manual_policy_action":"SKIP",
        },
    ),
    EngineCase(
        name="synthetic_threshold_post_round",
        formula_patch={"rules":[{
            **formula_body()["rules"][0], "threshold_basis":"post_round",
        }]},
        risk_patch={
            "downside_limit_amount":"99",
            "action_truth_table":[
                {"precedence":1,"condition_code":"downside_loss",
                 "comparison":"gt","threshold_source":"effective_downside_limit",
                 "action":"SKIP"},
                {"precedence":2,"condition_code":"calculation_available",
                 "comparison":"is_true","threshold_source":None,"action":"TEST"},
            ],
        },
        offer_patch={"quoted_base_amount":"100", "source_quoted_amount":"100"},
        scenario_values=("6", "6", "6"),
        expected_item={
            "downside_contribution":"1", "downside_loss":"99",
            "manual_policy_action":"TEST",
        },
    ),
    EngineCase(
        name="synthetic_zero_not_curable",
        formula_patch={},
        risk_patch={"action_truth_table":[
            {"precedence":1,"condition_code":"no_quote_curable_path",
             "comparison":"is_true","threshold_source":None,"action":"SKIP"},
            {"precedence":2,"condition_code":"calculation_available",
             "comparison":"is_true","threshold_source":None,"action":"NEGOTIATE"},
        ]},
        offer_patch={}, scenario_values=("0", "0", "0"),
        expected_item={
            "scenario_based_quote_ceiling":"0", "manual_policy_action":"SKIP",
        },
    ),
    EngineCase(
        name="synthetic_direct_unweighted",
        formula_patch={
            "package_allocation_mode":"direct_campaign_total",
            "scenario_mode":"direct_campaign_contribution",
            "rules":[{
                "rule_key":"rule_direct","commission_model":None,
                "formula_kind":"direct_campaign_contribution",
                "metric_code":"synthetic_metric","unit_code":"krw",
                "rate":None,"contribution_per_unit":None,"scale":6,
                "rounding_mode":"half_up","rounding_point":"final_only",
                "final_money_scale":0,"threshold_basis":"post_round",
                "break_even_unit_rounding":"not_applicable",
            }],
        },
        risk_patch={}, offer_patch={},
        scenario_values=("900", "1200", "1500"),
        expected_item={
            "downside_contribution":"900", "base_contribution":"1200",
            "upside_contribution":"1500", "manual_policy_action":"TEST",
        },
    ),
)
GATE_C_CASES: tuple[EngineCase, ...] = (
    EngineCase(
        name="synthetic_pilot_budget",
        formula_patch={}, risk_patch={},
        offer_patch={"quoted_base_amount":"600", "source_quoted_amount":"600"},
        scenario_values=("900", "1200", "1500"),
        expected_item={"all_in_cost":"600", "manual_policy_action":"TEST"},
    ),
)


@dataclasses.dataclass(frozen=True)
class SeededOffer:
    choice: dict
    offer: dict
    formula: dict
    risk: dict
    activation: dict
    seal_command: dict


def _deep_update(base: dict, patch: dict) -> dict:
    value = copy.deepcopy(base)
    for key, replacement in patch.items():
        if isinstance(replacement, dict) and isinstance(value.get(key), dict):
            value[key] = _deep_update(value[key], replacement)
        else:
            value[key] = copy.deepcopy(replacement)
    return value


def _rpc(db, name: str, payload: dict) -> dict:
    return db.execute(
        f"select biz.{name}(%s::jsonb)",
        (json.dumps(payload, separators=(",", ":")),),
    ).fetchone()[0]


def _data(envelope: dict, keys: set[str]) -> dict:
    assert set(envelope) == {
        "schema_version", "request_id", "replayed", "data", "warnings",
    }
    assert envelope["schema_version"] == 1 and envelope["warnings"] == []
    assert set(envelope["data"]) == keys
    return envelope["data"]


def _ensure_owner(db, owner: str) -> None:
    if not db.execute(
        "select exists(select 1 from app.members where user_id=%s)", (owner,)
    ).fetchone()[0]:
        add_member(db, owner)


def _suffix(name: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    assert value and len(value) <= 30
    return value


def _seed_state(
        db, *, owner_ids: tuple[str, str], case: EngineCase,
        suffix: str, policy: tuple[dict, dict, dict] | None = None,
        target_count: int = 1, objective: str = "direct_sales",
        target_weights: tuple[str | None, ...] | None = None,
        target_commission_models: tuple[str, ...] | None = None,
        baseline_rule_indexes: tuple[int, ...] | None = None,
        formula_allocation_mode: str | None = None,
        experimental_allowed: bool = True,
        record_scenario: bool = True) -> SeededOffer:
    suffix = _suffix(suffix)
    assert target_count in (1, 2)
    if target_weights is not None:
        assert len(target_weights) == target_count
    if target_commission_models is None:
        target_commission_models = ("정률",) * target_count
    if baseline_rule_indexes is None:
        baseline_rule_indexes = (0,) * target_count
    assert len(target_commission_models) == target_count
    assert len(baseline_rule_indexes) == target_count
    assert all(index >= 0 for index in baseline_rule_indexes)
    if policy is None:
        effective_formula_body = _deep_update(formula_body(), case.formula_patch)
        if formula_allocation_mode is not None:
            assert formula_allocation_mode == SUPPORTED_PACKAGE_ALLOCATION_MODE
            effective_formula_body["package_allocation_mode"] = (
                formula_allocation_mode
            )
        formula_mode = effective_formula_body["scenario_mode"]
    else:
        formula_mode = policy[0]["scenario_mode"]
    if target_weights is None:
        target_weights = (
            (None,) * target_count
            if formula_mode == "direct_campaign_contribution"
            else (("1",) if target_count == 1 else ("0.5", "0.5"))
        )
    # A previous seed deliberately returns as an authenticated owner so its
    # caller can exercise a public RPC. Re-enter trusted fixture setup before
    # any direct admin read/write when this helper is called again.
    reset(db)
    channel_code = "S" + hashlib.sha256(suffix.encode("ascii")).hexdigest()[:10].upper()
    for owner in owner_ids:
        _ensure_owner(db, owner)
    channel = db.execute(
        "insert into biz.channels(code,name_ko) values(%s,%s) returning id",
        (channel_code, f"합성 채널 {suffix}"),
    ).fetchone()[0]
    product = db.execute(
        "insert into biz.products(name_ko) values(%s) returning id",
        (f"합성 상품 {suffix}",),
    ).fetchone()[0]
    show = db.execute(
        "insert into biz.tv_shows(name_ko,broadcaster_ko) values(%s,%s) returning id",
        (f"합성 프로그램 {suffix}", "합성 송출사"),
    ).fetchone()[0]
    slots = [db.execute(
        """insert into biz.broadcast_slots(
             broadcast_date,start_time,channel_id,product_id,
             commission_model,source,source_ref,entered_by)
           values('2026-12-01',%s,%s,%s,%s,'form',%s,'합성 소유자')
           returning id""",
        (f"{3 + index:02d}:00", channel, product,
         target_commission_models[index],
         f"synthetic://slot/{suffix}/{index + 1}"),
    ).fetchone()[0] for index in range(target_count)]
    reset(db); auth(db, owner_ids[0])
    vendor = _data(_rpc(db, "create_ppl_vendor", command({
        "vendor_key": f"vendor_{suffix}", "name_ko": f"합성 공급자 {suffix}",
        "vendor_type": "other", "contact_note": None,
        "source_ref": f"synthetic://vendor/{suffix}",
        "confirmation_reason": "합성 공급자 확인",
    })), {"vendor_id", "vendor_revision_id", "revision_no", "vendor_key", "active"})
    choice = _data(_rpc(db, "create_ppl_choice_set", command({
        "choice_set_key": f"choice_{suffix}", "vendor_id": vendor["vendor_id"],
        "product_id": product, "title": f"합성 선택 {suffix}",
        "objective": objective, "target_window_start": "2026-12-01T03:00:00Z",
        "target_window_end": "2026-12-02T03:00:00Z",
        "decision_deadline": "2026-11-30T03:00:00Z",
        "choice_set_budget_amount": "3000", "downside_limit_amount": "1000",
        "experimental_allowed": experimental_allowed,
        "target_audience_description": "합성 대상",
        "source_ref": f"synthetic://choice/{suffix}",
        "confirmation_reason": "합성 선택 확인",
        "targets": [{
            "client_ref": (f"target_{suffix}" if target_count == 1
                           else f"target_{suffix}_{index + 1}"),
            "slot_id": slots[index],
            "window_label": None,
            "weight": target_weights[index],
            "primary_target": index == 0,
            "commission_model_assumption": None,
            "source_ref": (f"synthetic://target/{suffix}" if target_count == 1
                           else f"synthetic://target/{suffix}/{index + 1}"),
            "confirmation_reason": "합성 대상 확인",
        } for index in range(target_count)],
    })), {"choice_set_id", "choice_set_revision_id", "revision_no",
          "lifecycle_status", "target_ids"})
    offer_body = _deep_update({
        "mode": "create", "choice_set_id": choice["choice_set_id"],
        "option_id": None, "offer_revision_id": None,
        "option_key": f"option_{suffix}", "quote_expiry": "2026-12-31",
        "source_quoted_amount": "1000", "quoted_base_amount": "1000",
        "quote_vat_basis": "not_applicable", "quoted_vat_amount": "0",
        "nonrecoverable_vat_amount": "0", "agency_fee": "0",
        "production_cost": "0", "other_cost": "0", "currency": "KRW",
        "state": "confirmed", "source_document_sha256": None,
        "source_ref": f"synthetic://offer/{suffix}",
        "revision_reason": "합성 제안 확인",
        "deliverables": [{
            "client_ref": f"deliverable_{suffix}", "channel_id": channel,
            "program": {"mode": "canonical", "program_id": show,
                        "raw_title": None, "reason": None},
            "proposed_air_start": "2026-12-01T03:00:00Z",
            "proposed_air_end": "2026-12-01T04:00:00Z",
            "placement_mode": "studio", "integration_level": "demonstration",
            "duration_seconds": 60, "exposure_count": 1,
            "product_used_by_cast": True, "brand_name_spoken": True,
            "close_up_guaranteed": True, "category_exclusivity": None,
            "replay_included": False, "ott_included": False,
            "online_clip_included": False, "clip_usage_rights": None,
            "make_good_terms": "합성 보완", "cancellation_terms": "합성 취소",
            "guarantee_text": "합성 보장", "notes": "합성 제공 항목",
        }],
        "constraint_facts": [{
            "constraint_code": code, "value": "pass", "scope_type": "offer",
            "target_id": None, "deliverable_client_ref": None,
            "source_ref": f"synthetic://constraint/{suffix}/{code}",
            "confirmation_reason": "합성 제약 확인",
        } for code in FIXED_CONSTRAINTS],
    }, case.offer_patch)
    offer = _data(_rpc(db, "record_ppl_offer_revision", command(offer_body)), {
        "choice_set_id", "option_id", "offer_revision_id", "revision_no", "state",
        "deliverable_ids", "constraint_fact_ids",
    })
    if policy is None:
        formula = _data(_rpc(db, "create_ppl_formula_version", command(
            effective_formula_body)), {
                "formula_version_id", "version_label", "rule_set_sha256",
                "formula_rule_ids", "scenario_mode", "counterfactual_method",
                "scenario_input_scale",
            })
        risk = _data(_rpc(db, "create_ppl_risk_policy", command(
            _deep_update(risk_body(), case.risk_patch))), {
                "risk_policy_id", "version_label", "policy_sha256",
            })
        for owner in owner_ids:
            reset(db); auth(db, owner)
            _data(_rpc(db, "approve_ppl_formula_version", command({
                "formula_version_id": formula["formula_version_id"],
                "rule_set_sha256": formula["rule_set_sha256"],
                "approval_reason": "합성 승인",
            }, head=formula["formula_version_id"])), {
                "formula_version_id", "formula_approval_id", "rule_set_sha256",
                "distinct_active_owner_approval_count",
            })
            _data(_rpc(db, "approve_ppl_risk_policy", command({
                "risk_policy_id": risk["risk_policy_id"],
                "policy_sha256": risk["policy_sha256"],
                "approval_reason": "합성 승인",
            }, head=risk["risk_policy_id"])), {
                "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
                "distinct_active_owner_approval_count",
            })
        reset(db); auth(db, owner_ids[0])
        activation = _data(_rpc(db, "activate_ppl_policy_pair", command({
            "formula_version_id": formula["formula_version_id"],
            "risk_policy_id": risk["risk_policy_id"],
            "formula_rule_set_sha256": formula["rule_set_sha256"],
            "risk_policy_sha256": risk["policy_sha256"],
            "activation_reason": "합성 활성화",
        })), {"policy_activation_id", "supersedes_activation_id", "formula_version_id",
              "risk_policy_id", "activated_at"})
    else:
        formula, risk, activation = policy
    reset(db); auth(db, owner_ids[0])
    if formula["scenario_mode"] == "direct_campaign_contribution":
        baselines = [{
            "client_ref": f"baseline_{suffix}", "target_id": None,
            "formula_rule_id": None,
            "counterfactual_method": formula["counterfactual_method"],
            "metric_code": "synthetic_metric", "unit_code": "krw",
            "source_ref": f"synthetic://baseline/{suffix}",
            "assumption_rationale": "합성 캠페인 기준선",
        }]
    else:
        baselines = [{
            "client_ref": (f"baseline_{suffix}" if target_count == 1
                           else f"baseline_{suffix}_{index + 1}"),
            "target_id": target["target_id"],
            "formula_rule_id": formula["formula_rule_ids"][
                baseline_rule_indexes[index]],
            "counterfactual_method": formula["counterfactual_method"],
            "metric_code": "synthetic_metric", "unit_code": "krw",
            "source_ref": (f"synthetic://baseline/{suffix}" if target_count == 1
                           else f"synthetic://baseline/{suffix}/{index + 1}"),
            "assumption_rationale": "합성 기준선",
        } for index, target in enumerate(choice["target_ids"])]
    if record_scenario:
        _data(_rpc(db, "record_ppl_manual_scenarios", command({
            "choice_set_revision_id": choice["choice_set_revision_id"],
            "offer_revision_id": offer["offer_revision_id"],
            "formula_version_id": formula["formula_version_id"],
            "scenario_mode": formula["scenario_mode"],
            "uncertainty_rationale": "합성 불확실성",
            "baselines": baselines,
            "values": [
                {"baseline_client_ref": baseline["client_ref"],
                 "scenario": scenario, "value": value}
                for baseline in baselines
                for scenario, value in zip(
                    ("downside", "base", "upside"), case.scenario_values,
                    strict=True)
            ],
            "confirmation_reason": "합성 시나리오 확인",
        }, head=offer["offer_revision_id"])), {
            "scenario_set_id", "choice_set_revision_id", "offer_revision_id",
            "formula_version_id", "scenario_mode", "baseline_ids", "scenario_value_ids",
        })
    seal_command = command({
        "choice_set_id": choice["choice_set_id"],
        "choice_set_revision_id": choice["choice_set_revision_id"],
    }, head=choice["choice_set_revision_id"], request_id=str(uuid.uuid4()))
    return SeededOffer(choice, offer, formula, risk, activation, seal_command)


def seed_active_pair_and_offer(db, owner_ids=(OWNER, OWNER2)) -> dict:
    assert GATE_B_CASES, "Gate B synthetic evaluation rows are not bound"
    return _seed_state(
        db, owner_ids=tuple(owner_ids), case=GATE_B_CASES[0], suffix="shared",
    ).seal_command


def _seal(db, seeded: SeededOffer) -> dict:
    return _rpc(db, "seal_ppl_offer_evaluation", seeded.seal_command)


def _item(sealed: dict, offer_revision_id: int) -> dict:
    return next(
        item for item in sealed["data"]["items"]
        if item["offer_revision_id"] == offer_revision_id
    )


def _independent_risk_digest(db, body: dict) -> str:
    canonical = copy.deepcopy(body)
    canonical["action_truth_table"] = sorted(
        canonical["action_truth_table"], key=lambda rule: rule["precedence"])
    canonical_text = db.execute(
        "select %s::jsonb::text",
        (json.dumps(canonical, ensure_ascii=False, separators=(",", ":")),),
    ).fetchone()[0]
    return hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()


def _insert_private_composite_policy(db) -> dict:
    body = _deep_update(risk_body(), {
        "version_label": "risk_private_composite_synthetic",
        "action_truth_table": list(PRIVATE_ACTION_TABLE),
    })
    digest = _independent_risk_digest(db, body)
    policy_id = db.execute(
        """insert into decision.risk_policies(
             version_label,choice_set_budget_amount,monthly_budget_amount,
             downside_limit_amount,experimental_budget_amount,
             risk_reserve_amount,manual_buy_allowed,pilot_booking_allowed,
             business_timezone,monthly_budget_basis,action_truth_table,
             policy_sha256,owner_ruling_ref,created_by)
           values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)
           returning id""",
        (body["version_label"], body["choice_set_budget_amount"],
         body["monthly_budget_amount"], body["downside_limit_amount"],
         body["experimental_budget_amount"], body["risk_reserve_amount"],
         body["manual_buy_allowed"], body["pilot_booking_allowed"],
         body["business_timezone"], body["monthly_budget_basis"],
         json.dumps(body["action_truth_table"], separators=(",", ":")),
         digest, body["owner_ruling_ref"], OWNER),
    ).fetchone()[0]
    for rule in PRIVATE_ACTION_TABLE:
        db.execute(
            """insert into decision.risk_action_rules(
                 risk_policy_id,precedence,condition_code,comparison,
                 threshold_source,action)
               values(%s,%s,%s,%s,%s,%s)""",
            (policy_id, rule["precedence"], rule["condition_code"],
             rule["comparison"], rule["threshold_source"], rule["action"]),
        )
    assert db.execute(
        "select policy_sha256 from decision.risk_policies where id=%s",
        (policy_id,),
    ).fetchone()[0] == digest
    return {
        "risk_policy_id": policy_id,
        "version_label": body["version_label"],
        "policy_sha256": digest,
    }


def _create_private_composite_policy(db, formula_patch=None):
    reset(db)
    for owner in (OWNER, OWNER2):
        _ensure_owner(db, owner)
    body = _deep_update(formula_body(), {
        "version_label": "formula_private_composite_synthetic",
        "package_allocation_mode":
            "campaign_level_action_no_target_break_even",
    })
    body = _deep_update(body, formula_patch or {})
    auth(db, OWNER)
    formula = _data(_rpc(db, "create_ppl_formula_version", command(body)), {
        "formula_version_id", "version_label", "rule_set_sha256",
        "formula_rule_ids", "scenario_mode", "counterfactual_method",
        "scenario_input_scale",
    })
    reset(db)
    risk = _insert_private_composite_policy(db)
    for owner in (OWNER, OWNER2):
        auth(db, owner)
        _data(_rpc(db, "approve_ppl_formula_version", command({
            "formula_version_id": formula["formula_version_id"],
            "rule_set_sha256": formula["rule_set_sha256"],
            "approval_reason": "합성 승인",
        }, head=formula["formula_version_id"])), {
            "formula_version_id", "formula_approval_id", "rule_set_sha256",
            "distinct_active_owner_approval_count",
        })
        _data(_rpc(db, "approve_ppl_risk_policy", command({
            "risk_policy_id": risk["risk_policy_id"],
            "policy_sha256": risk["policy_sha256"],
            "approval_reason": "합성 승인",
        }, head=risk["risk_policy_id"])), {
            "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
            "distinct_active_owner_approval_count",
        })
        reset(db)
    auth(db, OWNER)
    activation = _data(_rpc(db, "activate_ppl_policy_pair", command({
        "formula_version_id": formula["formula_version_id"],
        "risk_policy_id": risk["risk_policy_id"],
        "formula_rule_set_sha256": formula["rule_set_sha256"],
        "risk_policy_sha256": risk["policy_sha256"],
        "activation_reason": "합성 활성화",
    })), {
        "policy_activation_id", "supersedes_activation_id",
        "formula_version_id", "risk_policy_id", "activated_at",
    })
    return formula, risk, activation


def _seal_with_formula_patch(db, formula_patch: dict) -> dict:
    policy = _create_private_composite_policy(db, formula_patch)
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
        suffix="formula_patch", policy=policy,
    )
    return _item(_seal(db, seeded), seeded.offer["offer_revision_id"])


def _seal_mixed_linear_rate_case(db) -> dict:
    second_rule = copy.deepcopy(formula_body()["rules"][0])
    second_rule.update({
        "rule_key": "rule_synthetic_second",
        "commission_model": "반특",
        "rate": "0.2",
    })
    policy = _create_private_composite_policy(db, {
        "rules": [formula_body()["rules"][0], second_rule],
    })
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
        suffix="mixed_linear_rate", policy=policy, target_count=2,
        target_commission_models=("정률", "반특"),
        baseline_rule_indexes=(0, 1),
    )
    return _item(_seal(db, seeded), seeded.offer["offer_revision_id"])


def _seal_with_experimental_allowed(db, allowed: bool) -> dict:
    policy = _create_private_composite_policy(db)
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
        suffix=f"experimental_{str(allowed).lower()}", policy=policy,
        experimental_allowed=allowed,
    )
    return _item(_seal(db, seeded), seeded.offer["offer_revision_id"])


def test_mixed_linear_rates_keep_campaign_action_and_only_hide_target_break_even(
        db):
    item = _seal_mixed_linear_rate_case(db)
    assert item["manual_policy_action"] in {"BUY", "TEST", "NEGOTIATE"}
    assert item["required_contribution_to_break_even"] is not None
    assert item["break_even_incremental_settled_sales"] is None
    assert item["break_even_incremental_settled_units"] is None
    assert "mixed_denominators" in item["reason_codes"]
    assert item["missing_fields"] == []


def test_unapproved_package_allocation_mode_fails_closed(db):
    item = _seal_with_formula_patch(
        db, {"package_allocation_mode": "synthetic_unapproved_mode"})
    assert item["manual_policy_action"] == "NEEDS_INFO"
    assert "missing_critical_term" in item["reason_codes"]
    assert any(field["path"] == "/formula/package_allocation_mode"
               for field in item["missing_fields"])


def test_experimental_choice_false_never_selects_test(db):
    item = _seal_with_experimental_allowed(db, False)
    assert item["manual_policy_action"] != "TEST"


def test_experimental_choice_true_selects_test_before_negotiate_when_both_eligible(
        db):
    item = _seal_with_experimental_allowed(db, True)
    assert item["manual_policy_action"] == "TEST"


def test_generic_engine_case_tables_are_bound_without_owner_values():
    assert GATE_B_CASES
    assert GATE_C_CASES


@pytest.mark.parametrize("case", GATE_B_CASES + GATE_C_CASES,
                         ids=lambda case: case.name)
def test_synthetic_generic_engine_matrix_is_exact(db, case):
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix=case.name,
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert {key: item[key] for key in case.expected_item} == case.expected_item


SELECTED_OUTPUT_ACTIONS = ("TEST", "SKIP", "NEEDS_INFO", "NEGOTIATE", "BUY")


def _selected_output_case(action: str) -> EngineCase:
    assert action in SELECTED_OUTPUT_ACTIONS
    return dataclasses.replace(
        GATE_B_CASES[0],
        name=f"selected_output_{action.lower()}",
        risk_patch={
            "manual_buy_allowed": action == "BUY",
            "action_truth_table": [{
                "precedence": 1,
                "condition_code": "calculation_available",
                "comparison": "is_true",
                "threshold_source": None,
                "action": action,
            }],
        },
        expected_item={"manual_policy_action": action},
    )


def _task2_eligible_buy_case() -> EngineCase:
    base = _selected_output_case("BUY")
    return dataclasses.replace(
        base,
        name="task2_eligible_buy",
        offer_patch={
            **copy.deepcopy(base.offer_patch),
            "quoted_base_amount": "50",
            "source_quoted_amount": "50",
        },
    )


@pytest.mark.parametrize("action", SELECTED_OUTPUT_ACTIONS)
def test_selected_output_policy_baseline_covers_every_closed_action(db, action):
    case = (_task2_eligible_buy_case() if action == "BUY"
            else _selected_output_case(action))
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix=case.name,
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert item["manual_policy_action"] == action


def _buy_decision_command(sealed: dict, item: dict, *, request_id=None) -> dict:
    return command({
        "evaluation_batch_id": sealed["evaluation_batch_id"],
        "offer_evaluation_id": item["offer_evaluation_id"],
        "offer_revision_id": item["offer_revision_id"],
        "owner_action": "accept_buy",
        "reason": "합성 BUY 전체 예약 확인",
    }, head=sealed["evaluation_batch_id"], request_id=request_id)


def test_allowed_buy_creates_full_booking_decision_and_event_atomically(db):
    case = _task2_eligible_buy_case()
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="buy_full_success",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)["data"]
    item = _item({"data": sealed}, seeded.offer["offer_revision_id"])
    assert item["manual_policy_action"] == "BUY"
    result = _data(_rpc(
        db, "record_ppl_owner_decision", _buy_decision_command(sealed, item),
    ), {
        "owner_decision_id", "evaluation_batch_id", "offer_evaluation_id",
        "offer_revision_id", "owner_action", "booking", "lifecycle_status",
    })
    assert result["owner_action"] == "accept_buy"
    assert result["booking"]["booking_mode"] == "full"
    assert result["lifecycle_status"] == "booked"
    reset(db)
    assert db.execute(
        """select d.owner_action,b.booking_mode,b.committed_amount::text,e.event_type
             from biz.ppl_owner_decisions d
             join biz.ppl_bookings b on b.owner_decision_id=d.id
             join biz.ppl_choice_set_events e
               on e.choice_set_id=b.choice_set_id
              and e.related_offer_revision_id=d.offer_revision_id
              and e.event_type='booked'
            where d.id=%s""",
        (result["owner_decision_id"],),
    ).fetchone() == ("accept_buy", "full", item["all_in_cost"], "booked")


def test_full_buy_booking_rolls_back_decision_booking_event_and_receipt(db):
    case = _task2_eligible_buy_case()
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="buy_full_rollback",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)["data"]
    item = _item({"data": sealed}, seeded.offer["offer_revision_id"])
    request_id = str(uuid.uuid4())
    payload = _buy_decision_command(sealed, item, request_id=request_id)
    reset(db)
    db.execute("""
      create function pg_temp.reject_synthetic_booked_event()
      returns trigger language plpgsql as $$ begin
        if new.event_type='booked' then
          raise exception 'synthetic late full-booking failure';
        end if;
        return new;
      end $$
    """)
    db.execute("""
      create trigger reject_synthetic_booked_event before insert
      on biz.ppl_choice_set_events for each row execute function
      pg_temp.reject_synthetic_booked_event()
    """)
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as error:
        _rpc(db, "record_ppl_owner_decision", payload)
    assert error.value.diag.message_primary == "PPL_INTERNAL"
    reset(db)
    assert db.execute(
        """select
             (select count(*) from biz.ppl_owner_decisions
               where offer_evaluation_id=%s),
             (select count(*) from biz.ppl_bookings where choice_set_id=%s),
             (select count(*) from biz.ppl_choice_set_events
               where choice_set_id=%s and event_type='booked'),
             (select count(*) from app.command_receipts where request_id=%s)""",
        (item["offer_evaluation_id"], seeded.choice["choice_set_id"],
         seeded.choice["choice_set_id"], request_id),
    ).fetchone() == (0, 0, 0, 0)


def test_seal_appends_server_hashed_trust_evidence(db):
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
        suffix="trust_hash",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)["data"]
    reset(db)
    assert db.execute(
        """select payload->>'evaluation_batch_id',
                  content_sha256=encode(public.digest(payload::text,'sha256'),'hex'),
                  chain_hash=encode(public.digest(
                    coalesce(prev_hash,'')||content_sha256,'sha256'),'hex')
             from trust.evidence
            where kind='ppl_offer_evaluation'
              and payload->>'evaluation_batch_id'=%s""",
        (str(sealed["evaluation_batch_id"]),),
    ).fetchone() == (str(sealed["evaluation_batch_id"]), True, True)


def _needs_info_case(name: str) -> EngineCase:
    return dataclasses.replace(
        GATE_B_CASES[0], name=name,
        risk_patch={"action_truth_table":[
            {"precedence":1,"condition_code":"missing_critical_term",
             "comparison":"is_true","threshold_source":None,
             "action":"NEEDS_INFO"},
            {"precedence":2,"condition_code":"unsupported_objective",
             "comparison":"is_true","threshold_source":None,
             "action":"NEEDS_INFO"},
            {"precedence":3,"condition_code":"calculation_available",
             "comparison":"is_true","threshold_source":None,"action":"TEST"},
        ]},
    )


def test_missing_scenario_seals_needs_info_with_nullable_binding(db):
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=_needs_info_case("missing_scenario"),
        suffix="missing_scenario", record_scenario=False,
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)
    item = _item(sealed, seeded.offer["offer_revision_id"])
    assert item["scenario_set_id"] is None
    assert item["manual_policy_action"] == "NEEDS_INFO"
    assert "missing_critical_term" in item["reason_codes"]
    assert [field["code"] for field in item["missing_fields"]] == [
        "missing_scenario",
    ]
    history = _rpc(db, "get_ppl_revision_history", {
        "schema_version": 1,
        "entity_type": "evaluation",
        "entity_id": sealed["data"]["evaluation_batch_id"],
        "limit": 50,
        "after": None,
    })["data"]
    assert len(history["items"]) == 1
    assert history["items"][0]["state"] == "sealed"


def test_missing_scenario_misconfigured_skip_policy_fails_before_any_write(db):
    case = dataclasses.replace(
        GATE_B_CASES[0], name="missing_scenario_bad_action",
        risk_patch={"action_truth_table":[
            {"precedence":1,"condition_code":"missing_critical_term",
             "comparison":"is_true","threshold_source":None,"action":"SKIP"},
            {"precedence":2,"condition_code":"calculation_available",
             "comparison":"is_true","threshold_source":None,"action":"TEST"},
        ]},
    )
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="missing_bad_action", record_scenario=False,
    )
    with pytest.raises(psycopg.errors.RaiseException) as error:
        _seal(db, seeded)
    assert "PPL_POLICY_INACTIVE" in str(error.value)
    reset(db)
    assert db.execute(
        "select count(*) from decision.evaluation_batches"
    ).fetchone()[0] == 0
    assert db.execute(
        "select count(*) from decision.offer_evaluations"
    ).fetchone()[0] == 0


def test_hybrid_objective_never_becomes_calculation_available_buy_or_test(db):
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=_needs_info_case("hybrid_objective"),
        suffix="hybrid_objective", objective="hybrid",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert item["manual_policy_action"] == "NEEDS_INFO"
    assert "unsupported_objective" in item["reason_codes"]
    assert "calculation_available" not in item["reason_codes"]


def test_target_lines_require_complete_positive_weights_summing_to_one(db):
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=_needs_info_case("missing_weights"),
        suffix="missing_weights", target_count=2,
        target_weights=(None, None), record_scenario=False,
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert item["manual_policy_action"] == "NEEDS_INFO"
    assert "calculation_available" not in item["reason_codes"]
    assert "missing_target" in {
        field["code"] for field in item["missing_fields"]
    }


def test_target_lines_reject_all_null_weights_before_any_scenario_write(db):
    with pytest.raises(psycopg.errors.RaiseException) as error:
        _seed_state(
            db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
            suffix="record_null_weights", target_count=2,
            target_weights=(None, None),
        )
    assert "PPL_INVALID_SCENARIO" in str(error.value)
    reset(db)
    assert db.execute(
        "select count(*) from decision.manual_scenario_sets"
    ).fetchone()[0] == 0
    assert db.execute(
        "select count(*) from decision.manual_scenario_baselines"
    ).fetchone()[0] == 0
    assert db.execute(
        "select count(*) from decision.manual_scenario_values"
    ).fetchone()[0] == 0


def test_direct_campaign_allows_multi_target_all_null_weights(db):
    case = next(c for c in GATE_B_CASES
                if c.name == "synthetic_direct_unweighted")
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="direct_unweighted", target_count=2,
        target_weights=(None, None),
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert item["manual_policy_action"] == "TEST"
    assert item["base_contribution"] == "1200"


def test_direct_campaign_rejects_target_weights_before_scenario_write(db):
    case = next(c for c in GATE_B_CASES
                if c.name == "synthetic_direct_unweighted")
    with pytest.raises(psycopg.errors.RaiseException) as error:
        _seed_state(
            db, owner_ids=(OWNER, OWNER2), case=case,
            suffix="direct_weighted", target_count=2,
            target_weights=("0.5", "0.5"),
        )
    assert "PPL_INVALID_SCENARIO" in str(error.value)
    reset(db)
    assert db.execute(
        "select count(*) from decision.manual_scenario_sets"
    ).fetchone()[0] == 0


def _independent_formula_digest(db, body: dict) -> str:
    canonical = copy.deepcopy(body)
    canonical["rules"] = sorted(
        canonical["rules"], key=lambda rule: rule["rule_key"])
    canonical_text = db.execute(
        "select %s::jsonb::text",
        (json.dumps(canonical, ensure_ascii=False, separators=(",", ":")),),
    ).fetchone()[0]
    return hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()


def _formula_digest(db, body: dict) -> str:
    # Trusted-fixture-only sensitivity probe. The public-create test above
    # proves the helper is reached only after full body validation; direct calls
    # below isolate whether every retained byte changes the digest.
    return db.execute(
        "select decision._formula_contract_digest(%s::jsonb)",
        (json.dumps(body, ensure_ascii=False, separators=(",", ":")),),
    ).fetchone()[0]


def test_formula_create_returns_independently_derived_full_body_digest(db):
    add_member(db, OWNER); auth(db, OWNER)
    body = formula_body()
    expected = _independent_formula_digest(db, body)
    created = _data(_rpc(
        db, "create_ppl_formula_version", command(body),
    ), {
        "formula_version_id", "version_label", "rule_set_sha256",
        "formula_rule_ids", "scenario_mode", "counterfactual_method",
        "scenario_input_scale",
    })
    assert created["rule_set_sha256"] == expected


def test_formula_digest_sorts_only_rules_and_is_rule_order_invariant(db):
    original = formula_body()
    body = copy.deepcopy(original)
    second = copy.deepcopy(body["rules"][0])
    second.update({"rule_key": "rule_synthetic_second",
                   "commission_model": "반특"})
    body["rules"] = [second, body["rules"][0]]
    reversed_body = copy.deepcopy(body)
    reversed_body["rules"].reverse()
    assert _formula_digest(db, body) != _formula_digest(db, original)
    assert _formula_digest(db, body) == _formula_digest(db, reversed_body)
    assert _formula_digest(db, body) == _independent_formula_digest(db, body)


@pytest.mark.parametrize(("field", "replacement"), [
    ("version_label", "formula_synthetic_changed"),
    ("formula_doc_sha256", "b" * 64),
    ("target_metric_code", "synthetic_metric_changed"),
    ("scenario_input_net_of_returns", False),
    ("package_allocation_mode", "owner_mode_changed"),
    ("timing_basis", "owner_synthetic_timing_changed"),
    ("scenario_mode", "direct_campaign_contribution"),
    ("counterfactual_method", "matched_internal"),
    ("scenario_input_scale", 5),
    ("owner_ruling_ref", "synthetic://task3-gate-fixture-changed"),
])
def test_formula_digest_binds_every_non_rules_top_level_field(
        db, field, replacement):
    original = formula_body()
    changed = copy.deepcopy(original)
    changed[field] = replacement
    assert _formula_digest(db, changed) != _formula_digest(db, original)


@pytest.mark.parametrize(("field", "replacement"), [
    ("rule_key", "rule_synthetic_changed"),
    ("commission_model", "반특"),
    ("formula_kind", "per_settled_unit"),
    ("metric_code", "synthetic_metric_changed"),
    ("unit_code", "synthetic_units"),
    ("rate", "0.2"),
    ("contribution_per_unit", "4"),
    ("scale", 5),
    ("rounding_mode", "half_even"),
    ("rounding_point", "per_line"),
    ("final_money_scale", 1),
    ("threshold_basis", "pre_round"),
    ("break_even_unit_rounding", "ceil"),
])
def test_formula_digest_binds_every_rule_field(db, field, replacement):
    original = formula_body()
    changed = copy.deepcopy(original)
    changed["rules"][0][field] = replacement
    assert _formula_digest(db, changed) != _formula_digest(db, original)


def _per_unit_rule(*, key: str, model: str, rounding: str) -> dict:
    return {
        "rule_key": key, "commission_model": model,
        "formula_kind": "per_settled_unit",
        "metric_code": "synthetic_metric", "unit_code": "krw",
        "rate": None, "contribution_per_unit": "4", "scale": 6,
        "rounding_mode": "half_up", "rounding_point": "final_only",
        "final_money_scale": 0, "threshold_basis": "post_round",
        "break_even_unit_rounding": rounding,
    }


def test_break_even_unit_rounding_ignores_unused_formula_mappings(db):
    case = dataclasses.replace(
        GATE_B_CASES[0], name="unit_rounding_unused",
        formula_patch={"rules": [
            _per_unit_rule(
                key="rule_a_participating", model="정률",
                rounding="half_even"),
            _per_unit_rule(
                key="rule_b_unused", model="반특", rounding="ceil"),
        ]},
        offer_patch={"quoted_base_amount": "10", "source_quoted_amount": "10"},
    )
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="unit_round_unused",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert item["break_even_incremental_settled_units"] == "2"
    assert "mixed_denominators" not in item["reason_codes"]
    assert item["manual_policy_action"] == "TEST"


def test_break_even_unit_rounding_disagreement_in_participating_rules_fails_closed(
        db):
    case = dataclasses.replace(
        GATE_B_CASES[0], name="unit_rounding_disagreement",
        formula_patch={"rules": [
            _per_unit_rule(
                key="rule_a_half_even", model="정률",
                rounding="half_even"),
            _per_unit_rule(
                key="rule_b_ceil", model="반특", rounding="ceil"),
        ]},
        risk_patch={"action_truth_table": [
            {"precedence": 1, "condition_code": "calculation_available",
             "comparison": "is_false", "threshold_source": None,
             "action": "NEEDS_INFO"},
            {"precedence": 2, "condition_code": "calculation_available",
             "comparison": "is_true", "threshold_source": None,
             "action": "TEST"},
        ]},
        offer_patch={"quoted_base_amount": "10", "source_quoted_amount": "10"},
    )
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="unit_round_disagree", target_count=2,
        target_commission_models=("정률", "반특"),
        baseline_rule_indexes=(0, 1),
    )
    item = _item(_seal(db, seeded), seeded.offer["offer_revision_id"])
    assert item["break_even_incremental_settled_units"] is None
    assert "mixed_denominators" in item["reason_codes"]
    assert "missing_denominator" in {
        field["code"] for field in item["missing_fields"]
    }
    assert item["manual_policy_action"] == "NEEDS_INFO"


@pytest.mark.parametrize(
    ("case_name", "policy_loss", "policy_ceiling", "expected_error"),
    (("synthetic_threshold_pre_round", "99.4", "0.6", "PPL_BUDGET_EXCEEDED"),
     ("synthetic_threshold_post_round", "99", "1", None)),
)
def test_booking_rechecks_the_persisted_policy_threshold_track(
        db, case_name, policy_loss, policy_ceiling, expected_error):
    case = next(c for c in GATE_B_CASES if c.name == case_name)
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="booking_pre" if "pre_round" in case_name else "booking_post",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)["data"]
    evaluation_id = sealed["items"][0]["offer_evaluation_id"]
    reset(db)
    displayed_loss, stored_policy_loss, stored_policy_ceiling, \
        snapshot_policy_loss, snapshot_policy_ceiling = db.execute(
        """select decision._ppl_decimal_text(e.downside_loss),
                  decision._ppl_decimal_text(e.policy_downside_loss),
                  decision._ppl_decimal_text(
                    e.policy_scenario_based_quote_ceiling),
                  decision._ppl_decimal_text((b.input_snapshot#>>
                    '{results,0,policy_downside_loss}')::numeric),
                  decision._ppl_decimal_text((b.input_snapshot#>>
                    '{results,0,policy_scenario_based_quote_ceiling}')::numeric)
             from decision.offer_evaluations e
             join decision.evaluation_batches b on b.id=e.evaluation_batch_id
            where e.id=%s""",
        (evaluation_id,),
    ).fetchone()
    assert displayed_loss == "99"
    assert stored_policy_loss == snapshot_policy_loss == policy_loss
    assert stored_policy_ceiling == snapshot_policy_ceiling == policy_ceiling
    assert "policy_downside_loss" not in sealed["items"][0]
    assert "policy_scenario_based_quote_ceiling" not in sealed["items"][0]
    call = (
        "select * from decision._assert_ppl_booking_budget(%s,%s,%s,%s,'pilot')",
        (seeded.choice["choice_set_id"], seeded.choice["choice_set_revision_id"],
         seeded.risk["risk_policy_id"], evaluation_id),
    )
    if expected_error:
        with pytest.raises(psycopg.errors.RaiseException) as error:
            db.execute(*call)
        assert expected_error in str(error.value)
    else:
        assert db.execute(*call).fetchone()[0] == 100


def test_public_seal_rejects_stale_choice_head(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0], suffix="stale",
    )
    stale = copy.deepcopy(seeded.seal_command)
    stale["expected_head_id"] += 1
    with pytest.raises(psycopg.errors.RaiseException) as error:
        _rpc(db, "seal_ppl_offer_evaluation", stale)
    assert "PPL_STALE_HEAD" in str(error.value)
    reset(db)
    assert db.execute("select count(*) from decision.evaluation_batches").fetchone()[0] == 0


def test_seal_retry_replays_one_batch_and_one_receipt(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0], suffix="replay",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    first = _seal(db, seeded)
    second = _seal(db, seeded)
    assert first["replayed"] is False
    assert second == {**first, "replayed": True}
    reset(db)
    assert db.execute("select count(*) from decision.evaluation_batches").fetchone()[0] == 1
    assert db.execute(
        "select count(*) from app.command_receipts where request_id=%s",
        (seeded.seal_command["request_id"],),
    ).fetchone()[0] == 1


def test_measurement_is_stable_across_later_owner_decision(db):
    from scripts.measure_ppl_offer_decision import measure

    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0], suffix="measurement",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)["data"]
    reset(db)
    first = measure(db, OWNER, sealed["evaluation_batch_id"])
    assert first["snapshot_sha256"] == sealed["snapshot_sha256"]
    assert first["persisted_results"] == sealed["items"]
    first_bytes = json.dumps(
        first, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")

    item = sealed["items"][0]
    auth(db, OWNER)
    decision = _data(_rpc(db, "record_ppl_owner_decision", command({
        "evaluation_batch_id": sealed["evaluation_batch_id"],
        "offer_evaluation_id": item["offer_evaluation_id"],
        "offer_revision_id": item["offer_revision_id"],
        "owner_action": "accept_test",
        "reason": "합성 봉인 측정 안정성 확인",
    }, head=sealed["evaluation_batch_id"])), {
        "owner_decision_id", "evaluation_batch_id", "offer_evaluation_id",
        "offer_revision_id", "owner_action", "booking", "lifecycle_status",
    })
    reset(db)
    assert db.execute(
        """select d.created_at>b.decision_cutoff_at
             from biz.ppl_owner_decisions d
             join decision.evaluation_batches b on b.id=d.evaluation_batch_id
            where d.id=%s""",
        (decision["owner_decision_id"],),
    ).fetchone() == (True,)
    second = measure(db, OWNER, sealed["evaluation_batch_id"])
    second_bytes = json.dumps(
        second, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    assert second_bytes == first_bytes

    db.execute("set role authenticated")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute(
            "select input_snapshot from decision.evaluation_batches where id=%s",
            (sealed["evaluation_batch_id"],),
        )
    reset(db)


def test_two_connection_seal_receipt_race(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0], suffix="receipt_race",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def seal_once(_):
        with psycopg.connect(dsn, autocommit=True) as connection:
            auth(connection, OWNER)
            return _rpc(connection, "seal_ppl_offer_evaluation", seeded.seal_command)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(seal_once, range(2)))
    assert sorted(result["replayed"] for result in results) == [False, True]
    assert results[0]["data"] == results[1]["data"]
    reset(db)
    assert db.execute("select count(*) from decision.evaluation_batches").fetchone()[0] == 1


def test_import_global_first_order_cannot_deadlock_with_seal(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
        suffix="import_seal_lock_order",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    reset(db)
    dsn = _db_dsn(db)
    import_conn = psycopg.connect(dsn, autocommit=False)
    seal_pid_ready = threading.Event()
    state = {}

    # Exercise the production import helpers in their required order, then
    # hold both the global reference lock and trust.evidence lock to make the
    # formerly inverted path deterministic.
    run_import._lock_ppl_reference_snapshot(import_conn)
    run_import._lock_import_root(import_conn, "a" * 64, 2026)
    run_import._evidence(import_conn, "import_root", {
        "lane": "synthetic_lock_order",
        "workbook_sha256": "a" * 64,
        "year": 2026,
    })

    def seal():
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute("set statement_timeout='10s'")
            auth(conn, OWNER)
            state["seal_pid"] = conn.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            seal_pid_ready.set()
            return _rpc(conn, "seal_ppl_offer_evaluation", seeded.seal_command)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(seal)
            assert seal_pid_ready.wait(5)
            assert _wait_for_advisory_wait(db, state["seal_pid"])
            with psycopg.connect(dsn, autocommit=True) as probe:
                probe.execute("set lock_timeout='250ms'")
                probe.execute(
                    "select 1 from biz.ppl_choice_sets where id=%s for update",
                    (seeded.choice["choice_set_id"],),
                ).fetchone()
            import_conn.commit()
            sealed = pending.result(timeout=10)
    finally:
        import_conn.rollback()
        import_conn.close()
    assert sealed["data"]["evaluation_batch_id"] is not None


def test_seal_and_booking_wait_on_global_before_choice_lock_and_do_not_deadlock(db):
    assert GATE_C_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_C_CASES[0], suffix="lock_order",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _seal(db, seeded)["data"]
    item = sealed["items"][0]
    assert sealed["evaluation_batch_id"] is not None
    assert item["manual_policy_action"] == "TEST"
    reset(db)
    assert db.execute(
        "select evaluation_batch_id,offer_revision_id "
        "from decision.offer_evaluations where id=%s",
        (item["offer_evaluation_id"],),
    ).fetchone() == (
        sealed["evaluation_batch_id"], item["offer_revision_id"],
    )
    booking_command = command({
        "evaluation_batch_id": sealed["evaluation_batch_id"],
        "offer_evaluation_id": item["offer_evaluation_id"],
        "offer_revision_id": item["offer_revision_id"],
        "owner_action": "accept_test",
        "reason": "합성 봉인 예약 잠금 순서",
    }, head=sealed["evaluation_batch_id"])
    seal_command = copy.deepcopy(seeded.seal_command)
    seal_command["request_id"] = str(uuid.uuid4())
    reset(db)
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{db.info.dbname}"
    blocker = psycopg.connect(dsn, autocommit=False)
    blocker.execute("select app.ppl_reference_snapshot_lock()")
    ready = [threading.Event(), threading.Event()]
    pids = [None, None]

    def run(index, operation, payload):
        try:
            with psycopg.connect(dsn, autocommit=True) as connection:
                connection.execute("set lock_timeout='10s'")
                connection.execute("set statement_timeout='15s'")
                auth(connection, OWNER)
                pids[index] = connection.execute(
                    "select pg_backend_pid()"
                ).fetchone()[0]
                ready[index].set()
                return ("ok", operation, _rpc(connection, operation, payload))
        except psycopg.Error as error:
            return ("error", operation, error.sqlstate, error.diag.message_primary)

    def waits_on_advisory(pid):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            waiting = db.execute(
                "select wait_event_type='Lock' and wait_event='advisory' "
                "from pg_stat_activity where pid=%s", (pid,),
            ).fetchone()
            if waiting and waiting[0]:
                return True
            time.sleep(0.01)
        return False

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(
                    run, 0, "seal_ppl_offer_evaluation", seal_command,
                ),
                executor.submit(
                    run, 1, "record_ppl_owner_decision", booking_command,
                ),
            ]
            try:
                assert all(event.wait(5) for event in ready)
                assert all(waits_on_advisory(pid) for pid in pids)
                with psycopg.connect(dsn, autocommit=True) as probe:
                    probe.execute("set lock_timeout='250ms'")
                    probe.execute(
                        "select 1 from biz.ppl_choice_sets where id=%s for update",
                        (seeded.choice["choice_set_id"],),
                    ).fetchone()
            finally:
                blocker.commit()
            outcomes = [future.result(timeout=17) for future in futures]
    finally:
        blocker.rollback()
        blocker.close()
    assert any(outcome[0] == "ok" for outcome in outcomes), outcomes
    assert not any(
        outcome[0] == "error" and outcome[2] in {"40P01", "55P03", "57014"}
        for outcome in outcomes
    ), outcomes
    assert all(
        outcome[0] == "ok" or outcome[3].startswith("PPL_")
        for outcome in outcomes
    ), outcomes


def test_distinct_choice_booking_budget_race(db):
    assert GATE_C_CASES
    case = GATE_C_CASES[0]
    first = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="budget_a",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    second = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="budget_b",
        policy=(first.formula, first.risk, first.activation),
    )
    assert db.execute(
        """select count(distinct c.code) from biz.channels c
             join biz.ppl_offer_deliverables d on d.channel_id=c.id
            where d.offer_revision_id=any(%s)""",
        ([first.offer["offer_revision_id"], second.offer["offer_revision_id"]],),
    ).fetchone()[0] == 2
    sealed = [_seal(db, state)["data"] for state in (first, second)]
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def decide(index: int):
        batch = sealed[index]
        item = batch["items"][0]
        payload = command({
            "evaluation_batch_id": batch["evaluation_batch_id"],
            "offer_evaluation_id": item["offer_evaluation_id"],
            "offer_revision_id": item["offer_revision_id"],
            "owner_action": "accept_test", "reason": "합성 동시 예산 확인",
        }, head=batch["evaluation_batch_id"])
        try:
            with psycopg.connect(dsn, autocommit=True) as connection:
                auth(connection, OWNER)
                return _rpc(connection, "record_ppl_owner_decision", payload), None
        except psycopg.Error as error:
            return None, str(error)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(decide, range(2)))
    assert sum(result is not None for result, _ in outcomes) == 1
    assert any(error and "PPL_BUDGET_EXCEEDED" in error
               for _, error in outcomes)
    reset(db)
    count, committed = db.execute(
        "select count(*),coalesce(sum(committed_amount),0) from biz.ppl_bookings"
    ).fetchone()
    assert count == 1 and committed <= 1000


def test_budget_waiter_refreshes_cutoff_after_policy_month_lock(db):
    case = GATE_C_CASES[0]
    first = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="late_spend_a",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    second = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="late_spend_b",
        policy=(first.formula, first.risk, first.activation),
    )
    sealed = [_seal(db, state)["data"] for state in (first, second)]
    reset(db)
    item = sealed[1]["items"][0]
    payload = command({
        "evaluation_batch_id": sealed[1]["evaluation_batch_id"],
        "offer_evaluation_id": item["offer_evaluation_id"],
        "offer_revision_id": item["offer_revision_id"],
        "owner_action": "accept_test", "reason": "잠금 후 지출 재조회",
    }, head=sealed[1]["evaluation_batch_id"])
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"
    blocker = psycopg.connect(dsn, autocommit=False)
    blocker.execute(
        """select pg_advisory_xact_lock(hashtextextended(
             'ppl-booking:policy:'||%s::text||':month:'||
             to_char(clock_timestamp() at time zone 'Asia/Seoul','YYYY-MM'),0))""",
        (first.risk["risk_policy_id"],),
    )
    worker_ready = threading.Event()
    worker_state = {}

    def wait_then_decide():
        try:
            with psycopg.connect(dsn, autocommit=True) as connection:
                worker_state["pid"] = connection.execute(
                    "select pg_backend_pid()"
                ).fetchone()[0]
                worker_ready.set()
                auth(connection, OWNER)
                return _rpc(connection, "record_ppl_owner_decision", payload), None
        except psycopg.Error as error:
            return None, error.diag.message_primary

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(wait_then_decide)
            try:
                assert worker_ready.wait(5), "booking worker did not report its PID"
                assert _wait_for_advisory_wait(db, worker_state["pid"]), \
                    "booking worker never reached the policy/month lock"
                late_stamp = db.execute("select clock_timestamp()").fetchone()[0]
                first_item = sealed[0]["items"][0]
                # Test-only explicit stamps isolate the private post-policy-lock
                # refresh. Production writers remain covered by the catalog-
                # derived global-barrier test.
                decision_id = db.execute(
                    """insert into biz.ppl_owner_decisions(
                         evaluation_batch_id,offer_evaluation_id,offer_revision_id,
                         owner_action,reason,created_by,created_at)
                       values(%s,%s,%s,'accept_test',
                         '대기 중 확정된 합성 예약',%s,%s)
                       returning id""",
                    (sealed[0]["evaluation_batch_id"],
                     first_item["offer_evaluation_id"],
                     first_item["offer_revision_id"], OWNER, late_stamp),
                ).fetchone()[0]
                db.execute(
                    """insert into biz.ppl_bookings(
                         choice_set_id,owner_decision_id,offer_revision_id,
                         formula_version_id,risk_policy_id,booking_mode,
                         committed_amount,business_month,booked_by,booked_at)
                       values(%s,%s,%s,%s,%s,'pilot',600,
                         date_trunc('month',%s at time zone 'Asia/Seoul')::date,
                         %s,%s)""",
                    (first.choice["choice_set_id"], decision_id,
                     first_item["offer_revision_id"],
                     first.formula["formula_version_id"],
                     first.risk["risk_policy_id"], late_stamp, OWNER, late_stamp),
                )
            finally:
                # Release the worker before executor shutdown even if a harness
                # assertion or adversarial insert fails.
                blocker.commit()
            result, error_code = future.result(timeout=5)
    finally:
        blocker.rollback(); blocker.close()
    assert result is None and error_code == "PPL_BUDGET_EXCEEDED"


PUBLIC_TASK3_DEFINERS = (
    "create_ppl_formula_version", "approve_ppl_formula_version",
    "create_ppl_risk_policy", "approve_ppl_risk_policy",
    "activate_ppl_policy_pair", "record_ppl_initial_format_ruling",
    "record_ppl_manual_scenarios", "seal_ppl_offer_evaluation",
    "record_ppl_owner_decision", "get_ppl_decision_capabilities",
    "get_ppl_scenario_requirements", "list_ppl_choice_set_cards",
    "get_ppl_offer_comparison", "get_ppl_offer_evidence",
    "get_ppl_revision_history",
)
TASK3_NAMED_HANDLER_DEFINERS = {
    "approve_ppl_formula_version", "approve_ppl_risk_policy",
    "record_ppl_initial_format_ruling", "record_ppl_owner_decision",
}


def test_booking_spend_selector_follows_booking_table_and_indexes():
    policy_sql = Path(
        "supabase/migrations/20260717000500_decision_policy.sql"
    ).read_text()
    evaluation_sql = Path(
        "supabase/migrations/20260717000600_offer_evaluation.sql"
    ).read_text()
    assert "create function decision.booking_spend_as_of" not in policy_sql
    assert "decision.booking_spend_as_of(bigint,text,timestamptz)" not in policy_sql
    assert evaluation_sql.index("create table biz.ppl_bookings") < \
        evaluation_sql.index("create index booking_month_active_idx") < \
        evaluation_sql.index("create function decision.booking_spend_as_of") < \
        evaluation_sql.index("create function decision._ppl_calculate_offer")


def _assert_contract_error(
        error, code: str, *, message_ko: str, path: str | None = None,
        forbidden: str | None = None):
    expected_sqlstate = "42501" if code in {"PPL_NOT_MEMBER", "PPL_NOT_OWNER"} \
        else "P0001"
    assert error.sqlstate == expected_sqlstate
    assert error.diag.message_primary == code
    assert error.diag.message_hint == "ppl-offer-api-v1"
    assert json.loads(error.diag.message_detail) == {
        "code": code, "detail": None, "message_ko": message_ko,
        "path": path,
    }
    if forbidden is not None:
        diagnostics = " ".join(filter(None, (
            str(error), error.diag.message_primary, error.diag.message_detail,
            error.diag.message_hint, error.diag.constraint_name,
            error.diag.table_name,
        )))
        assert forbidden not in diagnostics


def test_every_public_task3_definer_has_outer_redaction_and_auth_first(db):
    rows = dict(db.execute(
        """select p.proname,pg_get_functiondef(p.oid)
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='biz' and p.proname=any(%s)""",
        (list(PUBLIC_TASK3_DEFINERS),),
    ).fetchall())
    assert set(rows) == set(PUBLIC_TASK3_DEFINERS)
    for name, definition in rows.items():
        lowered = definition.lower()
        assert "when sqlstate 'p0004' or others then" in lowered
        assert "get stacked diagnostics" in lowered
        for diagnostic in (
            "returned_sqlstate", "message_text", "pg_exception_detail",
            "pg_exception_hint", "schema_name", "constraint_name",
        ):
            assert diagnostic in lowered
        assert "perform app.ppl_rethrow_or_redact(" in lowered
        assert "when sqlstate 'p0001' then" not in lowered
        assert "when sqlstate '42501' then" not in lowered
        if name != "get_ppl_decision_capabilities":
            first = re.search(r"\bbegin\s+([^;]+);", lowered, re.S).group(1)
            assert first.strip() in {
                "perform app.require_active_owner()",
                "perform app.require_active_member()",
            }
        else:
            first = re.search(r"\bbegin\s+([^;]+);", lowered, re.S).group(1)
            assert first.strip() == "actor:=auth.uid()"
        if name in TASK3_NAMED_HANDLER_DEFINERS:
            assert re.search(
                r"\bend;\s+exception\s+when sqlstate 'p0004' or others then",
                lowered, re.S,
            )


def test_public_command_redacts_internal_constraint_diagnostics(db):
    add_member(db, OWNER); reset(db)
    secret = "task3_secret_constraint_token"
    db.execute(f"""
      create function pg_temp.raise_task3_secret() returns trigger
      language plpgsql as $$ begin
        raise exception using errcode='23514',message='{secret}',
          constraint='{secret}',table='formula_versions';
      end $$
    """)
    db.execute("""
      create trigger task3_internal_probe before insert on decision.formula_versions
      for each row execute function pg_temp.raise_task3_secret()
    """)
    try:
        auth(db, OWNER)
        body = formula_body() | {"version_label":"formula_internal_redaction"}
        with pytest.raises(psycopg.Error) as captured:
            _rpc(db, "create_ppl_formula_version", command(body))
        _assert_contract_error(
            captured.value, "PPL_INTERNAL", message_ko="내부 오류가 발생했습니다.",
            forbidden=secret)
    finally:
        reset(db)
        db.execute("drop trigger if exists task3_internal_probe on decision.formula_versions")


def test_public_read_redacts_private_internal_error(db):
    add_member(db, OWNER); reset(db)
    secret = "task3_secret_read_token"
    with db.transaction(force_rollback=True):
        db.execute(f"""
          create or replace function decision._active_ppl_policy()
          returns setof decision.policy_pair_activation_events
          language plpgsql stable security definer
          set search_path=decision,app,pg_catalog,pg_temp as $$
          begin raise exception using errcode='XX000',message='{secret}'; end $$
        """)
        auth(db, OWNER)
        with pytest.raises(psycopg.Error) as captured:
            db.execute("select biz.get_ppl_decision_capabilities()")
        _assert_contract_error(
            captured.value, "PPL_INTERNAL", message_ko="내부 오류가 발생했습니다.",
            forbidden=secret)
    reset(db)


def test_public_expected_error_is_not_remapped(db):
    add_member(db, OWNER); auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as captured:
        _rpc(db, "get_ppl_offer_evidence", {
            "schema_version": 1, "evaluation_batch_id": 9223372036854775807,
            "section": "ledger", "limit": 1, "after": None,
        })
    _assert_contract_error(
        captured.value, "PPL_NOT_FOUND", message_ko="평가 묶음을 찾을 수 없습니다.",
        path="/evaluation_batch_id")


def test_public_authorization_errors_are_not_remapped_before_parsing(db):
    add_member(db, OWNER)
    add_member(db, OWNER2, role="viewer")
    auth(db, OWNER2)
    with pytest.raises(psycopg.Error) as captured:
        _rpc(db, "create_ppl_formula_version", None)
    _assert_contract_error(
        captured.value, "PPL_NOT_OWNER", message_ko="소유자만 이 작업을 할 수 있습니다.")
    reset(db)
    auth(db, "33333333-3333-4333-8333-333333333333")
    with pytest.raises(psycopg.Error) as captured:
        _rpc(db, "get_ppl_offer_evidence", None)
    _assert_contract_error(
        captured.value, "PPL_NOT_MEMBER", message_ko="활성 사용자만 이용할 수 있습니다.")
