from __future__ import annotations

import concurrent.futures
import copy
import dataclasses
import hashlib
import json
import re
import threading
from pathlib import Path

import psycopg
import pytest

from test_ppl_decision_policy import OWNER2, formula_body, risk_body
from test_ppl_offer_api_contract import (
    OWNER, _db_dsn, _noncanonical_base64url_alias,
    _wait_for_advisory_wait, add_member, auth, command, reset,
)
from test_ppl_offer_evaluation import (
    GATE_B_CASES, SUPPORTED_PACKAGE_ALLOCATION_MODE, SeededOffer, _data,
    _needs_info_case, _rpc, _seed_state,
)
from test_ppl_offer_domain import (
    _mask_sql_noncode, _participating_relations,
    _production_function_participant_mutations,
    _production_python_participant_mutations,
)
from test_ppl_offer_write_path import _choice_body, _create_vendor, _seed_refs

GOLDEN_SNAPSHOT_TEXT = (
    '{"offers": [{"fixture": "offer"}], "vendor": {"fixture": "vendor"}, '
    '"formula": {"fixture": "formula"}, "results": [{"fixture": "result"}], '
    '"targets": [{"fixture": "target"}], "scenarios": [{"fixture": "scenario"}], '
    '"activation": {"fixture": "activation"}, '
    '"choice_set": {"fixture": "choice_set"}, '
    '"constraints": [{"fixture": "constraint"}], '
    '"risk_policy": {"fixture": "risk_policy"}, '
    '"booked_spend": {"fixture": "booked_spend"}, '
    '"deliverables": [{"fixture": "deliverable"}], '
    '"contract_version": "ppl-offer-api-v1", '
    '"decision_cutoff_at": "2026-01-02T03:04:05.000006Z", '
    '"snapshot_hash_contract": "pg-jsonb-text-v1"}'
)
GOLDEN_SNAPSHOT_SHA256 = \
    "69feec4204fe1044989ce10ee6bad2d69246be8fcfc4be9e97c21dc5e90c93f5"


def test_private_snapshot_builder_full_text_and_sha_golden(db):
    components = (
        {"fixture":"choice_set"}, {"fixture":"vendor"},
        [{"fixture":"target"}], [{"fixture":"offer"}],
        [{"fixture":"constraint"}], [{"fixture":"deliverable"}],
        {"fixture":"formula"}, {"fixture":"risk_policy"},
        {"fixture":"activation"}, [{"fixture":"scenario"}],
        {"fixture":"booked_spend"}, [{"fixture":"result"}],
    )
    reset(db)
    text, digest = db.execute(
        """select input_snapshot::text,snapshot_sha256
             from decision._ppl_build_snapshot(
               %s::timestamptz,
               %s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,
               %s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,
               %s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb)""",
        ("2026-01-02T03:04:05.000006Z", *(
            json.dumps(value, separators=(",", ":")) for value in components
        )),
    ).fetchone()
    assert text == GOLDEN_SNAPSHOT_TEXT
    assert digest == GOLDEN_SNAPSHOT_SHA256
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == \
        GOLDEN_SNAPSHOT_SHA256


@dataclasses.dataclass(frozen=True)
class CutoffFixture:
    seeded: SeededOffer
    cutoff: object
    original_snapshot_text: str
    original_snapshot_sha256: str
    vendor_id: int
    vendor_revision_id: int
    scenario_set_id: int
    slot_id: int
    t0_booking_amount: int
    successor_vendor_revision_id: int
    successor_choice_revision_id: int
    successor_offer_revision_id: int
    successor_policy_activation_id: int


def _record_successor_offer(db, seeded: SeededOffer) -> dict:
    old = seeded.offer
    row = db.execute(
        """select o.option_key,r.quote_expiry,r.source_quoted_amount,
                  r.quoted_base_amount,r.quote_vat_basis,r.quoted_vat_amount,
                  r.nonrecoverable_vat_amount,r.agency_fee,r.production_cost,
                  r.other_cost,r.currency,r.source_document_sha256,r.source_ref
             from biz.ppl_offer_options o
             join biz.ppl_offer_revisions r on r.id=%s and r.option_id=o.id""",
        (old["offer_revision_id"],),
    ).fetchone()
    body = {
        "mode": "revise", "choice_set_id": seeded.choice["choice_set_id"],
        "option_id": old["option_id"], "offer_revision_id": old["offer_revision_id"],
        "option_key": row[0], "quote_expiry": row[1].isoformat(),
        "source_quoted_amount": str(row[2] + 1),
        "quoted_base_amount": str(row[3] + 1),
        "quote_vat_basis": row[4], "quoted_vat_amount": str(row[5]),
        "nonrecoverable_vat_amount": str(row[6]), "agency_fee": str(row[7]),
        "production_cost": str(row[8]), "other_cost": str(row[9]),
        "currency": row[10], "state": "confirmed",
        "source_document_sha256": row[11], "source_ref": row[12],
        "revision_reason": "합성 t2 후속 제안",
        "deliverables": [{
            "client_ref": "deliverable_cutoff_t2", "channel_id": d[0],
            "program": {"mode": "canonical", "program_id": d[1],
                        "raw_title": None, "reason": None},
            "proposed_air_start": d[2].isoformat().replace("+00:00", "Z"),
            "proposed_air_end": d[3].isoformat().replace("+00:00", "Z"),
            "placement_mode": d[4], "integration_level": d[5],
            "duration_seconds": d[6], "exposure_count": d[7],
            "product_used_by_cast": d[8], "brand_name_spoken": d[9],
            "close_up_guaranteed": d[10], "category_exclusivity": d[11],
            "replay_included": d[12], "ott_included": d[13],
            "online_clip_included": d[14], "clip_usage_rights": d[15],
            "make_good_terms": d[16], "cancellation_terms": d[17],
            "guarantee_text": d[18], "notes": d[19],
        } for d in db.execute(
            """select channel_id,program_id,proposed_air_start,proposed_air_end,
                      placement_mode,integration_level,duration_seconds,exposure_count,
                      product_used_by_cast,brand_name_spoken,close_up_guaranteed,
                      category_exclusivity,replay_included,ott_included,
                      online_clip_included,clip_usage_rights,make_good_terms,
                      cancellation_terms,guarantee_text,notes
                 from biz.ppl_offer_deliverables where offer_revision_id=%s order by id""",
            (old["offer_revision_id"],),
        ).fetchall()],
        "constraint_facts": [{
            "constraint_code": f[0], "value": f[1], "scope_type": f[2],
            "target_id": f[3], "deliverable_client_ref": f[4],
            "source_ref": f[5], "confirmation_reason": f[6],
        } for f in db.execute(
            """select f.constraint_code,f.value,f.scope_type,f.target_id,
                      d.client_ref,f.source_ref,f.confirmation_reason
                 from biz.ppl_offer_constraint_facts f
                 left join biz.ppl_offer_deliverables d on d.id=f.deliverable_id
                where f.offer_revision_id=%s order by f.id""",
            (old["offer_revision_id"],),
        ).fetchall()],
    }
    return _data(_rpc(db, "record_ppl_offer_revision", command(
        body, head=old["offer_revision_id"])), {
            "choice_set_id", "option_id", "offer_revision_id", "revision_no", "state",
            "deliverable_ids", "constraint_fact_ids",
        })


def test_public_seal_waits_for_preexisting_writer_and_uses_post_lock_cutoff(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=_needs_info_case("seal_barrier"),
        suffix="seal_barrier",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    reset(db)
    writer_ready = threading.Event()
    release_writer = threading.Event()
    sealer_pid_ready = threading.Event()
    state = {}

    def writer():
        with psycopg.connect(_db_dsn(db), autocommit=False) as connection:
            auth(connection, OWNER)
            successor = _record_successor_offer(connection, seeded)
            writer_ready.set()
            assert release_writer.wait(5)
            connection.commit()
            return successor

    def seal():
        with psycopg.connect(_db_dsn(db), autocommit=True) as connection:
            auth(connection, OWNER)
            state["sealer_pid"] = connection.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            sealer_pid_ready.set()
            return _rpc(
                connection, "seal_ppl_offer_evaluation", seeded.seal_command,
            )["data"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        pending_writer = pool.submit(writer)
        assert writer_ready.wait(5)
        pending_seal = pool.submit(seal)
        assert sealer_pid_ready.wait(5)
        try:
            assert _wait_for_advisory_wait(db, state["sealer_pid"])
        finally:
            release_writer.set()
        successor = pending_writer.result(timeout=5)
        sealed = pending_seal.result(timeout=5)

    successor_item = next(
        item for item in sealed["items"]
        if item["offer_revision_id"] == successor["offer_revision_id"]
    )
    assert successor_item["manual_policy_action"] == "NEEDS_INFO"
    assert [field["code"] for field in successor_item["missing_fields"]] == [
        "missing_scenario",
    ]
    assert db.execute(
        """select r.created_at<b.decision_cutoff_at
             from biz.ppl_offer_revisions r
             join decision.evaluation_batches b on b.id=%s
            where r.id=%s""",
        (sealed["evaluation_batch_id"], successor["offer_revision_id"]),
    ).fetchone() == (True,)


def _record_vendor_successor(db, seeded: SeededOffer) -> tuple[int, int, int]:
    vendor_id, revision_id, vendor_key = db.execute(
        """select c.vendor_id,h.id,v.vendor_key from biz.ppl_choice_sets c
             join biz.vendors v on v.id=c.vendor_id
             join biz.vendor_heads h on h.vendor_id=c.vendor_id
            where c.id=%s""",
        (seeded.choice["choice_set_id"],),
    ).fetchone()
    result = _data(_rpc(db, "revise_ppl_vendor", command({
        "vendor_id": vendor_id, "vendor_revision_id": revision_id,
        "vendor_key": vendor_key,
        "name_ko": "합성 공급자 cutoff t2", "vendor_type": "other",
        "contact_note": None, "active": True,
        "source_ref": "synthetic://vendor/cutoff-t2",
        "confirmation_reason": "합성 공급자 t2 확인",
        "revision_reason": "합성 공급자 t2 개정",
    }, head=revision_id)), {
        "vendor_id", "vendor_revision_id", "revision_no", "vendor_key", "active",
    })
    return vendor_id, revision_id, result["vendor_revision_id"]


def _record_choice_successor(db, seeded: SeededOffer, slot_id: int) -> int:
    result = _data(_rpc(db, "revise_ppl_choice_set", command({
        "choice_set_id": seeded.choice["choice_set_id"],
        "choice_set_revision_id": seeded.choice["choice_set_revision_id"],
        "title": "합성 선택 cutoff t2", "objective": "direct_sales",
        "target_window_start": "2026-12-01T03:00:00Z",
        "target_window_end": "2026-12-02T03:00:00Z",
        "decision_deadline": "2026-11-30T03:00:00Z",
        "choice_set_budget_amount": "3000", "downside_limit_amount": "1000",
        "experimental_allowed": True, "target_audience_description": "합성 대상",
        "source_ref": "synthetic://choice/cutoff-t2",
        "confirmation_reason": "합성 선택 t2 확인", "reopen": False,
        "revision_reason": "합성 선택 t2 개정",
        "targets": [{
            "client_ref": "target_cutoff_t2", "slot_id": slot_id,
            "window_label": None, "weight": "1", "primary_target": True,
            "commission_model_assumption": None,
            "source_ref": "synthetic://target/cutoff-t2",
            "confirmation_reason": "합성 대상 t2 확인",
        }],
    }, head=seeded.choice["choice_set_revision_id"])), {
        "choice_set_id", "choice_set_revision_id", "revision_no",
        "lifecycle_status", "target_ids",
    })
    return result["choice_set_revision_id"]


def test_choice_history_keeps_revision_reason_when_lifecycle_state_advances(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0],
        suffix="choice_history_reason",
    )
    slot_id = db.execute(
        "select slot_id from biz.ppl_choice_set_targets where id=%s",
        (seeded.choice["target_ids"][0]["target_id"],),
    ).fetchone()[0]
    revision_id = _record_choice_successor(db, seeded, slot_id)
    reset(db)
    db.execute(
        """insert into biz.ppl_choice_set_events(
             choice_set_id,choice_set_revision_id,event_type,reason,created_by)
           values(%s,%s,'cancelled','합성 후속 취소',%s)""",
        (seeded.choice["choice_set_id"], revision_id, OWNER),
    )
    auth(db, OWNER)
    history = _rpc(db, "get_ppl_revision_history", {
        "schema_version": 1, "entity_type": "choice_set",
        "entity_id": seeded.choice["choice_set_id"],
        "limit": 50, "after": None,
    })["data"]
    item = next(row for row in history["items"] if row["id"] == revision_id)
    assert item["reason"] == "합성 선택 t2 개정"
    assert item["state"] == "cancelled"


def _activate_policy_successor(db, seeded: SeededOffer) -> int:
    formula_document = formula_body()
    formula_document["version_label"] = "formula_synthetic_cutoff_t2"
    risk_document = risk_body()
    risk_document["version_label"] = "risk_synthetic_cutoff_t2"
    formula = _data(_rpc(db, "create_ppl_formula_version", command(formula_document)), {
        "formula_version_id", "version_label", "rule_set_sha256", "formula_rule_ids",
        "scenario_mode", "counterfactual_method", "scenario_input_scale",
    })
    risk = _data(_rpc(db, "create_ppl_risk_policy", command(risk_document)), {
        "risk_policy_id", "version_label", "policy_sha256",
    })
    for owner in (OWNER, OWNER2):
        reset(db); auth(db, owner)
        _data(_rpc(db, "approve_ppl_formula_version", command({
            "formula_version_id": formula["formula_version_id"],
            "rule_set_sha256": formula["rule_set_sha256"],
            "approval_reason": "합성 t2 승인",
        }, head=formula["formula_version_id"])), {
            "formula_version_id", "formula_approval_id", "rule_set_sha256",
            "distinct_active_owner_approval_count",
        })
        _data(_rpc(db, "approve_ppl_risk_policy", command({
            "risk_policy_id": risk["risk_policy_id"],
            "policy_sha256": risk["policy_sha256"],
            "approval_reason": "합성 t2 승인",
        }, head=risk["risk_policy_id"])), {
            "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
            "distinct_active_owner_approval_count",
        })
    reset(db); auth(db, OWNER)
    activation = _data(_rpc(db, "activate_ppl_policy_pair", command({
        "formula_version_id": formula["formula_version_id"],
        "risk_policy_id": risk["risk_policy_id"],
        "formula_rule_set_sha256": formula["rule_set_sha256"],
        "risk_policy_sha256": risk["policy_sha256"],
        "activation_reason": "합성 t2 활성화",
    }, head=seeded.activation["policy_activation_id"])), {
        "policy_activation_id", "supersedes_activation_id", "formula_version_id",
        "risk_policy_id", "activated_at",
    })
    return activation["policy_activation_id"]


def _insert_selector_booking(
        db, *, sealed: dict, seeded: SeededOffer, amount: int,
        booked_at, reason: str) -> int:
    item = sealed["items"][0]
    decision_id = db.execute(
        """insert into biz.ppl_owner_decisions(
             evaluation_batch_id,offer_evaluation_id,offer_revision_id,
             owner_action,reason,created_by)
           values(%s,%s,%s,'accept_test',%s,%s) returning id""",
        (sealed["evaluation_batch_id"], item["offer_evaluation_id"],
         item["offer_revision_id"], reason, OWNER),
    ).fetchone()[0]
    return db.execute(
        """insert into biz.ppl_bookings(
             choice_set_id,owner_decision_id,offer_revision_id,
             formula_version_id,risk_policy_id,booking_mode,committed_amount,
             business_month,booked_by,booked_at)
           values(%s,%s,%s,%s,%s,'pilot',%s,
             date_trunc('month',%s at time zone 'Asia/Seoul')::date,%s,%s)
           returning id""",
        (seeded.choice["choice_set_id"], decision_id, item["offer_revision_id"],
         seeded.formula["formula_version_id"], seeded.risk["risk_policy_id"],
         amount, booked_at, OWNER, booked_at),
    ).fetchone()[0]


def build_cutoff_fixture(db) -> CutoffFixture:
    assert GATE_B_CASES
    base_case = GATE_B_CASES[0]
    cutoff_case = dataclasses.replace(
        base_case,
        risk_patch={
            **copy.deepcopy(base_case.risk_patch),
            "experimental_budget_amount": "3000",
        },
    )
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=cutoff_case, suffix="cutoff",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    reset(db)
    vendor_id, vendor_revision_id = db.execute(
        """select c.vendor_id,h.id from biz.ppl_choice_sets c
             join biz.vendor_heads h on h.vendor_id=c.vendor_id where c.id=%s""",
        (seeded.choice["choice_set_id"],),
    ).fetchone()
    slot_id = db.execute(
        "select slot_id from biz.ppl_choice_set_targets where choice_set_revision_id=%s",
        (seeded.choice["choice_set_revision_id"],),
    ).fetchone()[0]
    scenario_set_id = db.execute(
        """select id from decision.manual_scenario_sets
            where offer_revision_id=%s and formula_version_id=%s""",
        (seeded.offer["offer_revision_id"], seeded.formula["formula_version_id"]),
    ).fetchone()[0]
    reset(db)
    cutoff = db.execute("select clock_timestamp()").fetchone()[0]
    first_seal = db.execute(
        "select decision._seal_ppl_offer_evaluation_at(%s,%s,%s,%s)",
        (seeded.choice["choice_set_id"], seeded.choice["choice_set_revision_id"],
         cutoff, OWNER),
    ).fetchone()[0]
    _insert_selector_booking(
        db, sealed=first_seal, seeded=seeded, amount=400,
        booked_at=db.execute("select %s - interval '1 microsecond'", (cutoff,)).fetchone()[0],
        reason="합성 t0 예약",
    )
    baseline_seal = db.execute(
        "select decision._seal_ppl_offer_evaluation_at(%s,%s,%s,%s)",
        (seeded.choice["choice_set_id"], seeded.choice["choice_set_revision_id"],
         cutoff, OWNER),
    ).fetchone()[0]
    snapshot_text, snapshot_hash = db.execute(
        "select input_snapshot::text,snapshot_sha256 from decision.evaluation_batches where id=%s",
        (baseline_seal["evaluation_batch_id"],),
    ).fetchone()

    later_choice = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=cutoff_case,
        suffix="cutoff_booking_t2",
        policy=(seeded.formula, seeded.risk, seeded.activation),
    )
    later_seal = _rpc(db, "seal_ppl_offer_evaluation", later_choice.seal_command)["data"]
    reset(db)
    _insert_selector_booking(
        db, sealed=later_seal, seeded=later_choice, amount=700,
        booked_at=db.execute("select %s + interval '1 microsecond'", (cutoff,)).fetchone()[0],
        reason="합성 t2 예약",
    )

    auth(db, OWNER)
    successor = _record_successor_offer(db, seeded)
    baseline = "baseline_cutoff_t2"
    successor_scenario = _data(_rpc(db, "record_ppl_manual_scenarios", command({
        "choice_set_revision_id": seeded.choice["choice_set_revision_id"],
        "offer_revision_id": successor["offer_revision_id"],
        "formula_version_id": seeded.formula["formula_version_id"],
        "scenario_mode": seeded.formula["scenario_mode"],
        "uncertainty_rationale": "합성 t2 불확실성",
        "baselines": [{
            "client_ref": baseline,
            "target_id": seeded.choice["target_ids"][0]["target_id"],
            "formula_rule_id": seeded.formula["formula_rule_ids"][0],
            "counterfactual_method": seeded.formula["counterfactual_method"],
            "metric_code": "synthetic_metric", "unit_code": "krw",
            "source_ref": "synthetic://baseline/cutoff-t2",
            "assumption_rationale": "합성 t2 기준선",
        }],
        "values": [
            {"baseline_client_ref": baseline, "scenario": name, "value": value}
            for name, value in (("downside", "901"), ("base", "1201"),
                                ("upside", "1501"))
        ],
        "confirmation_reason": "합성 t2 시나리오 확인",
    }, head=successor["offer_revision_id"])), {
        "scenario_set_id", "choice_set_revision_id", "offer_revision_id",
        "formula_version_id", "scenario_mode", "baseline_ids", "scenario_value_ids",
    })
    successor_choice_revision_id = _record_choice_successor(db, seeded, slot_id)
    _, original_vendor_revision_id, successor_vendor_revision_id = \
        _record_vendor_successor(db, seeded)
    assert original_vendor_revision_id == vendor_revision_id
    successor_policy_activation_id = _activate_policy_successor(db, seeded)
    assert successor_scenario["offer_revision_id"] == successor["offer_revision_id"]
    return CutoffFixture(
        seeded=seeded, cutoff=cutoff, original_snapshot_text=snapshot_text,
        original_snapshot_sha256=snapshot_hash, vendor_id=vendor_id,
        vendor_revision_id=vendor_revision_id, scenario_set_id=scenario_set_id,
        slot_id=slot_id, t0_booking_amount=400,
        successor_vendor_revision_id=successor_vendor_revision_id,
        successor_choice_revision_id=successor_choice_revision_id,
        successor_offer_revision_id=successor["offer_revision_id"],
        successor_policy_activation_id=successor_policy_activation_id,
    )


def test_fixed_cutoff_reselects_t0_and_reproduces_snapshot(db):
    fixture = build_cutoff_fixture(db)
    reset(db)
    assert db.execute(
        "select id from decision.vendor_revision_as_of(%s,%s)",
        (fixture.vendor_id, fixture.cutoff),
    ).fetchone()[0] == fixture.vendor_revision_id
    assert db.execute(
        "select id from decision.choice_revision_as_of(%s,%s)",
        (fixture.seeded.choice["choice_set_id"], fixture.cutoff),
    ).fetchone()[0] == fixture.seeded.choice["choice_set_revision_id"]
    assert db.execute(
        "select id from decision.offer_revision_as_of(%s,%s)",
        (fixture.seeded.offer["option_id"], fixture.cutoff),
    ).fetchone()[0] == fixture.seeded.offer["offer_revision_id"]
    assert db.execute(
        "select id from decision.scenario_set_as_of(%s,%s,%s)",
        (fixture.seeded.offer["offer_revision_id"],
         fixture.seeded.formula["formula_version_id"], fixture.cutoff),
    ).fetchone()[0] == fixture.scenario_set_id
    assert db.execute(
        "select id from decision.policy_activation_as_of(%s)", (fixture.cutoff,)
    ).fetchone()[0] == fixture.seeded.activation["policy_activation_id"]
    assert db.execute(
        "select * from decision.booking_spend_as_of(%s,'Asia/Seoul',%s)",
        (fixture.seeded.choice["choice_set_id"], fixture.cutoff),
    ).fetchone() == (
        fixture.t0_booking_amount, fixture.t0_booking_amount,
        fixture.t0_booking_amount,
    )
    resealed = db.execute(
        "select decision._seal_ppl_offer_evaluation_at(%s,%s,%s,%s)",
        (fixture.seeded.choice["choice_set_id"],
         fixture.seeded.choice["choice_set_revision_id"], fixture.cutoff, OWNER),
    ).fetchone()[0]
    text, digest = db.execute(
        "select input_snapshot::text,snapshot_sha256 from decision.evaluation_batches where id=%s",
        (resealed["evaluation_batch_id"],),
    ).fetchone()
    assert text == fixture.original_snapshot_text
    assert digest == fixture.original_snapshot_sha256
    assert [item["offer_revision_id"] for item in resealed["items"]] == [
        fixture.seeded.offer["offer_revision_id"],
    ]
    assert fixture.successor_offer_revision_id not in {
        item["offer_revision_id"] for item in resealed["items"]
    }
    assert fixture.successor_vendor_revision_id != fixture.vendor_revision_id
    assert fixture.successor_choice_revision_id != \
        fixture.seeded.choice["choice_set_revision_id"]
    assert fixture.successor_policy_activation_id != \
        fixture.seeded.activation["policy_activation_id"]


def test_public_wrapper_rejects_caller_supplied_cutoff(db):
    assert GATE_B_CASES
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=GATE_B_CASES[0], suffix="cutoff_public",
    )
    payload = copy.deepcopy(seeded.seal_command)
    payload["body"]["decision_cutoff_at"] = "2026-01-01T00:00:00Z"
    with pytest.raises(psycopg.errors.RaiseException) as error:
        _rpc(db, "seal_ppl_offer_evaluation", payload)
    assert "PPL_FORBIDDEN_FIELD" in str(error.value)


def test_scenario_requirements_cursor_freezes_policy_activation(db):
    assert GATE_B_CASES
    case = dataclasses.replace(GATE_B_CASES[0], formula_patch={})
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="requirements_pages", target_count=2,
    )
    request = {
        "schema_version": 1,
        "choice_set_revision_id": seeded.choice["choice_set_revision_id"],
        "offer_revision_id": seeded.offer["offer_revision_id"],
        "limit": 1, "after": None,
    }
    first = _rpc(db, "get_ppl_scenario_requirements", request)["data"]
    assert first["feature_status"] == "active"
    assert first["formula_version_id"] == seeded.formula["formula_version_id"]
    assert len(first["items"]) == 1 and first["next_cursor"] is not None

    _activate_policy_successor(db, seeded)
    second = _rpc(db, "get_ppl_scenario_requirements", {
        **request, "after": first["next_cursor"],
    })["data"]
    assert second["snapshot_at"] == first["snapshot_at"]
    assert second["formula_version_id"] == first["formula_version_id"]
    assert second["scenario_mode"] == first["scenario_mode"]
    assert len(second["items"]) == 1 and second["next_cursor"] is None
    assert {item["target_id"] for item in first["items"] + second["items"]} == {
        target["target_id"] for target in seeded.choice["target_ids"]
    }


def _encode_test_cursor(
        db, surface: str, filters: dict, snapshot_at, last_created_at,
        last_id: int) -> str:
    reset(db)
    return db.execute(
        "select decision._ppl_cursor_encode(%s,%s::jsonb,%s,%s,%s)",
        (surface, json.dumps(filters, separators=(",", ":")), snapshot_at,
         last_created_at, last_id),
    ).fetchone()[0]


def _create_choice(conn, refs, vendor_id, key):
    return _rpc(conn, "create_ppl_choice_set", command(
        _choice_body(refs, vendor_id, key=key),
    ))["data"]


def test_choice_card_first_page_waits_for_and_includes_whole_preexisting_writer(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    refs = _seed_refs(db)
    vendor = _create_vendor(db, key="page_preexisting_vendor")
    reset(db)
    writer_ready = threading.Event()
    release_writer = threading.Event()
    reader_pid_ready = threading.Event()
    state = {}

    def writer():
        with psycopg.connect(_db_dsn(db), autocommit=False) as conn:
            auth(conn, OWNER)
            choice = _create_choice(
                conn, refs, vendor["vendor_id"], "page_preexisting_choice",
            )
            writer_ready.set()
            assert release_writer.wait(5)
            conn.commit()
            return choice

    def first_page():
        with psycopg.connect(_db_dsn(db), autocommit=True) as conn:
            auth(conn, OWNER)
            state["reader_pid"] = conn.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            reader_pid_ready.set()
            return _rpc(conn, "list_ppl_choice_set_cards", {
                "schema_version": 1, "statuses": None,
                "limit": 50, "after": None,
            })["data"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        pending_writer = pool.submit(writer)
        assert writer_ready.wait(5)
        pending_reader = pool.submit(first_page)
        assert reader_pid_ready.wait(5)
        try:
            assert _wait_for_advisory_wait(db, state["reader_pid"])
        finally:
            release_writer.set()
        choice = pending_writer.result(timeout=5)
        page = pending_reader.result(timeout=5)

    card = next(
        item for item in page["items"]
        if item["choice_set_id"] == choice["choice_set_id"]
    )
    assert card["choice_set_revision_id"] == choice["choice_set_revision_id"]
    assert db.execute(
        "select created_at<=%s::timestamptz from biz.ppl_choice_set_revisions "
        "where id=%s",
        (page["snapshot_at"], choice["choice_set_revision_id"]),
    ).fetchone() == (True,)


def test_choice_card_later_page_never_takes_global_and_excludes_later_writer(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    refs = _seed_refs(db)
    vendor = _create_vendor(db, key="page_during_vendor")
    for index in range(3):
        _create_choice(db, refs, vendor["vendor_id"], f"page_existing_{index}")
    reset(db)
    page_ready = threading.Event()
    release_page = threading.Event()
    writer_pid_ready = threading.Event()
    writer_inserted = threading.Event()
    release_writer = threading.Event()
    state = {}

    def hold_first_page_transaction():
        with psycopg.connect(_db_dsn(db), autocommit=False) as conn:
            auth(conn, OWNER)
            page = _rpc(conn, "list_ppl_choice_set_cards", {
                "schema_version": 1, "statuses": None,
                "limit": 1, "after": None,
            })["data"]
            page_ready.set()
            assert release_page.wait(5)
            conn.commit()
            return page

    def writer():
        with psycopg.connect(_db_dsn(db), autocommit=False) as conn:
            auth(conn, OWNER)
            state["writer_pid"] = conn.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            writer_pid_ready.set()
            choice = _create_choice(
                conn, refs, vendor["vendor_id"], "page_during_choice",
            )
            writer_inserted.set()
            assert release_writer.wait(5)
            conn.commit()
            return choice

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        pending_page = pool.submit(hold_first_page_transaction)
        assert page_ready.wait(5)
        pending_writer = pool.submit(writer)
        assert writer_pid_ready.wait(5)
        try:
            assert _wait_for_advisory_wait(db, state["writer_pid"])
            release_page.set()
            first = pending_page.result(timeout=5)
            assert first["next_cursor"] is not None
            assert writer_inserted.wait(5)

            request = {
                "schema_version": 1, "statuses": None, "limit": 1,
                "after": first["next_cursor"],
            }
            with psycopg.connect(_db_dsn(db), autocommit=True) as later_conn:
                later_conn.execute("set statement_timeout='2s'")
                auth(later_conn, OWNER)
                while_writer_holds_global = _rpc(
                    later_conn, "list_ppl_choice_set_cards", request,
                )["data"]
        finally:
            release_page.set()
            release_writer.set()
        choice = pending_writer.result(timeout=5)

    with psycopg.connect(_db_dsn(db), autocommit=True) as after_conn:
        auth(after_conn, OWNER)
        after_commit = _rpc(
            after_conn, "list_ppl_choice_set_cards", request,
        )["data"]
    assert after_commit == while_writer_holds_global
    assert choice["choice_set_id"] not in {
        item["choice_set_id"] for item in after_commit["items"]
    }
    assert db.execute(
        "select created_at>%s::timestamptz from biz.ppl_choice_set_revisions "
        "where id=%s",
        (first["snapshot_at"], choice["choice_set_revision_id"]),
    ).fetchone() == (True,)


def test_task3_paged_surfaces_are_volatile_and_defaults_share_task2_stamp(db):
    functions = db.execute(
        """select n.nspname,p.proname,p.provolatile
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where (n.nspname,p.proname) in (
              ('decision','_ppl_page_context'),
              ('biz','get_ppl_scenario_requirements'),
              ('biz','list_ppl_choice_set_cards'),
              ('biz','get_ppl_offer_comparison'),
              ('biz','get_ppl_offer_evidence'),
              ('biz','get_ppl_revision_history'))
            order by 1,2"""
    ).fetchall()
    assert functions == [
        ("biz", "get_ppl_offer_comparison", "v"),
        ("biz", "get_ppl_offer_evidence", "v"),
        ("biz", "get_ppl_revision_history", "v"),
        ("biz", "get_ppl_scenario_requirements", "v"),
        ("biz", "list_ppl_choice_set_cards", "v"),
        ("decision", "_ppl_page_context", "v"),
    ]
    expected = {
        ("decision", "formula_versions", "created_at"),
        ("decision", "formula_commission_rules", "created_at"),
        ("decision", "formula_approvals", "approved_at"),
        ("decision", "risk_policies", "created_at"),
        ("decision", "risk_action_rules", "created_at"),
        ("decision", "risk_policy_approvals", "approved_at"),
        ("decision", "policy_pair_activation_events", "activated_at"),
        ("decision", "initial_format_rulings", "approved_at"),
        ("decision", "manual_scenario_sets", "created_at"),
        ("decision", "manual_scenario_baselines", "created_at"),
        ("decision", "manual_scenario_values", "created_at"),
        ("decision", "evaluation_batches", "created_at"),
        ("decision", "offer_evaluations", "created_at"),
        ("decision", "evaluation_evidence_items", "created_at"),
        ("decision", "evaluation_evidence_items", "confirmed_at"),
        ("biz", "ppl_owner_decisions", "created_at"),
        ("biz", "ppl_bookings", "booked_at"),
    }
    rows = db.execute(
        """select n.nspname,c.relname,a.attname,
                  pg_get_expr(d.adbin,d.adrelid)
             from pg_attrdef d join pg_attribute a
               on a.attrelid=d.adrelid and a.attnum=d.adnum
             join pg_class c on c.oid=d.adrelid
             join pg_namespace n on n.oid=c.relnamespace
            where a.attname in (
              'created_at','confirmed_at','approved_at','activated_at','booked_at')
              and ((n.nspname='decision' and c.relname=any(%s)) or
                   (n.nspname='biz' and c.relname=any(%s)))""",
        ([table for schema, table, _ in expected if schema == "decision"],
         [table for schema, table, _ in expected if schema == "biz"]),
    ).fetchall()
    assert {(schema, table, column) for schema, table, column, _ in rows} == expected
    assert all(default == "app.ppl_reference_created_at()" for *_, default in rows)
    helper_acl = db.execute(
        """select p.proname,p.provolatile,p.prosecdef,
                  p.prorettype::regtype::text,p.proconfig,
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='app' and p.proname in
              ('ppl_reference_snapshot_lock','ppl_reference_created_at')
            order by p.proname"""
    ).fetchall()
    assert helper_acl == [
        ("ppl_reference_created_at", "v", True,
         "timestamp with time zone",
         ["search_path=app, pg_catalog, pg_temp"], False, False),
        ("ppl_reference_snapshot_lock", "v", True, "void",
         ["search_path=pg_catalog, pg_temp"], False, False),
    ]
    page_definition = db.execute(
        "select pg_get_functiondef("
        "'decision._ppl_page_context(jsonb,text,jsonb)'::regprocedure)"
    ).fetchone()[0].lower()
    first_start = page_definition.index("if after_value is null then")
    first_end = page_definition.index("end if;", first_start)
    first_branch = page_definition[first_start:first_end]
    later_branch = page_definition[first_end:]
    assert "ppl_reference_created_at()" in first_branch
    assert "clock_timestamp()" not in first_branch
    assert "ppl_reference_created_at()" not in later_branch
    assert "ppl_reference_snapshot_lock()" not in later_branch
    assert "_ppl_cursor_decode" in later_branch
    booking_definition = db.execute(
        "select pg_get_functiondef("
        "'decision._assert_ppl_booking_budget(bigint,bigint,bigint,bigint,text)'"
        "::regprocedure)"
    ).fetchone()[0].lower()
    assert "check_stamp:=app.ppl_reference_created_at()" in \
        booking_definition.replace(" ", "")
    seal_definition = db.execute(
        "select pg_get_functiondef("
        "'biz.seal_ppl_offer_evaluation(jsonb)'::regprocedure)"
    ).fetchone()[0].lower()
    assert (
        seal_definition.index("ppl_begin_command(")
        < seal_definition.index("app.ppl_reference_created_at()")
        < seal_definition.index("_seal_ppl_offer_evaluation_at(")
    )
    assert "cutoff:=app.ppl_reference_created_at()" in \
        seal_definition.replace(" ", "").replace("\n", "")
    assert "transaction_timestamp()" not in seal_definition


_DYNAMIC_SQL_EXECUTION = re.compile(
    r'(?<![a-z0-9_$"])execute(?![a-z0-9_$"])', re.I,
)
_LEGACY_REFERENCE_RELATIONS = frozenset({
    ("biz", "channels"), ("biz", "products"),
    ("biz", "tv_shows"), ("biz", "broadcast_slots"),
})


def _writer_call_offsets(masked_source, writer_names, signature):
    if _DYNAMIC_SQL_EXECUTION.search(masked_source):
        raise AssertionError(f"{signature}: dynamic SQL call path is unclassified")
    offsets = {}
    for name, writer_signature in writer_names.items():
        identifier = re.escape(name)
        matches = list(re.finditer(
            rf'(?<![A-Za-z0-9_$"])(?:"{identifier}"|(?i:{identifier}))'
            rf'(?![A-Za-z0-9_$"])\s*\(',
            masked_source,
        ))
        if matches:
            offsets[writer_signature] = min(match.start() for match in matches)
    return offsets


def _assert_legacy_reference_relations(reachable_relations):
    assert reachable_relations
    assert reachable_relations <= _LEGACY_REFERENCE_RELATIONS


def test_writer_call_scanner_masks_decoys_and_rejects_dynamic_sql():
    signature = "biz.synthetic_legacy_wrapper(jsonb)"
    writer = "biz.synthetic_trusted_writer(jsonb)"
    source = """begin
      perform 'synthetic_trusted_writer (';
      -- synthetic_trusted_writer(
      perform prefixed_synthetic_trusted_writer();
      perform x$synthetic_trusted_writer();
      perform "synthetic_trusted_writer_suffix"();
      perform biz.synthetic_trusted_writer
        (p_command);
    end"""
    masked = _mask_sql_noncode(source, signature)
    assert _writer_call_offsets(
        masked, {"synthetic_trusted_writer": writer}, signature,
    ) == {writer: source.index("synthetic_trusted_writer", source.index("biz."))}
    quoted = 'perform biz."synthetic_trusted_writer"\n  (p_command);'
    assert _writer_call_offsets(
        _mask_sql_noncode(quoted, signature),
        {"synthetic_trusted_writer": writer}, signature,
    ) == {writer: quoted.index('"synthetic_trusted_writer"')}
    quoted_upper = 'perform biz."SYNTHETIC_TRUSTED_WRITER"(p_command);'
    assert _writer_call_offsets(
        _mask_sql_noncode(quoted_upper, signature),
        {"synthetic_trusted_writer": writer}, signature,
    ) == {}
    dynamic = _mask_sql_noncode(
        "begin execute format('select biz.synthetic_trusted_writer()'); end",
        signature,
    )
    with pytest.raises(AssertionError, match="dynamic SQL call path"):
        _writer_call_offsets(
            dynamic, {"synthetic_trusted_writer": writer}, signature,
        )
    dynamic_no_space = _mask_sql_noncode(
        "begin execute(format('select biz.synthetic_trusted_writer()')); end",
        signature,
    )
    with pytest.raises(AssertionError, match="dynamic SQL call path"):
        _writer_call_offsets(
            dynamic_no_space, {"synthetic_trusted_writer": writer}, signature,
        )
    _assert_legacy_reference_relations({("biz", "broadcast_slots")})
    with pytest.raises(AssertionError):
        _assert_legacy_reference_relations(set())
    with pytest.raises(AssertionError):
        _assert_legacy_reference_relations({("biz", "ppl_owner_decisions")})


def test_every_participating_writer_is_discovered_and_lock_ordered(db):
    begin_definition = db.execute(
        "select pg_get_functiondef('app.ppl_begin_command(jsonb,text)'::regprocedure)"
    ).fetchone()[0].lower()
    assert (
        begin_definition.index("pg_advisory_xact_lock")
        < begin_definition.index("from app.command_receipts")
        < begin_definition.index("c.replay_response", begin_definition.index(
            "from app.command_receipts"
        ))
        < begin_definition.index("ppl_reference_snapshot_lock()")
        < begin_definition.rindex("return c")
    )
    assert "if c.replay_response is null" in begin_definition

    participants, discovered, metadata = \
        _production_function_participant_mutations(db)
    python_discovered, _ = _production_python_participant_mutations(
        Path(__file__).resolve().parents[2], participants
    )
    sql_targets = set().union(*discovered.values()) if discovered else set()
    python_targets = set().union(*python_discovered.values()) \
        if python_discovered else set()
    assert participants == sql_targets | python_targets
    assert _LEGACY_REFERENCE_RELATIONS <= participants

    explicit_evidence_confirmation_inserts = 0
    for signature, details in metadata.items():
        for mutation in details["mutations"]:
            assert mutation["verb"] == "insert into"
            stamps = {
                "created_at", "confirmed_at", "approved_at",
                "activated_at", "booked_at",
            } & mutation["columns"]
            if mutation["relation"] == ("biz", "ppl_bookings"):
                assert stamps == {"booked_at"}
            elif mutation["relation"] == (
                    "decision", "evaluation_evidence_items") and \
                    "confirmed_at" in mutation["columns"]:
                assert stamps == {"confirmed_at"}
                fragment = details["source"][
                    mutation["offset"]:
                ].split(";", 1)[0].replace(" ", "").replace("\n", "")
                assert "'ledger'" in fragment
                assert "false,null" in fragment
                explicit_evidence_confirmation_inserts += 1
            else:
                assert stamps == set()
    assert explicit_evidence_confirmation_inserts == 2

    db.execute(
        """create procedure biz.synthetic_task3_catalog_probe()
           language sql as 'select 1'"""
    )
    all_functions = db.execute(
        """select p.oid::regprocedure::text,p.prosrc,
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname in ('app','biz','decision')
              and p.prokind in ('f','p')"""
    ).fetchall()
    function_inventory = {
        signature: {
            "masked_source": _mask_sql_noncode(source, signature),
            "authenticated_execute": authenticated_execute,
            "anon_execute": anon_execute,
        }
        for signature, source, authenticated_execute, anon_execute in all_functions
    }
    assert "biz.synthetic_task3_catalog_probe()" in function_inventory
    writer_entries = set(metadata)
    writer_call_graph = {}
    while True:
        writer_names = {}
        for writer_signature in writer_entries:
            name = writer_signature.split("(", 1)[0].split(".", 1)[1]
            assert name not in writer_names, \
                f"overloaded participant writer is unclassified: {name}"
            writer_names[name] = writer_signature
        newly_discovered = set()
        for signature, details in function_inventory.items():
            callees = _writer_call_offsets(
                details["masked_source"], writer_names, signature,
            )
            callees.pop(signature, None)
            if callees:
                writer_call_graph.setdefault(signature, {}).update(callees)
                if signature not in writer_entries:
                    newly_discovered.add(signature)
        if not newly_discovered:
            break
        writer_entries.update(newly_discovered)

    def reachable_direct_writers(signature, seen=frozenset()):
        assert signature not in seen
        reachable = {}
        for callee, call_offset in writer_call_graph.get(signature, {}).items():
            if callee in metadata:
                direct = {callee}
            elif callee in seen:
                direct = set()
            else:
                direct = set(reachable_direct_writers(
                    callee, seen | {signature},
                ))
            for direct_signature in direct:
                reachable[direct_signature] = min(
                    call_offset,
                    reachable.get(direct_signature, call_offset),
                )
        return reachable

    for signature in writer_entries:
        function = function_inventory[signature]
        masked_source = function["masked_source"]
        direct_mutations = metadata.get(signature, {}).get("mutations", [])
        reachable_direct_callees = reachable_direct_writers(signature)
        participant_effects = [
            item["offset"] for item in direct_mutations
        ] + list(writer_call_graph.get(signature, {}).values())
        assert participant_effects
        earliest_effect = min(participant_effects)
        assert not function["anon_execute"]

        if function["authenticated_execute"]:
            masked_lower = masked_source.lower()
            boundary_offsets = _writer_call_offsets(masked_source, {
                "require_active_owner": "active_owner",
                "ppl_begin_command": "receipt_boundary",
            }, signature)
            auth_at = boundary_offsets["active_owner"]
            if "receipt_boundary" in boundary_offsets:
                begin_at = boundary_offsets["receipt_boundary"]
                replay_guard_at = masked_lower.index(
                    "replay_response is not null", begin_at
                )
                replay_return_at = masked_lower.index(
                    "return c.replay_response", replay_guard_at
                )
                assert (
                    auth_at < begin_at < replay_guard_at
                    < replay_return_at < earliest_effect
                )
            else:
                # A non-PPL authenticated writer is accepted only as a pure
                # legacy reference-data delegator into catalog-discovered
                # private writers. Any PPL/decision relation fails closed.
                assert not direct_mutations
                assert reachable_direct_callees
                reachable_relations = set().union(*(
                    discovered[callee] for callee in reachable_direct_callees
                ))
                _assert_legacy_reference_relations(reachable_relations)
                assert auth_at < earliest_effect
                for callee in reachable_direct_callees:
                    callee_function = function_inventory[callee]
                    callee_details = metadata[callee]
                    assert not callee_function["authenticated_execute"]
                    assert not callee_function["anon_execute"]
                    first_mutation = min(
                        item["offset"] for item in callee_details["mutations"]
                    )
                    lock_at = _writer_call_offsets(
                        callee_function["masked_source"],
                        {"ppl_reference_snapshot_lock": "global_lock"}, callee,
                    )["global_lock"]
                    assert lock_at < first_mutation
        elif direct_mutations:
            lock_at = _writer_call_offsets(
                masked_source,
                {"ppl_reference_snapshot_lock": "global_lock"}, signature,
            )["global_lock"]
            assert lock_at < min(item["offset"] for item in direct_mutations)
        else:
            # Private pure delegators are safe only through private, locked,
            # catalog-discovered direct writers.
            assert reachable_direct_callees
            for callee in reachable_direct_callees:
                callee_function = function_inventory[callee]
                callee_details = metadata[callee]
                assert not callee_function["authenticated_execute"]
                assert not callee_function["anon_execute"]
                first_mutation = min(
                    item["offset"] for item in callee_details["mutations"]
                )
                lock_at = _writer_call_offsets(
                    callee_function["masked_source"],
                    {"ppl_reference_snapshot_lock": "global_lock"}, callee,
                )["global_lock"]
                assert lock_at < first_mutation


def test_task3_cursor_rejects_noncanonical_base64url_pad_bits(db):
    add_member(db, OWNER)
    filters = {"statuses": None}
    snapshot = db.execute(
        "select clock_timestamp()-interval '1 second'"
    ).fetchone()[0]
    canonical = None
    for last_id in range(1, 100):
        candidate = _encode_test_cursor(
            db, "list_ppl_choice_set_cards", filters,
            snapshot, snapshot, last_id,
        )
        if len(candidate.split(".")[1]) % 4 in (2, 3):
            canonical = candidate
            break
    assert canonical is not None
    prefix, encoded, digest_hex = canonical.split(".")
    alias = _noncanonical_base64url_alias(encoded)
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "list_ppl_choice_set_cards", {
            "schema_version": 1, "statuses": None, "limit": 1,
            "after": f"{prefix}.{alias}.{digest_hex}",
        })
    assert "PPL_INVALID_CURSOR" in str(exc.value)


def test_comparison_and_history_staleness_are_frozen_at_cursor_snapshot(db):
    assert GATE_B_CASES
    case = dataclasses.replace(GATE_B_CASES[0], formula_patch={})
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case,
        suffix="read_stale_pages",
        formula_allocation_mode=SUPPORTED_PACKAGE_ALLOCATION_MODE,
    )
    sealed = _rpc(db, "seal_ppl_offer_evaluation", seeded.seal_command)["data"]
    assert sealed["items"][0]["scenario_set_id"] is not None
    batch_id = sealed["evaluation_batch_id"]
    comparison_request = {
        "schema_version": 1, "evaluation_batch_id": batch_id,
        "limit": 1, "after": None,
    }
    first = _rpc(db, "get_ppl_offer_comparison", comparison_request)["data"]
    assert first["stale"] is False and len(first["items"]) == 1
    reset(db)
    evaluation_id, evaluation_at = db.execute(
        "select id,created_at from decision.offer_evaluations "
        "where evaluation_batch_id=%s", (batch_id,),
    ).fetchone()
    comparison_cursor = _encode_test_cursor(
        db, "get_ppl_offer_comparison", {"evaluation_batch_id": batch_id},
        first["snapshot_at"], evaluation_at, evaluation_id,
    )
    history_cursor = _encode_test_cursor(
        db, "get_ppl_revision_history",
        {"entity_type": "evaluation", "entity_id": batch_id},
        first["snapshot_at"], first["snapshot_at"], 9223372036854775807,
    )
    slot_id = db.execute(
        "select slot_id from biz.ppl_choice_set_targets where id=%s",
        (seeded.choice["target_ids"][0]["target_id"],),
    ).fetchone()[0]

    auth(db, OWNER)
    successor_choice_id = _record_choice_successor(db, seeded, slot_id)
    successor_offer = _record_successor_offer(db, seeded)
    successor_activation_id = _activate_policy_successor(db, seeded)
    assert successor_choice_id != seeded.choice["choice_set_revision_id"]
    assert successor_offer["offer_revision_id"] != seeded.offer["offer_revision_id"]
    assert successor_activation_id != seeded.activation["policy_activation_id"]
    second = _rpc(db, "get_ppl_offer_comparison", {
        **comparison_request, "after": comparison_cursor,
    })["data"]
    assert second["snapshot_at"] == first["snapshot_at"]
    assert second["stale"] is False and second["items"] == []
    history = _rpc(db, "get_ppl_revision_history", {
        "schema_version": 1, "entity_type": "evaluation", "entity_id": batch_id,
        "limit": 1, "after": history_cursor,
    })["data"]
    assert history["snapshot_at"] == first["snapshot_at"]
    assert len(history["items"]) == 1
    assert history["items"][0]["state"] == "sealed"
