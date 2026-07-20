import concurrent.futures
import json
import threading
import time

import psycopg
import pytest

from test_ppl_offer_api_contract import OWNER, VIEWER, add_member, auth, reset, command

OWNER2 = "22222222-2222-4222-8222-222222222222"


def formula_body():
    return {
        "version_label":"formula_synthetic_acceptance",
        "formula_doc_sha256":"a"*64,
        "target_metric_code":"synthetic_metric",
        "scenario_input_net_of_returns":True,
        "package_allocation_mode":"explicit_target_weights",
        "timing_basis":"owner_synthetic_timing",
        "scenario_mode":"target_lines",
        "counterfactual_method":"owner_manual_without_ppl",
        "scenario_input_scale":6,
        "rules":[{
            "rule_key":"rule_synthetic","commission_model":"정률",
            "formula_kind":"linear_rate","metric_code":"synthetic_metric",
            "unit_code":"krw","rate":"0.1","contribution_per_unit":None,
            "scale":6,"rounding_mode":"half_up","rounding_point":"final_only",
            "final_money_scale":0,"threshold_basis":"post_round",
            "break_even_unit_rounding":"not_applicable",
        }],
        "owner_ruling_ref":"synthetic://task3-gate-fixture",
    }


def risk_body():
    return {
        "version_label":"risk_synthetic_acceptance",
        "choice_set_budget_amount":"3000","monthly_budget_amount":"3000",
        "downside_limit_amount":"1000","experimental_budget_amount":"1000",
        "risk_reserve_amount":"0","manual_buy_allowed":False,
        "pilot_booking_allowed":True,"business_timezone":"Asia/Seoul",
        "monthly_budget_basis":"booked_at_calendar_month",
        "action_truth_table":[{
            "precedence":1,"condition_code":"calculation_available",
            "comparison":"is_true","threshold_source":None,"action":"TEST",
        }],
        "owner_ruling_ref":"synthetic://task3-gate-fixture",
    }


def _create_approved_policy_pair(db):
    add_member(db, OWNER); add_member(db, OWNER2)
    auth(db, OWNER)
    formula = db.execute(
        "select biz.create_ppl_formula_version(%s::jsonb)",
        (json.dumps(command(formula_body())),),
    ).fetchone()[0]["data"]
    risk = db.execute(
        "select biz.create_ppl_risk_policy(%s::jsonb)",
        (json.dumps(command(risk_body())),),
    ).fetchone()[0]["data"]
    for owner_id in (OWNER, OWNER2):
        if owner_id != OWNER:
            reset(db); auth(db, owner_id)
        db.execute(
            "select biz.approve_ppl_formula_version(%s::jsonb)",
            (json.dumps(command({
                "formula_version_id": formula["formula_version_id"],
                "rule_set_sha256": formula["rule_set_sha256"],
                "approval_reason": "synthetic formula approval",
            }, head=formula["formula_version_id"])),),
        )
        db.execute(
            "select biz.approve_ppl_risk_policy(%s::jsonb)",
            (json.dumps(command({
                "risk_policy_id": risk["risk_policy_id"],
                "policy_sha256": risk["policy_sha256"],
                "approval_reason": "synthetic risk approval",
            }, head=risk["risk_policy_id"])),),
        )
    reset(db)
    return formula, risk


def _create_policy_pair(db):
    auth(db, OWNER)
    formula = db.execute(
        "select biz.create_ppl_formula_version(%s::jsonb)",
        (json.dumps(command(formula_body())),),
    ).fetchone()[0]["data"]
    risk = db.execute(
        "select biz.create_ppl_risk_policy(%s::jsonb)",
        (json.dumps(command(risk_body())),),
    ).fetchone()[0]["data"]
    reset(db)
    return formula, risk


def _approve_policy_pair(db, formula, risk, owner_id):
    auth(db, owner_id)
    db.execute(
        "select biz.approve_ppl_formula_version(%s::jsonb)",
        (json.dumps(command({
            "formula_version_id": formula["formula_version_id"],
            "rule_set_sha256": formula["rule_set_sha256"],
            "approval_reason": "synthetic formula approval",
        }, head=formula["formula_version_id"])),),
    )
    db.execute(
        "select biz.approve_ppl_risk_policy(%s::jsonb)",
        (json.dumps(command({
            "risk_policy_id": risk["risk_policy_id"],
            "policy_sha256": risk["policy_sha256"],
            "approval_reason": "synthetic risk approval",
        }, head=risk["risk_policy_id"])),),
    )
    reset(db)


def _insert_policy_activation(db, formula, risk, quorum):
    return db.execute("""
      insert into decision.policy_pair_activation_events(
        formula_version_id,risk_policy_id,formula_rule_set_sha256,
        risk_policy_sha256,activation_reason,activated_by,approval_quorum)
      values (%s,%s,%s,%s,'synthetic quorum activation',%s,%s)
      returning id
    """, (
        formula["formula_version_id"], risk["risk_policy_id"],
        formula["rule_set_sha256"], risk["policy_sha256"], OWNER, quorum,
    )).fetchone()[0]


def _active_policy_count(db):
    return db.execute(
        "select count(*) from decision._active_ppl_policy()"
    ).fetchone()[0]


def _effective_format_status(db, quorum):
    db.execute("""
      insert into decision.initial_format_rulings(
        format_status,ruling_sha256,ruling_ref,approved_by,approval_quorum)
      values ('manual_only',%s,%s,%s,%s)
    """, ("d" * 64, "synthetic://task3-format-ruling", OWNER, quorum))
    return db.execute(
        "select decision._ppl_effective_format_status()"
    ).fetchone()[0]


def test_single_owner_quorum_accepts_one_current_owner_and_one_matching_approval(db):
    add_member(db, OWNER)
    formula, risk = _create_policy_pair(db)
    _approve_policy_pair(db, formula, risk, OWNER)
    _insert_policy_activation(db, formula, risk, "single_owner_v1")

    active = db.execute("select * from decision._active_ppl_policy()").fetchall()
    assert len(active) == 1


def test_single_owner_quorum_rejects_zero_or_multiple_current_owners(db):
    add_member(db, OWNER)
    formula, risk = _create_policy_pair(db)
    _approve_policy_pair(db, formula, risk, OWNER)
    _insert_policy_activation(db, formula, risk, "single_owner_v1")

    db.execute(
        "update app.members set active=false,revoked_at=transaction_timestamp(),"
        "revoked_by=%s where user_id=%s", (OWNER, OWNER),
    )
    assert _active_policy_count(db) == 0

    db.execute(
        "update app.members set active=true,revoked_at=null,revoked_by=null "
        "where user_id=%s", (OWNER,),
    )
    add_member(db, OWNER2)
    assert _active_policy_count(db) == 0


def test_two_owner_v1_history_still_requires_two_distinct_current_approvals(db):
    add_member(db, OWNER)
    add_member(db, OWNER2)
    formula, risk = _create_policy_pair(db)
    _approve_policy_pair(db, formula, risk, OWNER)
    _insert_policy_activation(db, formula, risk, "two_owner_v1")

    assert _active_policy_count(db) == 0
    _approve_policy_pair(db, formula, risk, OWNER2)
    assert _active_policy_count(db) == 1


def test_single_owner_manual_only_requires_one_current_owner_and_matching_digest(db):
    add_member(db, OWNER)
    assert _effective_format_status(db, quorum="single_owner_v1") == "manual_only"

    add_member(db, OWNER2)
    assert db.execute(
        "select decision._ppl_effective_format_status()"
    ).fetchone()[0] is None


def test_activation_holds_approver_membership_until_activation_commit(db):
    formula, risk = _create_approved_policy_pair(db)
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{db.info.dbname}"
    barrier_key = "synthetic.policy_activation.before_insert"
    activation_ready = threading.Event()
    revocation_ready = threading.Event()
    state = {}

    db.execute("""
      create function decision._test_policy_activation_insert_barrier()
      returns trigger language plpgsql
      set search_path=pg_catalog,pg_temp as $$
      begin
        perform pg_advisory_xact_lock(
          hashtextextended('synthetic.policy_activation.before_insert',0));
        return new;
      end $$
    """)
    db.execute("""
      create trigger test_policy_activation_insert_barrier before insert
      on decision.policy_pair_activation_events for each row execute function
      decision._test_policy_activation_insert_barrier()
    """)

    def activate():
        with psycopg.connect(dsn, autocommit=True) as connection:
            connection.execute("set statement_timeout='15s'")
            auth(connection, OWNER)
            state["activation_pid"] = connection.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            activation_ready.set()
            return connection.execute(
                "select biz.activate_ppl_policy_pair(%s::jsonb)",
                (json.dumps(command({
                    "formula_version_id": formula["formula_version_id"],
                    "risk_policy_id": risk["risk_policy_id"],
                    "formula_rule_set_sha256": formula["rule_set_sha256"],
                    "risk_policy_sha256": risk["policy_sha256"],
                    "activation_reason": "synthetic activation race",
                })),),
            ).fetchone()[0]

    def revoke_second_owner():
        with psycopg.connect(dsn, autocommit=True) as connection:
            connection.execute("set statement_timeout='15s'")
            state["revocation_pid"] = connection.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            revocation_ready.set()
            return connection.execute(
                "update app.members set active=false,"
                "revoked_at=transaction_timestamp(),revoked_by=%s "
                "where user_id=%s", (OWNER, OWNER2),
            ).rowcount

    def wait_for(predicate, *, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            time.sleep(0.01)
        return False

    blocker = psycopg.connect(dsn, autocommit=False)
    blocker.execute(
        "select pg_advisory_xact_lock(hashtextextended(%s,0))",
        (barrier_key,),
    )
    blocked_by_activation = False
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            activation_future = executor.submit(activate)
            try:
                assert activation_ready.wait(5), \
                    "activation worker did not report its PID"
                assert wait_for(lambda: db.execute(
                    "select wait_event_type='Lock' and wait_event='advisory' "
                    "from pg_stat_activity where pid=%s",
                    (state["activation_pid"],),
                ).fetchone() == (True,)), \
                    "activation never reached the before-insert barrier"
                revocation_future = executor.submit(revoke_second_owner)
                assert revocation_ready.wait(5), \
                    "revocation worker did not report its PID"
                blocked_by_activation = wait_for(lambda: db.execute(
                    "select %s=any(pg_blocking_pids(%s))",
                    (state["activation_pid"], state["revocation_pid"]),
                ).fetchone() == (True,) or revocation_future.done()) and \
                    not revocation_future.done()
            finally:
                blocker.commit()
            activation_result = activation_future.result(timeout=10)
            revoked_rows = revocation_future.result(timeout=10)
    finally:
        blocker.rollback()
        blocker.close()
        db.execute("drop trigger if exists test_policy_activation_insert_barrier "
                   "on decision.policy_pair_activation_events")
        db.execute("drop function if exists "
                   "decision._test_policy_activation_insert_barrier()")

    assert blocked_by_activation, \
        "owner revocation committed between approval validation and activation"
    assert activation_result["data"]["policy_activation_id"] is not None
    assert revoked_rows == 1
    assert db.execute(
        "select count(*) from decision.policy_pair_activation_events"
    ).fetchone()[0] == 1
    assert db.execute(
        "select count(*) from decision._active_ppl_policy()"
    ).fetchone()[0] == 0


def test_policy_cannot_activate_without_two_distinct_active_owner_approvals(db):
    add_member(db, OWNER); add_member(db, OWNER2)
    auth(db, OWNER)
    formula = db.execute(
        "select biz.create_ppl_formula_version(%s::jsonb)",
        (json.dumps(command(formula_body())),),
    ).fetchone()[0]["data"]
    risk = db.execute(
        "select biz.create_ppl_risk_policy(%s::jsonb)",
        (json.dumps(command(risk_body())),),
    ).fetchone()[0]["data"]
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute("select biz.activate_ppl_policy_pair(%s::jsonb)", (json.dumps(command({
            "formula_version_id":formula["formula_version_id"],
            "risk_policy_id":risk["risk_policy_id"],
            "formula_rule_set_sha256":formula["rule_set_sha256"],
            "risk_policy_sha256":risk["policy_sha256"],
            "activation_reason":"synthetic activation",
        })),))
    assert "PPL_POLICY_INACTIVE" in str(exc.value)


def test_same_owner_cannot_supply_two_approvals(db):
    add_member(db, OWNER); auth(db, OWNER)
    formula = db.execute(
        "select biz.create_ppl_formula_version(%s::jsonb)",
        (json.dumps(command(formula_body())),),
    ).fetchone()[0]["data"]
    approval = {
        "formula_version_id":formula["formula_version_id"],
        "rule_set_sha256":formula["rule_set_sha256"],
        "approval_reason":"synthetic approval",
    }
    db.execute("select biz.approve_ppl_formula_version(%s::jsonb)",
               (json.dumps(command(approval, head=formula["formula_version_id"])),))
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute("select biz.approve_ppl_formula_version(%s::jsonb)",
                   (json.dumps(command(approval, head=formula["formula_version_id"])),))
    assert "PPL_DUPLICATE_KEY" in str(exc.value)


def test_unknown_named_handler_constraint_is_redacted_by_outer_boundary(db):
    add_member(db, OWNER); auth(db, OWNER)
    formula = db.execute(
        "select biz.create_ppl_formula_version(%s::jsonb)",
        (json.dumps(command(formula_body())),),
    ).fetchone()[0]["data"]
    secret = "synthetic_unknown_formula_constraint"
    reset(db)
    db.execute(f"""
      create function pg_temp.raise_unknown_formula_constraint()
      returns trigger language plpgsql as $$ begin
        raise exception using errcode='23505',message='{secret}',
          constraint='{secret}',table='formula_approvals';
      end $$
    """)
    db.execute("""
      create trigger unknown_formula_constraint before insert
      on decision.formula_approvals for each row execute function
      pg_temp.raise_unknown_formula_constraint()
    """)
    auth(db, OWNER)
    approval = command({
        "formula_version_id": formula["formula_version_id"],
        "rule_set_sha256": formula["rule_set_sha256"],
        "approval_reason": "합성 승인",
    }, head=formula["formula_version_id"])
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute(
            "select biz.approve_ppl_formula_version(%s::jsonb)",
            (json.dumps(approval),),
        )
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_INTERNAL", "detail": None,
        "message_ko": "내부 오류가 발생했습니다.", "path": None,
    }
    assert secret not in str(exc.value)


def test_revoked_approver_makes_live_evaluation_fail_closed(db):
    # Revoking either approver invalidates the active pair before sealing.
    from test_ppl_offer_evaluation import seed_active_pair_and_offer
    seal = seed_active_pair_and_offer(db, owner_ids=(OWNER, OWNER2))
    reset(db)
    db.execute("update app.members set active=false,revoked_at=transaction_timestamp(),revoked_by=%s where user_id=%s",(OWNER,OWNER2))
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute("select biz.seal_ppl_offer_evaluation(%s::jsonb)",(json.dumps(seal),))
    assert "PPL_POLICY_INACTIVE" in str(exc.value)
    reset(db)
    assert db.execute("select count(*) from decision.evaluation_batches").fetchone()[0] == 0


def _capabilities(db):
    return db.execute(
        "select biz.get_ppl_decision_capabilities()"
    ).fetchone()[0]


def _format_ruling(status="manual_only", digest="d" * 64,
                   reference="synthetic://task3-format-ruling"):
    return command({
        "format_status": status,
        "ruling_sha256": digest,
        "ruling_ref": reference,
    })


def test_initial_format_requires_same_current_two_owner_ruling(db):
    add_member(db, OWNER); add_member(db, OWNER2)
    auth(db, OWNER)
    assert _capabilities(db)["data"]["initial_format_status"] == \
        "owner_ruling_required"
    first = db.execute(
        "select biz.record_ppl_initial_format_ruling(%s::jsonb)",
        (json.dumps(_format_ruling()),),
    ).fetchone()[0]
    assert first == {
        "schema_version": 1,
        "request_id": first["request_id"],
        "replayed": False,
        "data": {
            "initial_format_ruling_id": first["data"]["initial_format_ruling_id"],
            "format_status": "manual_only",
            "ruling_sha256": "d" * 64,
            "distinct_active_owner_approval_count": 1,
        },
        "warnings": [],
    }
    assert _capabilities(db)["data"]["initial_format_status"] == \
        "owner_ruling_required"
    reset(db); auth(db, OWNER2)
    second = db.execute(
        "select biz.record_ppl_initial_format_ruling(%s::jsonb)",
        (json.dumps(_format_ruling()),),
    ).fetchone()[0]
    assert second["data"]["distinct_active_owner_approval_count"] == 2
    capabilities = _capabilities(db)
    assert set(capabilities) == {"schema_version", "data", "warnings"}
    assert capabilities["warnings"] == []
    assert capabilities["data"]["initial_format_status"] == "manual_only"
    reset(db)
    db.execute(
        "update app.members set active=false,revoked_at=transaction_timestamp(),"
        "revoked_by=%s where user_id=%s", (OWNER, OWNER2),
    )
    auth(db, OWNER)
    assert _capabilities(db)["data"]["initial_format_status"] == \
        "owner_ruling_required"


def test_nonmember_capability_is_closed_and_does_not_touch_unassigned_policy(db):
    auth(db, VIEWER)
    response = _capabilities(db)
    assert set(response) == {"schema_version", "data", "warnings"}
    assert response["warnings"] == []
    assert response["data"] == {
        "contract_version": "ppl-offer-api-v1",
        "feature_status": "policy_inactive",
        "member_state": "nonmember",
        "can_read": False,
        "can_mutate": False,
        "can_approve_policy": False,
        "active_formula_version_id": None,
        "active_risk_policy_id": None,
        "active_policy_activation_id": None,
        "initial_format_status": "owner_ruling_required",
    }


def test_mismatched_initial_format_votes_never_activate_a_format(db):
    add_member(db, OWNER); add_member(db, OWNER2)
    auth(db, OWNER)
    db.execute(
        "select biz.record_ppl_initial_format_ruling(%s::jsonb)",
        (json.dumps(_format_ruling()),),
    )
    reset(db); auth(db, OWNER2)
    db.execute(
        "select biz.record_ppl_initial_format_ruling(%s::jsonb)",
        (json.dumps(_format_ruling(
            reference="synthetic://task3-other-format-ruling")),),
    )
    assert _capabilities(db)["data"]["initial_format_status"] == \
        "owner_ruling_required"


@pytest.mark.parametrize(("rpc_name", "payload", "path"), [
    ("list_ppl_choice_set_cards", {
        "schema_version": 1, "statuses": [None], "limit": 50, "after": None,
    }, "/statuses"),
    ("get_ppl_offer_evidence", {
        "schema_version": 1, "evaluation_batch_id": 1, "section": None,
        "limit": 50, "after": None,
    }, "/section"),
    ("get_ppl_revision_history", {
        "schema_version": 1, "entity_type": None, "entity_id": 1,
        "limit": 50, "after": None,
    }, "/entity_type"),
])
def test_read_enum_nulls_fail_as_types_before_lookup(db, rpc_name, payload, path):
    add_member(db, OWNER); auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as error:
        db.execute(
            f"select biz.{rpc_name}(%s::jsonb)",
            (json.dumps(payload, separators=(",", ":")),),
        )
    rendered = str(error.value)
    assert "PPL_INVALID_TYPE" in rendered
    assert path in rendered


@pytest.mark.parametrize("statuses", [
    ["revised", "opened"], ["opened", "opened"],
])
def test_status_filter_requires_sorted_unique_enum_values(db, statuses):
    add_member(db, OWNER); auth(db, OWNER)
    request = {
        "schema_version": 1, "statuses": statuses, "limit": 50, "after": None,
    }
    with pytest.raises(psycopg.errors.RaiseException) as error:
        db.execute(
            "select biz.list_ppl_choice_set_cards(%s::jsonb)",
            (json.dumps(request, separators=(",", ":")),),
        )
    rendered = str(error.value)
    assert "PPL_INVALID_ENUM" in rendered
    assert "/statuses" in rendered


@pytest.mark.parametrize("schema_version", [None, True, "1", 1.0, 0, 2])
def test_task3_read_schema_version_is_exact_json_integer_one(db, schema_version):
    add_member(db, OWNER); auth(db, OWNER)
    request = {
        "schema_version": schema_version,
        "statuses": [], "limit": 50, "after": None,
    }
    with pytest.raises(psycopg.errors.RaiseException) as error:
        db.execute(
            "select biz.list_ppl_choice_set_cards(%s::jsonb)",
            (json.dumps(request, separators=(",", ":")),),
        )
    assert "PPL_SCHEMA_UNSUPPORTED" in str(error.value)
