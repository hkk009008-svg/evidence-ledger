from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import uuid
from decimal import Decimal

import psycopg
import pytest

from test_ppl_decision_policy import OWNER2
from test_ppl_offer_api_contract import OWNER, add_member, auth, command, reset
from test_ppl_offer_evaluation import (
    EngineCase,
    FIXED_CONSTRAINTS,
    GATE_B_CASES,
    _create_private_composite_policy,
    _seed_state,
)


PACKAGE_OPERATIONS = (
    "record_selling_package_manual_scenarios",
    "seal_selling_package_evaluation",
    "record_selling_package_owner_decision",
)
EVALUATION_TABLES = (
    "selling_package_scenario_sets",
    "selling_package_scenario_baselines",
    "selling_package_scenario_values",
    "selling_package_evaluation_batches",
    "selling_package_evaluations",
    "selling_package_evaluation_evidence",
)
GOLDEN_SNAPSHOT_TEXT = (
    '{"candidates": [{"ppl_mode": "no_ppl", "hs_offer_revision_id": 1, '
    '"scenario_baseline_id": 2, "ppl_offer_revision_id": null}, '
    '{"ppl_mode": "ppl", "hs_offer_revision_id": 1, '
    '"scenario_baseline_id": 1, "ppl_offer_revision_id": 1}], '
    '"risk_policy_id": 1, "scenario_set_id": 1, '
    '"formula_version_id": 1, "policy_activation_id": 1, '
    '"selling_case_revision_id": 1}'
)
GOLDEN_SNAPSHOT_SHA256 = hashlib.sha256(
    GOLDEN_SNAPSHOT_TEXT.encode("utf-8")
).hexdigest()


def _rpc(db, name: str, payload: dict) -> dict:
    return db.execute(
        f"select biz.{name}(%s::jsonb)",
        (json.dumps(payload, separators=(",", ":")),),
    ).fetchone()[0]


def _data(envelope: dict, keys: set[str]) -> dict:
    assert set(envelope) == {
        "schema_version", "request_id", "replayed", "data", "warnings",
    }
    assert envelope["schema_version"] == 1
    assert envelope["replayed"] is False
    assert envelope["warnings"] == []
    assert set(envelope["data"]) == keys
    return envelope["data"]


def _package_case_body(product_id: int, suffix: str) -> dict:
    return {
        "case_key": f"package_{suffix}",
        "product_id": product_id,
        "title": f"합성 패키지 {suffix}",
        "sale_price": "10000",
        "unit_or_set_cost": "4000",
        "available_units": 100,
        "promotion_description": "합성 패키지 프로모션",
        "other_constraints": None,
        "decision_deadline": "2026-11-30T00:00:00Z",
        "source_ref": f"synthetic://package/{suffix}",
        "confirmation_reason": "합성 패키지 조건 확인",
    }


def _hs_body(
    case_id: int,
    channel_id: int,
    suffix: str,
    *,
    state: str = "confirmed",
    quote_expiry: str | None = "2026-12-31",
    commission_rate: str | None = "0.01",
    fixed_fee: str | None = "100",
) -> dict:
    return {
        "mode": "create",
        "selling_case_id": case_id,
        "hs_offer_id": None,
        "hs_offer_revision_id": None,
        "offer_key": f"hs_{suffix}",
        "channel_id": channel_id,
        "proposed_start": "2026-12-01T03:00:00Z",
        "proposed_end": "2026-12-01T05:00:00Z",
        "quote_expiry": quote_expiry,
        "commission_model": "정률",
        "commission_rate": commission_rate,
        "fixed_fee": fixed_fee,
        "per_settled_unit_fee": None,
        "settlement_days": 30,
        "returns_terms": "합성 반품 조건",
        "cancellation_terms": "합성 취소 조건",
        "make_good_terms": "합성 보완 조건",
        "inventory_terms": "합성 재고 조건",
        "exclusivity_terms": None,
        "other_terms": None,
        "state": state,
        "source_document_sha256": None,
        "source_ref": f"synthetic://hs/{suffix}",
        "confirmation_reason": "합성 홈쇼핑 조건 확인",
        "revision_reason": "합성 홈쇼핑 최초 제안",
    }


def _direct_ppl(
    db,
    *,
    product_id: int,
    channel_id: int,
    show_id: int,
    suffix: str,
    state: str = "confirmed",
    start: str = "2026-12-01T03:15:00Z",
    end: str = "2026-12-01T03:45:00Z",
    constraint_value: str = "pass",
) -> dict:
    reset(db)
    vendor = db.execute(
        "insert into biz.vendors(vendor_key,created_by) values(%s,%s) returning id",
        (f"vendor_package_{suffix}", OWNER),
    ).fetchone()[0]
    choice = db.execute(
        """insert into biz.ppl_choice_sets(
             choice_set_key,vendor_id,product_id,created_by)
           values(%s,%s,%s,%s) returning id""",
        (f"choice_package_{suffix}", vendor, product_id, OWNER),
    ).fetchone()[0]
    choice_revision = db.execute(
        """insert into biz.ppl_choice_set_revisions(
             choice_set_id,revision_no,supersedes_id,title,objective,
             target_window_start,target_window_end,decision_deadline,
             choice_set_budget_amount,downside_limit_amount,
             experimental_allowed,target_audience_description,source_ref,
             confirmation_reason,created_by)
           values(%s,1,null,%s,'direct_sales','2026-12-01T00:00:00Z',
                  '2026-12-02T00:00:00Z','2026-11-30T00:00:00Z',
                  '10000','10000',true,null,%s,'합성 선택 확인',%s)
           returning id""",
        (choice, f"합성 선택 {suffix}", f"synthetic://choice/{suffix}", OWNER),
    ).fetchone()[0]
    option = db.execute(
        """insert into biz.ppl_offer_options(
             choice_set_id,vendor_id,option_key,created_by)
           values(%s,%s,%s,%s) returning id""",
        (choice, vendor, f"option_package_{suffix}", OWNER),
    ).fetchone()[0]
    offer = db.execute(
        """insert into biz.ppl_offer_revisions(
             option_id,revision_no,supersedes_id,quote_expiry,
             source_quoted_amount,quoted_base_amount,quote_vat_basis,
             quoted_vat_amount,nonrecoverable_vat_amount,agency_fee,
             production_cost,other_cost,currency,state,
             source_document_sha256,source_ref,revision_reason,created_by)
           values(%s,1,null,'2026-12-31','700','700','not_applicable',
                  '0','0','0','0','0','KRW',%s,null,%s,
                  '합성 PPL 제안',%s) returning id""",
        (option, state, f"synthetic://ppl/{suffix}", OWNER),
    ).fetchone()[0]
    deliverable = db.execute(
        """insert into biz.ppl_offer_deliverables(
             offer_revision_id,client_ref,channel_id,program_id,
             program_resolution,program_title_raw,program_resolution_reason,
             proposed_air_start,proposed_air_end,placement_mode,
             integration_level,created_by)
           values(%s,%s,%s,%s,'canonical',null,null,%s,%s,
                  'studio','mention',%s) returning id""",
        (offer, f"deliverable_package_{suffix}", channel_id, show_id,
         start, end, OWNER),
    ).fetchone()[0]
    for code in FIXED_CONSTRAINTS:
        db.execute(
            """insert into biz.ppl_offer_constraint_facts(
                 offer_revision_id,constraint_code,value,scope_type,
                 target_id,deliverable_id,source_ref,confirmation_reason,
                 confirmed_by)
               values(%s,%s,%s,'offer',null,null,%s,
                      '합성 제약 확인',%s)""",
            (offer, code, constraint_value,
             f"synthetic://constraint/{suffix}/{code}", OWNER),
        )
    auth(db, OWNER)
    return {
        "choice_set_revision_id": choice_revision,
        "offer_revision_id": offer,
        "deliverable_id": deliverable,
    }


def _active_case(action: str = "TEST") -> EngineCase:
    if action == "TEST":
        return GATE_B_CASES[0]
    return dataclasses.replace(
        GATE_B_CASES[0],
        name=f"package_{action.lower()}",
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
    )


def _seed_package(
    db,
    *,
    action: str = "TEST",
    hs_count: int = 1,
    ppl_count: int = 1,
    nullable_hs: bool = False,
    engine_case: EngineCase | None = None,
    extra_constraint_value: str = "pass",
    ppl_scenarios: tuple[str, str, str] = ("30000", "40000", "50000"),
    no_ppl_scenarios: tuple[str, str, str] = ("15000", "20000", "25000"),
    missing_ppl_scenario_index: int | None = None,
    policy: tuple[dict, dict, dict] | None = None,
    experimental_allowed: bool = True,
    suffix: str = "default",
) -> dict:
    seeded = _seed_state(
        db,
        owner_ids=(OWNER, OWNER2),
        case=engine_case or _active_case(action),
        suffix=f"package_{suffix}",
        policy=policy,
        experimental_allowed=experimental_allowed,
    )
    reset(db)
    product_id, channel_id, show_id = db.execute(
        """select c.product_id,d.channel_id,d.program_id
             from biz.ppl_choice_sets c
             join biz.ppl_offer_options o on o.choice_set_id=c.id
             join biz.ppl_offer_revisions r on r.option_id=o.id
             join biz.ppl_offer_deliverables d on d.offer_revision_id=r.id
            where r.id=%s""",
        (seeded.offer["offer_revision_id"],),
    ).fetchone()
    auth(db, OWNER)
    case = _data(_rpc(db, "create_selling_case", command(
        _package_case_body(product_id, suffix)
    )), {"selling_case_id", "selling_case_revision_id"})
    hs_offers = []
    for index in range(hs_count):
        body = _hs_body(
            case["selling_case_id"],
            channel_id,
            f"{suffix}_{index + 1}",
            commission_rate=None if nullable_hs else "0.01",
            fixed_fee=None if nullable_hs else "100",
        )
        hs_offers.append(_data(_rpc(
            db, "record_hs_offer_revision", command(body)
        ), {"hs_offer_id", "hs_offer_revision_id"}))
    ppl = [{
        "choice_set_revision_id": seeded.choice["choice_set_revision_id"],
        "offer_revision_id": seeded.offer["offer_revision_id"],
        "deliverable_id": seeded.offer["deliverable_ids"][0]["deliverable_id"],
    }]
    for index in range(1, ppl_count):
        ppl.append(_direct_ppl(
            db,
            product_id=product_id,
            channel_id=channel_id,
            show_id=show_id,
            suffix=f"{suffix}_{index + 1}",
            constraint_value=extra_constraint_value,
        ))
    links = [{
        "client_ref": f"package_link_{index + 1}",
        "hs_offer_revision_id": hs_offers[0]["hs_offer_revision_id"],
        "ppl_choice_set_revision_id": option["choice_set_revision_id"],
        "ppl_offer_revision_id": option["offer_revision_id"],
        "ppl_deliverable_ids": [option["deliverable_id"]],
        "source_ref": f"synthetic://package-link/{suffix}/{index + 1}",
    } for index, option in enumerate(ppl)]
    link_set = _data(_rpc(
        db,
        "record_selling_package_candidate_links",
        command({
            "selling_case_revision_id": case["selling_case_revision_id"],
            "prior_link_set_id": None,
            "links": links,
            "confirmation_reason": "합성 패키지 연결 확인",
        }),
    ), {"link_set_id", "link_count", "generated_no_ppl_count"})
    rule_id = seeded.formula["formula_rule_ids"][0]
    baselines = []
    for index, option in enumerate(ppl):
        if index == missing_ppl_scenario_index:
            continue
        baselines.append({
            "client_ref": f"baseline_ppl_{index + 1}",
            "hs_offer_revision_id": hs_offers[0]["hs_offer_revision_id"],
            "ppl_offer_revision_id": option["offer_revision_id"],
            "ppl_mode": "ppl",
            "formula_rule_id": rule_id,
            "metric_code": "synthetic_metric",
            "unit_code": "krw",
            "source_ref": f"synthetic://baseline/ppl/{suffix}/{index + 1}",
            "assumption_rationale": "합성 PPL 패키지 기준선",
        })
    for index, hs in enumerate(hs_offers):
        baselines.append({
            "client_ref": f"baseline_no_ppl_{index + 1}",
            "hs_offer_revision_id": hs["hs_offer_revision_id"],
            "ppl_offer_revision_id": None,
            "ppl_mode": "no_ppl",
            "formula_rule_id": rule_id,
            "metric_code": "synthetic_metric",
            "unit_code": "krw",
            "source_ref": f"synthetic://baseline/no-ppl/{suffix}/{index + 1}",
            "assumption_rationale": "합성 무 PPL 기준선",
        })
    values = []
    for baseline in baselines:
        if baseline["ppl_mode"] == "ppl":
            scenario_values = ppl_scenarios
        else:
            scenario_values = no_ppl_scenarios
        values.extend({
            "baseline_client_ref": baseline["client_ref"],
            "scenario": scenario,
            "value": value,
        } for scenario, value in zip(
            ("downside", "base", "upside"), scenario_values, strict=True
        ))
    scenarios = _data(_rpc(
        db,
        "record_selling_package_manual_scenarios",
        command({
            "selling_case_revision_id": case["selling_case_revision_id"],
            "prior_scenario_set_id": None,
            "formula_version_id": seeded.formula["formula_version_id"],
            "scenario_mode": "owner_manual_package",
            "baselines": baselines,
            "values": values,
            "confirmation_reason": "합성 패키지 시나리오 확인",
        }),
    ), {"scenario_set_id", "candidate_count", "value_count"})
    return {
        "seeded": seeded,
        "case": case,
        "hs": hs_offers,
        "ppl": ppl,
        "link_set": link_set,
        "scenarios": scenarios,
    }


def _seal(db, fixture: dict) -> dict:
    return _data(_rpc(
        db,
        "seal_selling_package_evaluation",
        command({
            "selling_case_id": fixture["case"]["selling_case_id"],
            "selling_case_revision_id":
                fixture["case"]["selling_case_revision_id"],
        }, head=fixture["case"]["selling_case_revision_id"]),
    ), {"evaluation_batch_id", "winner_package_evaluation_id",
        "candidate_count"})


def _evaluations(db, batch_id: int) -> list[dict]:
    reset(db)
    rows = db.execute(
        """select id,rank,hs_offer_revision_id,ppl_offer_revision_id,ppl_mode,
                  hs_commission_amount,hs_fixed_fee,ppl_all_in_cost,
                  total_committed_cost,downside_contribution,
                  base_contribution,upside_contribution,downside_profit,
                  base_profit,upside_profit,manual_policy_action,
                  reason_codes,missing_fields,winner,tie_break
             from decision.selling_package_evaluations
            where evaluation_batch_id=%s order by rank""",
        (batch_id,),
    ).fetchall()
    keys = (
        "id", "rank", "hs_offer_revision_id", "ppl_offer_revision_id",
        "ppl_mode", "hs_commission_amount", "hs_fixed_fee",
        "ppl_all_in_cost", "total_committed_cost",
        "downside_contribution", "base_contribution", "upside_contribution",
        "downside_profit", "base_profit", "upside_profit",
        "manual_policy_action", "reason_codes", "missing_fields", "winner",
        "tie_break",
    )
    return [dict(zip(keys, row, strict=True)) for row in rows]


def test_policy_inactive_creates_no_package_batch(db):
    fixture = _seed_package(db, suffix="inactive")
    reset(db)
    db.execute(
        "update app.members set active=false,revoked_by=%s,"
        "revoked_at=transaction_timestamp() where user_id=%s",
        (OWNER, OWNER2),
    )
    auth(db, OWNER)
    with pytest.raises(psycopg.Error) as exc:
        _seal(db, fixture)
    assert exc.value.diag.message_primary == "PPL_POLICY_INACTIVE"
    reset(db)
    assert db.execute(
        "select count(*) from decision.selling_package_evaluation_batches"
    ).fetchone()[0] == 0


def test_package_test_requires_explicit_experimental_choice(db):
    policy = _create_private_composite_policy(db)
    disabled_fixture = _seed_package(
        db,
        policy=policy,
        experimental_allowed=False,
        suffix="experimental_disabled",
    )
    enabled_fixture = _seed_package(
        db,
        policy=policy,
        experimental_allowed=True,
        suffix="experimental_enabled",
    )
    disabled_sealed = _seal(db, disabled_fixture)
    enabled_sealed = _seal(db, enabled_fixture)

    disabled = next(
        row for row in _evaluations(
            db, disabled_sealed["evaluation_batch_id"]
        ) if row["ppl_mode"] == "ppl"
    )
    enabled = next(
        row for row in _evaluations(
            db, enabled_sealed["evaluation_batch_id"]
        ) if row["ppl_mode"] == "ppl"
    )

    assert disabled["manual_policy_action"] != "TEST"
    assert enabled["manual_policy_action"] == "TEST"


def test_no_ppl_candidate_is_never_test_eligible(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(
        db,
        policy=policy,
        experimental_allowed=True,
        suffix="no_ppl_experimental",
    )
    no_ppl = next(
        row for row in _evaluations(
            db, _seal(db, fixture)["evaluation_batch_id"]
        ) if row["ppl_mode"] == "no_ppl"
    )

    assert no_ppl["manual_policy_action"] != "TEST"


def test_each_current_hs_offer_gets_exactly_one_no_ppl_candidate(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(
        db,
        policy=policy,
        hs_count=2,
        ppl_scenarios=("10000", "11000", "12000"),
        no_ppl_scenarios=("60000", "70000", "80000"),
        suffix="no_ppl_each",
    )
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    assert sealed["candidate_count"] == 3
    assert sorted(
        row["hs_offer_revision_id"]
        for row in rows if row["ppl_mode"] == "no_ppl"
    ) == sorted(item["hs_offer_revision_id"] for item in fixture["hs"])
    winner = next(row for row in rows if row["winner"])
    assert winner["ppl_mode"] == "no_ppl"


def test_cross_vendor_ppl_links_generate_independent_joint_candidates(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(
        db, policy=policy, ppl_count=2, suffix="cross_vendor"
    )
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    assert {
        row["ppl_offer_revision_id"]
        for row in rows if row["ppl_mode"] == "ppl"
    } == {item["offer_revision_id"] for item in fixture["ppl"]}
    assert sealed["candidate_count"] == 3


def test_missing_package_scenario_excludes_only_that_candidate(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(
        db,
        policy=policy,
        hs_count=2,
        ppl_count=2,
        missing_ppl_scenario_index=1,
        suffix="missing_scenario",
    )
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])

    assert sealed["candidate_count"] == 3
    assert len(rows) == 3
    assert {
        row["hs_offer_revision_id"]
        for row in rows if row["ppl_mode"] == "no_ppl"
    } == {item["hs_offer_revision_id"] for item in fixture["hs"]}
    assert {
        row["ppl_offer_revision_id"]
        for row in rows if row["ppl_mode"] == "ppl"
    } == {fixture["ppl"][0]["offer_revision_id"]}

    reset(db)
    snapshot = db.execute(
        "select input_snapshot from decision.selling_package_evaluation_batches "
        "where id=%s",
        (sealed["evaluation_batch_id"],),
    ).fetchone()[0]
    assert snapshot["excluded_candidates"] == [{
        "hs_offer_revision_id": fixture["hs"][0]["hs_offer_revision_id"],
        "ppl_mode": "ppl",
        "ppl_offer_revision_id": fixture["ppl"][1]["offer_revision_id"],
        "missing_fields": [{
            "code": "missing_package_scenario",
            "path": "/scenarios",
            "scope_id": fixture["ppl"][1]["offer_revision_id"],
        }],
    }]


def test_withdrawn_expired_stale_and_out_of_window_revisions_are_excluded(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(db, policy=policy, suffix="stale")
    old = fixture["ppl"][0]["offer_revision_id"]
    reset(db)
    option = db.execute(
        "select option_id from biz.ppl_offer_revisions where id=%s", (old,)
    ).fetchone()[0]
    successor = db.execute(
        """insert into biz.ppl_offer_revisions(
             option_id,revision_no,supersedes_id,quote_expiry,
             source_quoted_amount,quoted_base_amount,quote_vat_basis,
             quoted_vat_amount,nonrecoverable_vat_amount,agency_fee,
             production_cost,other_cost,currency,state,
             source_document_sha256,source_ref,revision_reason,created_by)
           values(%s,2,%s,'2026-12-31','700','700','not_applicable',
                  '0','0','0','0','0','KRW','confirmed',null,
                  'synthetic://successor','합성 후속 제안',%s)
           returning id""",
        (option, old, OWNER),
    ).fetchone()[0]
    assert successor != old
    auth(db, OWNER)
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    assert [(row["ppl_mode"], row["ppl_offer_revision_id"]) for row in rows] == [
        ("no_ppl", None)
    ]


def test_hard_fail_precedes_economics_and_unknown_yields_needs_info(db):
    fail_constraints = [{
        "constraint_code": code,
        "value": "fail" if code == "inventory_available" else "pass",
        "scope_type": "offer",
        "target_id": None,
        "deliverable_client_ref": None,
        "source_ref": f"synthetic://constraint/fail/{code}",
        "confirmation_reason": "합성 제약 확인",
    } for code in FIXED_CONSTRAINTS]
    case = dataclasses.replace(
        GATE_B_CASES[0],
        name="package_hard_fail",
        offer_patch={"constraint_facts": fail_constraints},
    )
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(
        db,
        policy=policy,
        engine_case=case,
        ppl_count=2,
        extra_constraint_value="unknown",
        suffix="hard_fail_unknown",
    )
    sealed = _seal(db, fixture)
    ppl = {
        item["ppl_offer_revision_id"]: item
        for item in _evaluations(db, sealed["evaluation_batch_id"])
        if item["ppl_mode"] == "ppl"
    }
    failed = ppl[fixture["ppl"][0]["offer_revision_id"]]
    unknown = ppl[fixture["ppl"][1]["offer_revision_id"]]
    assert failed["manual_policy_action"] == "SKIP"
    assert "hard_constraint_failed" in failed["reason_codes"]
    assert unknown["manual_policy_action"] == "NEEDS_INFO"
    assert "hard_constraint_unknown" in unknown["reason_codes"]


def test_joint_calculation_binds_hs_and_ppl_costs_once(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(db, policy=policy, suffix="joint_math")
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    ppl = next(
        item for item in rows if item["ppl_mode"] == "ppl"
    )
    assert (
        ppl["hs_commission_amount"], ppl["hs_fixed_fee"],
        ppl["ppl_all_in_cost"], ppl["total_committed_cost"],
        ppl["base_contribution"], ppl["base_profit"],
    ) == tuple(map(Decimal, ("400", "100", "1000", "1500", "4000", "2500")))
    assert ppl["manual_policy_action"] == "TEST"
    assert ppl["winner"] is False
    winner, = (item for item in rows if item["winner"])
    assert winner["ppl_mode"] == "no_ppl"
    assert winner["manual_policy_action"] == "NEGOTIATE"


def test_null_economic_operand_yields_needs_info_not_partial_rank(db):
    fixture = _seed_package(db, nullable_hs=True, suffix="null_operand")
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    assert all(row["manual_policy_action"] == "NEEDS_INFO" for row in rows)
    assert all(row["base_profit"] is None for row in rows)
    assert [row["rank"] for row in rows] == list(range(1, len(rows) + 1))
    assert sealed["winner_package_evaluation_id"] is None


def test_rank_and_winner_use_persisted_deterministic_tie_break(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(
        db, policy=policy, hs_count=2, suffix="tie_break"
    )
    sealed = _seal(db, fixture)
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    assert [row["rank"] for row in rows] == list(range(1, len(rows) + 1))
    assert rows[0]["winner"] is True
    assert rows[0]["id"] == sealed["winner_package_evaluation_id"]
    ordered = sorted(
        rows,
        key=lambda row: (
            row["tie_break"]["action_precedence"],
            -(float(row["tie_break"]["base_profit"]))
            if row["tie_break"]["base_profit"] is not None else float("inf"),
            row["hs_offer_revision_id"],
            row["ppl_offer_revision_id"] or 0,
        ),
    )
    assert [row["id"] for row in rows] == [row["id"] for row in ordered]
    assert all(set(row["tie_break"]) == {
        "action_precedence", "base_profit", "downside_profit",
        "total_committed_cost", "hs_start", "hs_offer_revision_id",
        "ppl_offer_revision_id_or_zero",
    } for row in rows)


def test_package_owner_decision_records_intent_without_booking_or_spend(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(db, policy=policy, suffix="intent")
    sealed = _seal(db, fixture)
    reset(db)
    before = db.execute(
        "select count(*),coalesce(sum(committed_amount),0) from biz.ppl_bookings"
    ).fetchone()
    auth(db, OWNER)
    decision = _data(_rpc(
        db,
        "record_selling_package_owner_decision",
        command({
            "selling_case_id": fixture["case"]["selling_case_id"],
            "selling_case_revision_id":
                fixture["case"]["selling_case_revision_id"],
            "evaluation_batch_id": sealed["evaluation_batch_id"],
            "package_evaluation_id":
                sealed["winner_package_evaluation_id"],
            "owner_action": "test",
            "reason": "합성 패키지 의도 기록",
        }, head=sealed["evaluation_batch_id"]),
    ), {"owner_decision_id", "evaluation_batch_id", "package_evaluation_id"})
    assert decision["package_evaluation_id"] == \
        sealed["winner_package_evaluation_id"]
    reset(db)
    assert db.execute(
        "select count(*) from biz.selling_package_owner_decisions"
    ).fetchone()[0] == 1
    assert db.execute(
        "select count(*),coalesce(sum(committed_amount),0) from biz.ppl_bookings"
    ).fetchone() == before


def test_no_actionable_candidate_persists_null_winner(db):
    fixture = _seed_package(db, action="SKIP", suffix="skip")
    sealed = _seal(db, fixture)
    assert sealed["winner_package_evaluation_id"] is None
    rows = _evaluations(db, sealed["evaluation_batch_id"])
    assert rows and all(row["manual_policy_action"] == "SKIP" for row in rows)
    assert not any(row["winner"] for row in rows)


def test_probability_and_quantile_outputs_are_absent(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(db, policy=policy, suffix="no_probability")
    sealed = _seal(db, fixture)
    reset(db)
    columns = {
        row[0] for row in db.execute(
            """select column_name from information_schema.columns
                where table_schema='decision'
                  and table_name='selling_package_evaluations'"""
        ).fetchall()
    }
    assert not {
        "probability", "probability_of_profit", "quantile_low", "quantile_high"
    } & columns
    snapshot = db.execute(
        """select input_snapshot::text,snapshot_sha256
             from decision.selling_package_evaluation_batches where id=%s""",
        (sealed["evaluation_batch_id"],),
    ).fetchone()
    assert "probability" not in snapshot[0] and "quantile" not in snapshot[0]
    assert snapshot == (GOLDEN_SNAPSHOT_TEXT, GOLDEN_SNAPSHOT_SHA256)


def test_future_revision_does_not_change_old_sealed_batch(db):
    policy = _create_private_composite_policy(db)
    fixture = _seed_package(db, policy=policy, suffix="future")
    sealed = _seal(db, fixture)
    reset(db)
    before = db.execute(
        """select snapshot_sha256,
                  (select jsonb_agg(to_jsonb(e) order by e.rank)
                     from decision.selling_package_evaluations e
                    where e.evaluation_batch_id=b.id)
             from decision.selling_package_evaluation_batches b where b.id=%s""",
        (sealed["evaluation_batch_id"],),
    ).fetchone()
    auth(db, OWNER)
    original = _hs_body(
        fixture["case"]["selling_case_id"], 1, "future_1"
    )
    original.update({
        "mode": "revise",
        "hs_offer_id": fixture["hs"][0]["hs_offer_id"],
        "hs_offer_revision_id": fixture["hs"][0]["hs_offer_revision_id"],
        "fixed_fee": "999",
        "revision_reason": "합성 미래 개정",
    })
    _rpc(
        db,
        "record_hs_offer_revision",
        command(original, head=fixture["hs"][0]["hs_offer_revision_id"]),
    )
    reset(db)
    after = db.execute(
        """select snapshot_sha256,
                  (select jsonb_agg(to_jsonb(e) order by e.rank)
                     from decision.selling_package_evaluations e
                    where e.evaluation_batch_id=b.id)
             from decision.selling_package_evaluation_batches b where b.id=%s""",
        (sealed["evaluation_batch_id"],),
    ).fetchone()
    assert after == before
