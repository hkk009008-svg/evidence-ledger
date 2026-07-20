# PPL Offer Task 3 — Approved Policies and Sealed Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development`, `superpowers:test-driven-development`,
> and `superpowers:verification-before-completion`. Steps use checkbox (`- [ ]`)
> syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`.

**Status:** **Task 3A — generic fail-closed infrastructure — is DISPATCHABLE only
after Task 1 and Task 2 each have a reviewed GO. Task 3B — the owner-approved
formula document, private policy configuration, two-owner approvals, and pair
activation — is BLOCKED on both Gate B and Gate C.** Task 3A ends in one
independently reviewed local commit and MUST exclude
`docs/domain/ppl-financial-formula-v1.md`, every owner private value/configuration,
and every approval/activation operation. Task 3B requires separate reviews,
one local formula-document commit, one immediate post-operation manual-truth
commit, and separate explicit owner authorization
before any private operation. Neither slice authorizes push or merge.

The closed engine, concurrency controls, serializers, and synthetic tests are
Task 3A and may land before either owner ruling. Gates B/C authorize only Task
3B's formula document, private policy rows, their two-owner approvals,
owner-value acceptance packet, and live pair activation; they never authorize
generated SQL or a change to trust/concurrency mechanics. Gate D controls only
the optional Task-4 file lane; until that separate ruling, the capability
reports `owner_ruling_required`. If Gate B selects a formula kind outside
`linear_rate | per_settled_unit | direct_campaign_contribution`, stop and amend
the design/API/plan before any Task-3B private configuration or activation. If
that amendment changes Task 3A, authorize a separate focused plan, commit, and
independent review; never mutate reviewed Task-3A infrastructure under Task-3B
authority.

**Task-2 pagination dependency:** Task 3A consumes the exact private functions
`app.ppl_reference_snapshot_lock() returns void` and
`app.ppl_reference_created_at() returns timestamptz`. Both must be VOLATILE,
SECURITY DEFINER, fixed-path, and ungranted to `authenticated`/`anon` after the
reviewed Task-2 migration. Task 3 must fail migration preflight if either
signature, property, or closed ACL is absent; it must not create a substitute
lock key or timestamp helper.

Task 3A's import-vs-seal proof also consumes Task 2's production
`import/run_import.py::_lock_ppl_reference_snapshot(conn)` order: both import
transaction blocks call it immediately after connect and before their
lane/root advisory lock, evidence insert, or domain work. Task 3 modifies no
import production file; it imports those reviewed helpers only from the
Task-3A concurrency test.

**Universal writer lock order:** Task 2's `app.ppl_begin_command` acquires its
receipt/idempotency advisory lock, resolves replay, and only for a non-replay
command takes `app.ppl_reference_snapshot_lock()` before returning. Therefore
every Task-3 public command has the exact order active-owner auth → receipt
lock/replay → global reference lock → any domain row, policy, choice, or month
lock. Task-3 private writer entry points repeat the global lock as their first
stateful action so direct privileged synthetic/cutoff tests cannot invert the
order. Re-acquisition in a public-wrapper transaction is intentional and
reentrant.

Writer coverage is derived from structure rather than trusted inventory prose.
Tests derive every participating relation from the
`app.ppl_reference_created_at()` default, scan every production SQL function
and Python SQL source for INSERT VALUES, INSERT SELECT, CTE, UPDATE, DELETE, and
TRUNCATE targets, and reject dynamic, unqualified, or otherwise unparseable
mutation candidates. They then apply the auth/receipt/global/private ordering
rules to every discovered direct or delegating writer and require the combined
SQL/Python target set to cover the catalog-derived participant set.

The fixed transaction advisory lock deliberately serializes every participating
write and remains held until the enclosing RPC/transaction ends. This M1 cost
is acceptable for the two-user product. Every first page is also a write to
Task 2's private monotonic wall-clock singleton, and fails closed if a bounded
real-clock wait cannot advance beyond its watermark; later pages take no global
lock and retain the cursor future check against `transaction_timestamp()`.
Singleton update bloat and serialization require revisiting the snapshot design
before high-throughput ingestion; no later optimization may shorten or shard
the lock/watermark without equivalent concurrency proofs and plan review.

**Goal:** Store owner-approved versioned formula/risk policy, bind manual
scenarios to exact rules, calculate only after activation, seal every input and
result before display, and keep human decisions/bookings distinct.

**Architecture:** Private `decision` tables carry immutable policy, scenario,
and evaluation rows. Fixed definer RPCs are the only bridge to clients. After
the receipt boundary has acquired the global barrier, public sealing stamps a
monotonic server cutoff through `app.ppl_reference_created_at()` and delegates
to one ungranted cutoff-taking function. Every as-of surface has a table-specific selector. The calculation
engine is fixed code that interprets only closed, immutable, versioned
formula/risk/action rows. Owner values are operations data, never SQL
substitutions. The engine contains no fallback formula, inferred rate, or
generated-code seam. Task 3A installs that inert fail-closed machinery with
synthetic fixtures only. Task 3B supplies no new SQL: it binds the approved
formula document and uses the already-reviewed operations client to create,
approve, and activate private rows.

## Authority and commit split

| Slice | Entry condition | Durable tracked result | Forbidden in this slice |
|---|---|---|---|
| Task 3A | Reviewed GO for both Task 1 and Task 2 | One reviewed local infrastructure commit | Formula document, owner private config/values, approval or activation calls, push/merge |
| Task 3B | Both Gate B and Gate C recorded; Task 3A reviewed commit available | One reviewed formula-document commit; separately authorized private operations; then one immediate reviewed `docs/MANUAL.md` truth commit | SQL regeneration/change, private config in git, implicit activation, push/merge |

Completing or committing Task 3A does not dispatch Task 3B. Committing Task 3B's
formula document does not authorize private policy writes or activation. The
controller must stop at each boundary and obtain the named authority.

## Task 3A — migration scheduling

Planned ordered names:

```text
20260717000500_decision_policy.sql
20260717000600_offer_evaluation.sql
```

Immediately before dispatch, inspect the live tail and allocate the first two
unused strictly later one-second timestamps if needed. Update every path and
test assertion first. Never edit applied migrations.

## Files by slice

### Task 3A tracked files

- Create: `supabase/migrations/20260717000500_decision_policy.sql`
- Create: `supabase/migrations/20260717000600_offer_evaluation.sql`
- Create: `scripts/configure_ppl_decision_policy.py`
- Create: `tests/unit/test_configure_ppl_decision_policy.py`
- Create: `db/tests/test_ppl_decision_policy.py`
- Create: `db/tests/test_ppl_offer_evaluation.py`
- Create: `db/tests/test_ppl_offer_cutoff.py`
- Create: `scripts/measure_ppl_offer_decision.py`
- Create: `tests/unit/test_ppl_offer_measurement.py`
- Modify: `db/tests/test_ppl_offer_domain.py`
- Modify: `db/tests/test_rls_grants.py`
- Modify: `ARCHITECTURE.md`

Task 3A's script and unit test are generic infrastructure. They use synthetic
fixtures in git and do not themselves authorize or perform a production policy
operation during implementation or verification.

### Task 3B tracked and private artifacts

- Create and commit only after both Gates B/C:
  `docs/domain/ppl-financial-formula-v1.md`
- Modify and commit as a separate reviewed task immediately after successful
  private activation verification: `docs/MANUAL.md`
- Create only under gitignored `data/`, never stage or commit:
  `data/ppl-decision-policy-owner1.json` and
  `data/ppl-decision-policy-owner2.json`
- Produce operational receipts only in the approved private evidence location;
  do not paste owner values, digests tied to private values, tokens, or receipts
  into tracked docs, tests, logs, or commit messages.

No migration, source, test, or `ARCHITECTURE.md` edit belongs to Task 3B. The
formula document and post-operation manual truth update are two distinct local
docs commits because the latter cannot truthfully land before runtime
activation is verified. If an
owner ruling requires such a change, stop and return to design/API/plan review
instead of widening Task 3B.

## Task 3B — Gate data/activation protocol (blocked)

- [ ] Do not begin this section merely because Task 3A is committed. First
  verify that both owners' Gate-B/C answers are recorded in private owner
  evidence and that neither answer nor any business value entered git.
- [ ] Author `ppl-financial-formula-v1.md` with exactly these sections:
  authority/ruling reference; defined variables; target metric; one explicit
  commission-model mapping including null; returns/cancellation semantics;
  VAT and each cost treatment; package/target allocation; timing; break-even;
  scale/rounding/threshold semantics; symbolic equations; synthetic examples;
  complete five-action truth table reference; null/abstention behavior.
- [ ] Use symbols and synthetic values only. Compute its exact byte SHA-256 with
  `shasum -a 256`; insert that hash into the private formula-version row and this
  task's execution ledger. The API contract hash remains separate.
- [ ] Encode sensitive limits/rates/timezone only in gitignored JSON passed to
  the operations script. Before either owner operates, independently derive
  the full canonical formula-body digest and risk-policy digest from the same
  reviewed private bodies. Both owner packets pin those expected digests;
  owner 2 must not copy an unreviewed server-returned digest from owner 1.
  Two distinct active owners approve each exact digest; a third owner does not
  exist; one owner cannot approve twice.
- [ ] Activate formula and risk together through one serialized pair event. No
  half-active state exists. A policy change supplies both exact IDs and
  supersedes the current activation.

Until all owner-data steps complete, capability is `policy_inactive`, scenario
entry is disabled, and sealing raises `PPL_POLICY_INACTIVE` without any
evaluation row. The already-landed generic engine remains inert.

## Task 3A — Step 1: Write exact red policy/cutoff/ACL tests

- [ ] Create `db/tests/test_ppl_decision_policy.py` with synthetic member/auth
  helpers imported from `test_ppl_offer_api_contract.py` and these complete
  cases:

```python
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
```

- [ ] Create `db/tests/test_ppl_offer_evaluation.py` with this complete harness.
  These checked-in cases are deliberately synthetic and exercise the generic
  interpreter before any owner ruling. Real owner values and their acceptance
  cases remain gitignored operations inputs; they never replace code or these
  infrastructure cases:

```python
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
        "experimental_allowed": True, "target_audience_description": "합성 대상",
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


def test_generic_engine_case_tables_are_bound_without_owner_values():
    assert GATE_B_CASES
    assert GATE_C_CASES


@pytest.mark.parametrize("case", GATE_B_CASES + GATE_C_CASES,
                         ids=lambda case: case.name)
def test_synthetic_generic_engine_matrix_is_exact(db, case):
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix=case.name,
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


@pytest.mark.parametrize("action", SELECTED_OUTPUT_ACTIONS)
def test_selected_output_policy_baseline_covers_every_closed_action(db, action):
    case = _selected_output_case(action)
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix=case.name,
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
    case = _selected_output_case("BUY")
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="buy_full_success",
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
    case = _selected_output_case("BUY")
    seeded = _seed_state(
        db, owner_ids=(OWNER, OWNER2), case=case, suffix="buy_full_rollback",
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
    )
    sealed = _seal(db, seeded)["data"]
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
```

- [ ] Create `db/tests/test_ppl_offer_cutoff.py` with this complete as-of suite.
  It builds `t0`, records `t1`, writes successors at `t2`, and calls only the
  private ungranted helper with the fixed cutoff. The successor scenario binds
  the successor offer, respecting the unique offer/formula key:

```python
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
    GATE_B_CASES, SeededOffer, _data, _needs_info_case, _rpc, _seed_state,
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
```

- [ ] Append this complete Task-3 ACL regression to
  `db/tests/test_rls_grants.py`. It deliberately mirrors Task 2's
  `pg_proc`/`pg_namespace` inventory and
  `pg_get_function_identity_arguments` allowlist pattern:

```python
def test_ppl_offer_task3_function_and_private_relation_acl_is_closed(db):
    public_signatures = {
        ("biz", "create_ppl_formula_version", "p_command jsonb"),
        ("biz", "approve_ppl_formula_version", "p_command jsonb"),
        ("biz", "create_ppl_risk_policy", "p_command jsonb"),
        ("biz", "approve_ppl_risk_policy", "p_command jsonb"),
        ("biz", "activate_ppl_policy_pair", "p_command jsonb"),
        ("biz", "record_ppl_initial_format_ruling", "p_command jsonb"),
        ("biz", "record_ppl_manual_scenarios", "p_command jsonb"),
        ("biz", "seal_ppl_offer_evaluation", "p_command jsonb"),
        ("biz", "record_ppl_owner_decision", "p_command jsonb"),
        ("biz", "get_ppl_decision_capabilities", ""),
        ("biz", "get_ppl_scenario_requirements", "p_request jsonb"),
        ("biz", "list_ppl_choice_set_cards", "p_request jsonb"),
        ("biz", "get_ppl_offer_comparison", "p_request jsonb"),
        ("biz", "get_ppl_offer_evidence", "p_request jsonb"),
        ("biz", "get_ppl_revision_history", "p_request jsonb"),
    }
    private_names = (
        "ppl_rethrow_or_redact", "_formula_contract_digest", "_risk_policy_digest",
        "_validate_formula_body", "_validate_risk_body",
        "_active_ppl_policy", "_record_ppl_manual_scenarios",
        "vendor_revision_as_of", "choice_revision_as_of",
        "offer_revision_as_of", "scenario_set_as_of",
        "policy_activation_as_of", "approved_policy_activation_as_of",
        "sorted_unique_text_array",
        "booking_spend_as_of", "enforce_evaluation_batch_scope",
        "enforce_offer_evaluation_scope", "enforce_owner_decision_scope",
        "enforce_booking_scope", "_ppl_round", "_ppl_select_action",
        "_ppl_calculate_offer", "_ppl_decimal_text", "_ppl_offer_item",
        "_ppl_build_snapshot", "_seal_ppl_offer_evaluation_at",
        "_owner_action_disposition", "_assert_ppl_booking_budget",
        "_ppl_cursor_encode", "_ppl_cursor_decode", "_ppl_page_context",
        "_ppl_utc", "_ppl_decimal",
    )
    public_names = {name for _, name, _ in public_signatures}
    task3_names = public_names | set(private_names)
    rows = db.execute(
        """select n.nspname,p.proname,
                  pg_get_function_identity_arguments(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p
             join pg_namespace n on n.oid=p.pronamespace
            where p.proname=any(%s)
            order by 1,2,3""",
        (sorted(task3_names),),
    ).fetchall()
    assert {name for _, name, _, _, _ in rows} == task3_names
    helper = db.execute(
        """select pg_get_function_identity_arguments(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p
            where p.oid=to_regprocedure(
              'app.ppl_rethrow_or_redact(text,text,text,text,text,text)')"""
    ).fetchone()
    assert helper == (
        "p_sqlstate text, p_message text, p_detail_text text, p_hint text, "
        "p_schema_name text, p_constraint_name text",
        False, False,
    )
    assert {
        (schema, name, arguments)
        for schema, name, arguments, _, _ in rows
        if name in public_names
    } == public_signatures
    authenticated_allowed = {
        (schema, name, arguments)
        for schema, name, arguments, authenticated, _ in rows
        if authenticated
    }
    assert authenticated_allowed == public_signatures
    assert not any(anon for _, _, _, _, anon in rows)
    assert not any(
        authenticated
        for _, name, _, authenticated, _ in rows
        if name in private_names
    )

    private_tables = (
        "formula_versions", "formula_commission_rules", "formula_approvals",
        "risk_policies", "risk_action_rules", "risk_policy_approvals",
        "policy_pair_activation_events", "initial_format_rulings",
        "manual_scenario_sets", "manual_scenario_baselines",
        "manual_scenario_values", "evaluation_batches",
        "offer_evaluations", "evaluation_evidence_items",
    )
    member_read_tables = ("ppl_owner_decisions", "ppl_bookings")
    relations = {
        *(("decision", name) for name in private_tables),
        *(("biz", name) for name in member_read_tables),
    }
    relation_rows = db.execute(
        """select n.nspname,c.relname,c.relrowsecurity,
                  array[
                    has_table_privilege('authenticated',c.oid,'SELECT'),
                    has_table_privilege('authenticated',c.oid,'INSERT'),
                    has_table_privilege('authenticated',c.oid,'UPDATE'),
                    has_table_privilege('authenticated',c.oid,'DELETE'),
                    has_table_privilege('authenticated',c.oid,'TRUNCATE'),
                    has_table_privilege('authenticated',c.oid,'REFERENCES'),
                    has_table_privilege('authenticated',c.oid,'TRIGGER')
                  ],
                  array[
                    has_table_privilege('anon',c.oid,'SELECT'),
                    has_table_privilege('anon',c.oid,'INSERT'),
                    has_table_privilege('anon',c.oid,'UPDATE'),
                    has_table_privilege('anon',c.oid,'DELETE'),
                    has_table_privilege('anon',c.oid,'TRUNCATE'),
                    has_table_privilege('anon',c.oid,'REFERENCES'),
                    has_table_privilege('anon',c.oid,'TRIGGER')
                  ]
             from pg_class c
             join pg_namespace n on n.oid=c.relnamespace
            where c.relkind='r' and (
              (n.nspname='decision' and c.relname=any(%s)) or
              (n.nspname='biz' and c.relname=any(%s)))
            order by 1,2""",
        (list(private_tables), list(member_read_tables)),
    ).fetchall()
    assert {(schema, name) for schema, name, _, _, _ in relation_rows} == relations
    no_privileges = [False, False, False, False, False, False, False]
    member_read_privileges = [True, False, False, False, False, False, False]
    for schema, _, rls_enabled, authenticated, anon in relation_rows:
        assert rls_enabled is True
        assert authenticated == (
            no_privileges if schema == "decision" else member_read_privileges
        )
        assert anon == no_privileges

    policy_rows = db.execute(
        """select schemaname,tablename,policyname,permissive,
                  roles::text,cmd,qual,with_check
             from pg_policies
            where (schemaname='decision' and tablename=any(%s)) or
                  (schemaname='biz' and tablename=any(%s))
            order by 1,2,3""",
        (list(private_tables), list(member_read_tables)),
    ).fetchall()
    assert policy_rows == [
        ("biz", "ppl_bookings", "read_active_member", "PERMISSIVE",
         "{authenticated}", "SELECT", "app.is_active_member()", None),
        ("biz", "ppl_owner_decisions", "read_active_member", "PERMISSIVE",
         "{authenticated}", "SELECT", "app.is_active_member()", None),
    ]

    decision_sequences = tuple(name + "_id_seq" for name in private_tables)
    biz_sequences = ("ppl_owner_decisions_id_seq", "ppl_bookings_id_seq")
    sequence_rows = db.execute(
        """select n.nspname,c.relname,
                  has_sequence_privilege('authenticated',c.oid,'USAGE') or
                  has_sequence_privilege('authenticated',c.oid,'SELECT') or
                  has_sequence_privilege('authenticated',c.oid,'UPDATE'),
                  has_sequence_privilege('anon',c.oid,'USAGE') or
                  has_sequence_privilege('anon',c.oid,'SELECT') or
                  has_sequence_privilege('anon',c.oid,'UPDATE')
             from pg_class c
             join pg_namespace n on n.oid=c.relnamespace
            where c.relkind='S' and (
              (n.nspname='decision' and c.relname=any(%s)) or
              (n.nspname='biz' and c.relname=any(%s)))
            order by 1,2""",
        (list(decision_sequences), list(biz_sequences)),
    ).fetchall()
    assert {(schema, name) for schema, name, _, _ in sequence_rows} == {
        *(("decision", name) for name in decision_sequences),
        *(("biz", name) for name in biz_sequences),
    }
    assert not any(authenticated or anon
                   for _, _, authenticated, anon in sequence_rows)
```

- [ ] Modify
  `db/tests/test_ppl_offer_domain.py::test_all_production_sql_reference_writers_are_inventoried_and_ordered`
  as a bounded sibling-inventory reconciliation. Rename its original
  four-private-writer map to `private_expected`, derive `task2_relations` from
  that map, and preserve exact equality with the Task-3 owner-decision writer
  added exactly as follows:

```python
private_expected = {
    "biz._record_slot_trusted(jsonb)": {("biz", "broadcast_slots")},
    "biz._record_ppl_vendor_revision(jsonb,bigint,uuid,boolean)": {
        ("biz", "vendors"), ("biz", "vendor_revisions"),
    },
    "biz._record_ppl_choice_set_revision(jsonb,bigint,uuid,boolean)": {
        ("biz", "ppl_choice_sets"), ("biz", "ppl_choice_set_revisions"),
        ("biz", "ppl_choice_set_targets"),
        ("biz", "ppl_choice_set_events"),
    },
    "biz._record_ppl_offer_revision(jsonb,bigint,uuid)": {
        ("biz", "ppl_offer_options"), ("biz", "ppl_offer_revisions"),
        ("biz", "ppl_offer_deliverables"),
        ("biz", "ppl_offer_constraint_facts"),
    },
}
task2_relations = set().union(*private_expected.values())
task2_discovered = {
    signature: targets & task2_relations
    for signature, targets in discovered.items()
    if targets & task2_relations
}
expected = {
    **private_expected,
    "biz.record_ppl_owner_decision(jsonb)": {
        ("biz", "ppl_choice_set_events"),
    },
}
assert task2_discovered == expected
assert task2_relations <= participants

for signature in private_expected:
    details = metadata[signature]
    assert details["authenticated_execute"] is False
    source = details["source"]
    first_mutation = min(item["offset"] for item in details["mutations"])
    lock_at = source.index("ppl_reference_snapshot_lock()")
    assert lock_at < first_mutation
    for mutation in details["mutations"]:
        assert mutation["verb"] == "insert into"
        assert mutation["columns"] is not None
        assert not _PARTICIPATING_STAMPS & mutation["columns"]

public_writers = (
    "biz.create_ppl_vendor(jsonb)", "biz.revise_ppl_vendor(jsonb)",
    "biz.create_ppl_choice_set(jsonb)", "biz.revise_ppl_choice_set(jsonb)",
    "biz.record_ppl_offer_revision(jsonb)",
    "biz.record_ppl_owner_decision(jsonb)",
)
```

  The private-helper ungranted/ACL, global-lock-before-write, and timestamp
  omission pins run only over `private_expected`. The existing `public_writers`
  loop must cover the added owner-decision signature so it reuses the exact
  active-owner → `ppl_begin_command` → replay guard/return → first domain effect
  ordering assertion. Do not weaken the exact map to a subset, omit the new
  signature, add a bespoke duplicate ordering test, or change production code.

- [ ] Replace the path-insensitive Python SQL binding/call helpers and
  `_production_python_participant_mutations` in
  `db/tests/test_ppl_offer_domain.py` with the complete statement-order flow
  scanner below. Keep the existing `allowed_dynamic_calls` tuples and the
  production `expected` writer map byte-for-byte exact; no new exemption is
  authorized. The walker carries separate normal, break, continue, return, and
  raise channels; a handler joins every reachable expression/statement prefix,
  and `finally` runs over every normal, terminating, and implicit-exception
  channel before preserving or overriding its terminator. Loop headers reach a
  finite monotone invariant; body calls and `while` tests are rescanned under
  every back-edge state. Arbitrary context managers retain both suppressed and
  unhandled body-exception paths, including exceptions while later managers or
  their targets are being established. Comprehension assignment expressions
  project only their walrus targets into the containing scope and include the
  zero-iteration/lazy-generator state; ordinary loop targets stay local.
  Container/member assignment invalidates the root binding. A source-parent
  audit rejects every allowed or forbidden SQL-method `Attribute`
  unless that exact node is a direct `Call.func`; the flow audit additionally
  rejects any known alias in a non-direct callee or call argument. Direct and
  chained calls such as `conn.execute(...).fetchone()` remain classifiable.
  Mutable SQL-aggregate discovery is use-driven, never content-driven. For
  every direct allowed method call, it mirrors the resolver over the complete
  first positional SQL expression with an explicit aggregate-context bit. A
  top-level name is not an obligation. Every subscript traverses only its
  `.value` with aggregate context enabled and never traverses its `.slice`;
  tuple/list/set elements, dictionary values, and `BinOp(Add)` operands are
  traversed while preserving the current context. A name reached with aggregate
  context enabled creates an audit obligation for that exact use in its
  enclosing lexical scope. The
  name must have exactly one direct `Assign` or
  `AnnAssign` to a `List`/`Set`/`Dict` literal, and every other reference must
  be the loaded base of that same direct first-argument lookup shape. Multiple
  assignments, alias/non-literal definitions, global/nonlocal declarations,
  alias assignment, member/subscript mutation, return/yield, closure capture,
  whole-container arguments, and unknown-call subscript arguments all fail
  closed. Discovery never examines SQL prefixes, comments, metadata values, or
  empty-binding resolution. A scalar string or immutable-tuple binding reached
  through this conservative aggregate context is deliberately rejected by the
  literal-definition rule and is pinned as such; do not weaken mutable alias
  protection to admit it. Function and async-function
  parameter annotations are scanned for positional-only, positional,
  keyword-only, variadic positional, and variadic keyword parameters, in
  addition to defaults, decorators, and return annotations.
  The resulting exception/loop joins intentionally allow
  conservative false positives when reachability cannot be proved; simplify
  that production control flow rather than adding a dynamic-call exemption.

```python
_SQL_METHODS = frozenset({"execute", "executemany", "copy", "copy_expert"})
_FORBIDDEN_SQL_METHODS = frozenset({
    "copy_from", "copy_records_to_table", "callproc",
})
_SQL_METHOD_ATTRIBUTES = _SQL_METHODS | _FORBIDDEN_SQL_METHODS
_PARTICIPATING_STAMPS = frozenset({
    "created_at", "confirmed_at", "approved_at", "activated_at", "booked_at",
})


def _resolve_sql_expression(node, bindings):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return frozenset({node.value})
    if isinstance(node, ast.Name):
        return bindings.get(node.id)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        resolved = [_resolve_sql_expression(item, bindings) for item in node.elts]
    elif isinstance(node, ast.Dict):
        resolved = [
            _resolve_sql_expression(item, bindings) for item in node.values
        ]
    elif isinstance(node, ast.Subscript):
        # The inventory needs the closed set of possible SQL strings, not the
        # runtime key. A subscript of a closed binding/literal therefore keeps
        # that finite set and remains conservative.
        return _resolve_sql_expression(node.value, bindings)
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _resolve_sql_expression(node.left, bindings)
        right = _resolve_sql_expression(node.right, bindings)
        if left is not None and right is not None:
            return frozenset(a + b for a in left for b in right)
        return None
    else:
        return None
    if any(item is None for item in resolved):
        return None
    return frozenset().union(*resolved) if resolved else frozenset()


def _resolve_sql_method_alias(node, aliases):
    if node is None:
        return None
    possible = set()

    class AliasVisitor(ast.NodeVisitor):
        def visit_Attribute(self, part):
            if part.attr in _SQL_METHOD_ATTRIBUTES:
                possible.add(part.attr)
            self.generic_visit(part)

        def visit_Name(self, part):
            possible.update(aliases.get(part.id, ()))

        def visit_Call(self, part):
            # An invoked method produces its result; it is not itself a method
            # alias value. Its Call is independently inspected by the outer
            # scanner. Arguments still matter because they may pass an alias.
            for argument in part.args:
                self.visit(argument)
            for keyword in part.keywords:
                self.visit(keyword.value)

    AliasVisitor().visit(node)
    return frozenset(possible) if possible else None


def _flow_copy(state):
    literals, aliases = state
    return dict(literals), dict(aliases)


def _flow_join(states):
    assert states
    literal_names = set.intersection(*(set(state[0]) for state in states))
    literals = {
        name: states[0][0][name]
        for name in literal_names
        if all(state[0][name] == states[0][0][name] for state in states[1:])
    }
    aliases = {}
    for name in set().union(*(set(state[1]) for state in states)):
        possible = frozenset().union(*(
            state[1].get(name, frozenset()) for state in states
        ))
        if possible:
            aliases[name] = possible
    return literals, aliases


def _target_names(target):
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, ast.Starred):
        return _target_names(target.value)
    if isinstance(target, (ast.Subscript, ast.Attribute)):
        # A container/member write can invalidate a closed aggregate bound at
        # its root (for example sqls[0] = build_sql()).
        return _target_names(target.value)
    if isinstance(target, (ast.Tuple, ast.List)):
        return set().union(*(_target_names(item) for item in target.elts)) \
            if target.elts else set()
    return set()


def _pattern_names(pattern):
    names = set()
    for node in ast.walk(pattern):
        if isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            names.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            names.add(node.rest)
    return names


def _reject_indirect_sql_method_attributes(relative, tree):
    parents = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute) or \
                node.attr not in _SQL_METHOD_ATTRIBUTES:
            continue
        parent = parents.get(node)
        if not (isinstance(parent, ast.Call) and parent.func is node):
            raise AssertionError(
                f"{relative}:{node.lineno}: "
                "indirect SQL method alias reference is unclassified"
            )


def _reject_mutable_sql_aggregate_escapes(relative, tree):
    parents = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    def enclosing_scope(node):
        current = node
        while current in parents:
            current = parents[current]
            if isinstance(current, (
                    ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda,
                    ast.ClassDef, ast.Module)):
                return current
        return tree

    def contributing_lookup_roots(node, aggregate_context=False):
        if isinstance(node, ast.Constant):
            return ()
        if isinstance(node, ast.Name):
            return (node,) if aggregate_context else ()
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            children = node.elts
        elif isinstance(node, ast.Dict):
            # Dict keys select metadata; only values contribute SQL to the
            # resolver's closed set.
            children = node.values
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            children = (node.left, node.right)
        elif isinstance(node, ast.Subscript):
            # Match _resolve_sql_expression: a subscript contributes only its
            # value expression. Its slice is never SQL and is not traversed.
            return contributing_lookup_roots(
                node.value, aggregate_context=True,
            )
        else:
            return ()
        return tuple(
            root
            for child in children
            for root in contributing_lookup_roots(
                child, aggregate_context=aggregate_context,
            )
        )

    lookup_bases = {}
    permitted_lookup_uses = set()
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call) or not call.args or \
                not isinstance(call.func, ast.Attribute) or \
                call.func.attr not in _SQL_METHODS:
            continue
        for base in contributing_lookup_roots(call.args[0]):
            scope = enclosing_scope(base)
            lookup_bases.setdefault((scope, base.id), base)
            permitted_lookup_uses.add(base)

    for (scope, name), lookup_base in lookup_bases.items():
        definitions = []
        for node in ast.walk(scope):
            if isinstance(node, ast.Assign):
                matching_targets = [
                    target for target in node.targets
                    if isinstance(target, ast.Name)
                    and target.id == name
                    and enclosing_scope(target) is scope
                ]
                if matching_targets:
                    definitions.append((node, matching_targets[0]))
            elif isinstance(node, ast.AnnAssign) and \
                    isinstance(node.target, ast.Name) and \
                    node.target.id == name and \
                    enclosing_scope(node.target) is scope:
                definitions.append((node, node.target))

        if len(definitions) != 1:
            raise AssertionError(
                f"{relative}:{lookup_base.lineno}: mutable SQL aggregate "
                "lookup requires exactly one direct defining assignment"
            )
        assignment, target = definitions[0]
        if isinstance(assignment, ast.Assign):
            direct_target = len(assignment.targets) == 1 and \
                assignment.targets[0] is target
            value = assignment.value
        else:
            direct_target = assignment.target is target
            value = assignment.value
        if not direct_target or not isinstance(
                value, (ast.List, ast.Set, ast.Dict)):
            raise AssertionError(
                f"{relative}:{assignment.lineno}: mutable SQL aggregate "
                "must have one direct literal defining assignment"
            )
        for declaration in ast.walk(scope):
            if isinstance(declaration, (ast.Global, ast.Nonlocal)) and \
                    enclosing_scope(declaration) is scope and \
                    name in declaration.names:
                raise AssertionError(
                    f"{relative}:{declaration.lineno}: mutable SQL aggregate "
                    "cannot use global or nonlocal binding"
                )
        for use in ast.walk(scope):
            if not isinstance(use, ast.Name) or use.id != name or \
                    use is target:
                continue
            if enclosing_scope(use) is not scope:
                raise AssertionError(
                    f"{relative}:{use.lineno}: mutable SQL aggregate escapes "
                    "through a nested lexical scope"
                )
            allowed_lookup = (
                isinstance(use.ctx, ast.Load)
                and use in permitted_lookup_uses
            )
            if not allowed_lookup:
                raise AssertionError(
                    f"{relative}:{use.lineno}: mutable SQL aggregate escapes "
                    "closed first-argument lookup"
                )


def _invalidate_names(state, names):
    literals, aliases = state
    for name in names:
        literals.pop(name, None)
        aliases.pop(name, None)


def _assign_value(state, targets, value):
    literals, aliases = state
    resolved = _resolve_sql_expression(value, literals)
    alias_methods = _resolve_sql_method_alias(value, aliases)
    names = set().union(*(_target_names(target) for target in targets)) \
        if targets else set()
    _invalidate_names(state, names)
    # Unknown destructuring invalidates closed-literal knowledge. A closed
    # value rebind is retained only for one or more plain-name assignment
    # targets. If its RHS may contain a SQL method alias, every destructured
    # name is conservatively marked as a possible alias so a later call fails
    # closed.
    if not targets or not all(isinstance(target, ast.Name) for target in targets):
        if alias_methods is not None:
            for name in names:
                aliases[name] = alias_methods
        return
    for target in targets:
        if resolved is not None:
            literals[target.id] = resolved
        if alias_methods is not None:
            aliases[target.id] = alias_methods


def _python_sql_flow(tree):
    calls = []
    channels = ("normal", "break", "continue", "return", "raise")

    def empty_result():
        return {**{channel: [] for channel in channels}, "exceptions": []}

    def compact_states(states):
        return [] if not states else [_flow_join(states)]

    def compact(result):
        for channel in (*channels, "exceptions"):
            result[channel] = compact_states(result[channel])
        return result

    def merge(*results):
        combined = empty_result()
        for result in results:
            for channel in (*channels, "exceptions"):
                combined[channel].extend(result[channel])
        return compact(combined)

    def normal_result(state, exceptions=()):
        result = empty_result()
        result["normal"] = [_flow_copy(state)]
        result["exceptions"] = list(exceptions)
        return compact(result)

    def terminating_result(channel, state, exceptions=()):
        result = empty_result()
        result[channel] = [_flow_copy(state)]
        result["exceptions"] = list(exceptions)
        return compact(result)

    def checkpoint(state, exceptions):
        exceptions.append(_flow_copy(state))

    def projected_names(base, source, names):
        projected = _flow_copy(base)
        _invalidate_names(projected, names)
        for name in names:
            if name in source[0]:
                projected[0][name] = source[0][name]
            if name in source[1]:
                projected[1][name] = source[1][name]
        return projected

    def visit_expression(
            node, state, context, exceptions, walrus_targets=None):
        if node is None:
            return
        checkpoint(state, exceptions)
        if isinstance(node, ast.NamedExpr):
            visit_expression(
                node.value, state, context, exceptions, walrus_targets,
            )
            _assign_value(state, [node.target], node.value)
            if walrus_targets is not None:
                walrus_targets.update(_target_names(node.target))
            checkpoint(state, exceptions)
            return
        if isinstance(node, ast.Lambda):
            # The lambda body is an independent execution scope. Scan its calls,
            # but do not leak its possible exceptions or bindings outward.
            visit_expression(node.body, ({}, {}), context, [], set())
            return
        if isinstance(node, ast.Call):
            visit_expression(
                node.func, state, context, exceptions, walrus_targets,
            )
            for argument in node.args:
                visit_expression(
                    argument, state, context, exceptions, walrus_targets,
                )
            for keyword in node.keywords:
                visit_expression(
                    keyword.value, state, context, exceptions,
                    walrus_targets,
                )
            calls.append((context, node, dict(state[0]), dict(state[1])))
            checkpoint(state, exceptions)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp,
                             ast.DictComp)):
            outer = _flow_copy(state)
            local = _flow_copy(state)
            local_exceptions = []
            comprehension_targets = set()
            for generator in node.generators:
                visit_expression(
                    generator.iter, local, context, local_exceptions,
                    comprehension_targets,
                )
                _invalidate_names(local, _target_names(generator.target))
                for condition in generator.ifs:
                    visit_expression(
                        condition, local, context, local_exceptions,
                        comprehension_targets,
                    )
            if isinstance(node, ast.DictComp):
                visit_expression(
                    node.key, local, context, local_exceptions,
                    comprehension_targets,
                )
                visit_expression(
                    node.value, local, context, local_exceptions,
                    comprehension_targets,
                )
            else:
                visit_expression(
                    node.elt, local, context, local_exceptions,
                    comprehension_targets,
                )
            # Comprehension loop targets stay local. Assignment-expression
            # targets bind the containing scope, so project only those names
            # back. Joining the zero-iteration state also handles lazy
            # generators whose body may run only after this expression.
            for local_exception in local_exceptions:
                exceptions.append(projected_names(
                    outer, local_exception, comprehension_targets,
                ))
            possible = _flow_join([outer, local])
            updated = projected_names(
                outer, possible, comprehension_targets,
            )
            state[0].clear(); state[0].update(updated[0])
            state[1].clear(); state[1].update(updated[1])
            if walrus_targets is not None:
                walrus_targets.update(comprehension_targets)
            checkpoint(state, exceptions)
            return
        for child in ast.iter_child_nodes(node):
            visit_expression(
                child, state, context, exceptions, walrus_targets,
            )

    def visit_statements(statements, state, context):
        aggregate = empty_result()
        current = [_flow_copy(state)]
        for statement in statements:
            if not current:
                break
            next_states = []
            for incoming in current:
                part = visit_statement(statement, incoming, context)
                next_states.extend(part["normal"])
                for channel in ("break", "continue", "return", "raise"):
                    aggregate[channel].extend(part[channel])
                aggregate["exceptions"].extend(part["exceptions"])
            current = compact_states(next_states)
        aggregate["normal"] = current
        return compact(aggregate)

    def apply_finally(result, statements, context):
        if not statements:
            return result
        completed = empty_result()
        completed["exceptions"].extend(result["exceptions"])
        for original_channel in channels:
            for state in result[original_channel]:
                final = visit_statements(statements, state, context)
                # A normally completed finally preserves the incoming control
                # channel; a terminating finally overrides it.
                completed[original_channel].extend(final["normal"])
                for override in ("break", "continue", "return", "raise"):
                    completed[override].extend(final[override])
                completed["exceptions"].extend(final["exceptions"])
        return compact(completed)

    def visit_statement(statement, state, context):
        state = _flow_copy(state)
        exceptions = []
        checkpoint(state, exceptions)

        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in statement.decorator_list:
                visit_expression(decorator, state, context, exceptions)
            parameters = [
                *statement.args.posonlyargs,
                *statement.args.args,
                *statement.args.kwonlyargs,
            ]
            if statement.args.vararg is not None:
                parameters.append(statement.args.vararg)
            if statement.args.kwarg is not None:
                parameters.append(statement.args.kwarg)
            for parameter in parameters:
                visit_expression(
                    parameter.annotation, state, context, exceptions,
                )
            for default in (*statement.args.defaults,
                            *statement.args.kw_defaults):
                visit_expression(default, state, context, exceptions)
            visit_expression(statement.returns, state, context, exceptions)
            # Parameters and locals begin unknown; no outer literal or alias is
            # inherited into a nested function.
            visit_statements(statement.body, ({}, {}), statement.name)
            _invalidate_names(state, {statement.name})
            return normal_result(state, exceptions)

        if isinstance(statement, ast.ClassDef):
            for value in (*statement.decorator_list, *statement.bases,
                          *(item.value for item in statement.keywords)):
                visit_expression(value, state, context, exceptions)
            visit_statements(statement.body, ({}, {}), context)
            _invalidate_names(state, {statement.name})
            return normal_result(state, exceptions)

        if isinstance(statement, ast.Assign):
            visit_expression(statement.value, state, context, exceptions)
            for target in statement.targets:
                visit_expression(target, state, context, exceptions)
            _assign_value(state, statement.targets, statement.value)
            checkpoint(state, exceptions)
            return normal_result(state, exceptions)

        if isinstance(statement, ast.AnnAssign):
            visit_expression(statement.annotation, state, context, exceptions)
            visit_expression(statement.target, state, context, exceptions)
            if statement.value is None:
                _invalidate_names(state, _target_names(statement.target))
            else:
                visit_expression(statement.value, state, context, exceptions)
                _assign_value(state, [statement.target], statement.value)
            checkpoint(state, exceptions)
            return normal_result(state, exceptions)

        if isinstance(statement, ast.AugAssign):
            visit_expression(statement.target, state, context, exceptions)
            visit_expression(statement.value, state, context, exceptions)
            _assign_value(state, [statement.target], ast.BinOp(
                left=statement.target, op=statement.op, right=statement.value,
            ))
            checkpoint(state, exceptions)
            return normal_result(state, exceptions)

        if isinstance(statement, ast.Delete):
            for target in statement.targets:
                visit_expression(target, state, context, exceptions)
            _invalidate_names(state, set().union(*(
                _target_names(target) for target in statement.targets
            )))
            checkpoint(state, exceptions)
            return normal_result(state, exceptions)

        if isinstance(statement, ast.If):
            visit_expression(statement.test, state, context, exceptions)
            body = visit_statements(statement.body, state, context)
            other = visit_statements(statement.orelse, state, context) \
                if statement.orelse else normal_result(state)
            result = merge(body, other)
            result["exceptions"].extend(exceptions)
            return compact(result)

        if isinstance(statement, ast.Match):
            visit_expression(statement.subject, state, context, exceptions)
            branches = [normal_result(state)]
            for case in statement.cases:
                branch = _flow_copy(state)
                branch_exceptions = []
                _invalidate_names(branch, _pattern_names(case.pattern))
                visit_expression(
                    case.guard, branch, context, branch_exceptions,
                )
                item = visit_statements(case.body, branch, context)
                item["exceptions"].extend(branch_exceptions)
                branches.append(compact(item))
            result = merge(*branches)
            result["exceptions"].extend(exceptions)
            return compact(result)

        if isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
            if isinstance(statement, (ast.For, ast.AsyncFor)):
                visit_expression(statement.iter, state, context, exceptions)
            invariant = _flow_copy(state)
            loop_effects = empty_result()
            exit_states = []
            names = {
                node.id for node in ast.walk(statement)
                if isinstance(node, ast.Name)
            }
            convergence_limit = 2 + len(names) * (len(_SQL_METHODS) + 2)
            for _iteration in range(convergence_limit):
                body_entry = _flow_copy(invariant)
                iteration_exceptions = []
                if isinstance(statement, (ast.For, ast.AsyncFor)):
                    visit_expression(
                        statement.target, body_entry, context,
                        iteration_exceptions,
                    )
                    _invalidate_names(
                        body_entry, _target_names(statement.target),
                    )
                else:
                    # The while test executes at the zero-iteration exit and
                    # on every back-edge, so calls and named-expression effects
                    # must be rescanned under the evolving invariant.
                    visit_expression(
                        statement.test, body_entry, context,
                        iteration_exceptions,
                    )
                    exit_states.append(_flow_copy(body_entry))
                body = visit_statements(statement.body, body_entry, context)
                for channel in ("break", "return", "raise"):
                    loop_effects[channel].extend(body[channel])
                loop_effects["exceptions"].extend(
                    iteration_exceptions + body["exceptions"]
                )
                back_edges = body["normal"] + body["continue"]
                candidate = _flow_join([invariant] + back_edges) \
                    if back_edges else invariant
                if candidate == invariant:
                    break
                invariant = candidate
            else:
                raise AssertionError("SQL flow loop invariant did not converge")

            if isinstance(statement, (ast.For, ast.AsyncFor)):
                exit_states.append(_flow_copy(invariant))
            no_break = compact_states(exit_states)
            if statement.orelse and no_break:
                other = visit_statements(
                    statement.orelse, no_break[0], context,
                )
            else:
                other = normal_result(no_break[0]) if no_break else empty_result()
            result = empty_result()
            result["normal"] = other["normal"] + loop_effects["break"]
            result["return"] = loop_effects["return"] + other["return"]
            result["raise"] = loop_effects["raise"] + other["raise"]
            result["exceptions"] = (
                exceptions + loop_effects["exceptions"] + other["exceptions"]
            )
            return compact(result)

        if isinstance(statement, (ast.With, ast.AsyncWith)):
            active_manager = False
            suppressed_setup = []
            for item in statement.items:
                context_exceptions = []
                visit_expression(
                    item.context_expr, state, context, context_exceptions,
                )
                exceptions.extend(context_exceptions)
                if active_manager:
                    # A prior active manager may suppress failure anywhere in
                    # this later context expression, skipping every remaining
                    # manager and the body.
                    suppressed_setup.extend(context_exceptions)
                # Normal completion of context expression + __enter__ makes
                # this manager active before its optional target is bound.
                active_manager = True
                if item.optional_vars is not None:
                    binding_exceptions = []
                    visit_expression(
                        item.optional_vars, state, context,
                        binding_exceptions,
                    )
                    _invalidate_names(
                        state, _target_names(item.optional_vars),
                    )
                    checkpoint(state, binding_exceptions)
                    exceptions.extend(binding_exceptions)
                    suppressed_setup.extend(binding_exceptions)
            result = visit_statements(statement.body, state, context)
            suppressible_body = compact_states(
                result["exceptions"] + result["raise"]
            )
            suppressible_setup = compact_states(suppressed_setup)
            # An arbitrary context manager may suppress either an implicit
            # body/setup exception or an explicit raise. Preserve both the
            # suppressed normal continuation and the possible unhandled raise.
            result["normal"].extend(
                suppressible_body + suppressible_setup
            )
            result["raise"].extend(
                suppressible_body + suppressible_setup
            )
            result["exceptions"].extend(exceptions)
            return compact(result)

        if isinstance(statement, (ast.Try, ast.TryStar)):
            body = visit_statements(statement.body, state, context)
            if statement.orelse and body["normal"]:
                normal_branch = visit_statements(
                    statement.orelse, body["normal"][0], context,
                )
            else:
                normal_branch = empty_result()
                normal_branch["normal"] = body["normal"]

            handler_states = compact_states(
                body["exceptions"] + body["raise"]
            )
            handler_results = []
            if handler_states:
                for handler in statement.handlers:
                    branch = _flow_copy(handler_states[0])
                    handler_exceptions = []
                    visit_expression(
                        handler.type, branch, context, handler_exceptions,
                    )
                    if handler.name:
                        _invalidate_names(branch, {handler.name})
                    handled = visit_statements(handler.body, branch, context)
                    if handler.name:
                        for channel in channels:
                            for handled_state in handled[channel]:
                                _invalidate_names(
                                    handled_state, {handler.name},
                                )
                    handled["exceptions"].extend(handler_exceptions)
                    handler_results.append(compact(handled))

            result = merge(normal_branch, *handler_results)
            result["break"].extend(body["break"])
            result["continue"].extend(body["continue"])
            result["return"].extend(body["return"])
            # Any implicit/explicit body exception may miss the listed
            # handlers, so retain one conservative unhandled raise channel.
            result["raise"].extend(handler_states)
            result["exceptions"].extend(
                exceptions + body["exceptions"]
            )
            result = compact(result)
            # Implicit exceptions raised in the try body, else suite, or a
            # handler also enter finally as unhandled raises. A normal finally
            # preserves that raise; only its own terminator can override it.
            result["raise"].extend(result["exceptions"])
            return apply_finally(
                compact(result), statement.finalbody, context,
            )

        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            _invalidate_names(state, {
                alias.asname or alias.name.split(".", 1)[0]
                for alias in statement.names
            })
            return normal_result(state, exceptions)

        if isinstance(statement, (ast.Global, ast.Nonlocal)):
            _invalidate_names(state, set(statement.names))
            return normal_result(state, exceptions)

        if isinstance(statement, ast.Return):
            visit_expression(statement.value, state, context, exceptions)
            return terminating_result("return", state, exceptions)

        if isinstance(statement, ast.Raise):
            visit_expression(statement.exc, state, context, exceptions)
            visit_expression(statement.cause, state, context, exceptions)
            checkpoint(state, exceptions)
            return terminating_result("raise", state, exceptions)

        if isinstance(statement, ast.Break):
            return terminating_result("break", state, exceptions)

        if isinstance(statement, ast.Continue):
            return terminating_result("continue", state, exceptions)

        if isinstance(statement, ast.Expr):
            visit_expression(statement.value, state, context, exceptions)
            return normal_result(state, exceptions)

        if isinstance(statement, ast.Assert):
            visit_expression(statement.test, state, context, exceptions)
            visit_expression(statement.msg, state, context, exceptions)
            return normal_result(state, exceptions)

        for child in ast.iter_child_nodes(statement):
            if isinstance(child, ast.expr):
                visit_expression(child, state, context, exceptions)
        return normal_result(state, exceptions)

    visit_statements(tree.body, ({}, {}), None)
    # A finally/body may be visited once per abstract control channel. Collapse
    # those visits by AST identity and join their snapshots so each source call
    # is classified exactly once, against every reachable state.
    combined = {}
    order = []
    for context, node, literals, aliases in calls:
        key = (context, id(node))
        if key not in combined:
            order.append(key)
            combined[key] = (context, node, (literals, aliases))
        else:
            prior_context, prior_node, prior_state = combined[key]
            combined[key] = (
                prior_context, prior_node,
                _flow_join([prior_state, (literals, aliases)]),
            )
    return [
        (combined[key][0], combined[key][1],
         combined[key][2][0], combined[key][2][1])
        for key in order
    ]


def _production_python_participant_mutations(root, participants):
    allowed_dynamic_calls = {
        (
            "import/measure_cross_source_reconciliation.py", "_fetch_one",
            "conn.execute(sql)",
        ),
        (
            "import/measure_cross_source_reconciliation.py", "_fetch_all",
            "conn.execute(sql)",
        ),
        (
            "import/measure_manual_example.py", "main",
            "admin.execute(f'CREATE DATABASE {db_name}')",
        ),
        (
            "import/measure_manual_example.py", "main",
            "conn.execute(m.read_text())",
        ),
        (
            "import/measure_manual_example.py", "main",
            "admin.execute(f'DROP DATABASE {db_name} WITH (FORCE)')",
        ),
    }
    seen_dynamic_calls = {}
    discovered = {}
    trusted_calls = set()
    production_files = sorted({
        path for base in (root / "import", root / "scripts")
        for path in base.rglob("*.py")
        if "tests" not in path.relative_to(root).parts
        and "__pycache__" not in path.parts
    })
    present_relatives = {
        path.relative_to(root).as_posix() for path in production_files
    }

    def record_mutations(relative, lineno, mutations):
        for mutation in mutations:
            if mutation["relation"] not in participants:
                continue
            if mutation["verb"] != "insert into" or \
                    mutation["columns"] is None:
                raise AssertionError(
                    f"{relative}:{lineno}: "
                    "participating Python writes must be closed INSERTs"
                )
            if _PARTICIPATING_STAMPS & mutation["columns"]:
                raise AssertionError(f"{relative}:{lineno}: explicit stamp")
            discovered.setdefault(relative, set()).add(mutation["relation"])

    for path in production_files:
        relative = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
        _reject_indirect_sql_method_attributes(relative, tree)
        _reject_mutable_sql_aggregate_escapes(relative, tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if "_record_slot_trusted(" in node.value:
                    trusted_calls.add(relative)

        for context, node, bindings, aliases in _python_sql_flow(tree):
            direct_method_reference = (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in _SQL_METHOD_ATTRIBUTES
            )
            callee_aliases = _resolve_sql_method_alias(node.func, aliases)
            argument_aliases = [
                _resolve_sql_method_alias(argument, aliases)
                for argument in node.args
            ] + [
                _resolve_sql_method_alias(keyword.value, aliases)
                for keyword in node.keywords
            ]
            if callee_aliases is not None and not direct_method_reference:
                raise AssertionError(
                    f"{relative}:{node.lineno}: "
                    "non-direct SQL method alias is unclassified"
                )
            if any(item is not None for item in argument_aliases):
                raise AssertionError(
                    f"{relative}:{node.lineno}: "
                    "passed SQL method alias is unclassified"
                )
            if isinstance(node.func, ast.Name) and node.func.id in {
                "_fetch_one", "_fetch_all",
            }:
                if relative != "import/measure_cross_source_reconciliation.py" or \
                        len(node.args) < 2:
                    raise AssertionError(
                        f"{relative}:{node.lineno}: SQL wrapper call is unclassified"
                    )
                wrapper_sql = _resolve_sql_expression(node.args[1], bindings)
                if wrapper_sql is None:
                    raise AssertionError(
                        f"{relative}:{node.lineno}: dynamic wrapper SQL is unclassified"
                    )
                wrapper_mutations = []
                for sql in wrapper_sql:
                    wrapper_mutations.extend(_scan_sql_mutations(
                        sql, f"{relative}:{node.lineno}"
                    ))
                record_mutations(relative, node.lineno, wrapper_mutations)
                continue

            if not isinstance(node.func, ast.Attribute):
                continue
            method = node.func.attr
            if method in _FORBIDDEN_SQL_METHODS:
                raise AssertionError(
                    f"{relative}:{node.lineno}: {method} write path is unclassified"
                )
            if method not in _SQL_METHODS:
                continue
            if not node.args:
                raise AssertionError(
                    f"{relative}:{node.lineno}: {method} call has no SQL argument"
                )
            resolved = _resolve_sql_expression(node.args[0], bindings)
            if resolved is None:
                dynamic_key = (relative, context, ast.unparse(node))
                if dynamic_key not in allowed_dynamic_calls:
                    raise AssertionError(
                        f"{relative}:{node.lineno}: dynamic SQL call is unclassified"
                    )
                seen_dynamic_calls[dynamic_key] = \
                    seen_dynamic_calls.get(dynamic_key, 0) + 1
                continue
            classified = []
            for sql in resolved:
                classified.extend(_scan_sql_mutations(
                    sql, f"{relative}:{node.lineno}"
                ))
            if method in {"copy", "copy_expert"} and not classified:
                raise AssertionError(
                    f"{relative}:{node.lineno}: copy SQL is unclassified"
                )
            record_mutations(relative, node.lineno, classified)

    expected_dynamic_calls = {
        key: 1 for key in allowed_dynamic_calls if key[0] in present_relatives
    }
    if seen_dynamic_calls != expected_dynamic_calls:
        raise AssertionError(
            "dynamic SQL exemption inventory changed: "
            f"expected={expected_dynamic_calls!r} actual={seen_dynamic_calls!r}"
        )
    return discovered, trusted_calls
```

- [ ] Append these complete adversarial flow pins beside the existing Python
  writer-inventory tests. They prove annotation/container invalidation; literal
  and dynamic calls in every sync/async parameter-annotation form; branch and
  exception-prefix joins through finally/context suppression; terminating
  control flow; loop fixpoint/back-edge rescans; comprehension walrus scope;
  multi-manager setup suppression; final closed rebinding; the exact permitted
  loader-shaped mutable SQL map lookups through both `Assign` and `AnnAssign`,
  multiple-definition and alias-RHS rejection, plus name-derived elements,
  concatenated elements, mixed SQL/metadata dictionaries, comment-prefixed
  SQL, concatenation-wrapped and nested lookups, alias mutation,
  whole-container, and unknown-call-subscript escape rejection; a key-only
  container in a lookup slice creates no false SQL-source obligation. They also
  pin `(left+right)[0]`, `(sqls,)[0][0]`, and
  `{'wrapped':sqls}['wrapped'][0]`, plus the documented conservative scalar
  wrapper rejection;
  direct/propagated/container/
  passed/nested allowed-method aliases; alias and passed-reference rejection
  for `copy_from`, `copy_records_to_table`, and `callproc`; and all five
  participating stamps.

```python
def _write_synthetic_python(tmp_path, source):
    (tmp_path / "import").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "import" / "synthetic_writer.py").write_text(
        source, encoding="utf-8",
    )


def test_python_writer_literal_binding_then_dynamic_reassignment_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    sql = build_sql()
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_one_dynamic_branch_invalidates_literal_after_join(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql, flag):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    if flag:
        sql = build_sql()
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_annotation_only_invalidates_without_crashing(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    sql: str
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_subscript_mutation_invalidates_root_binding(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    sqls[0] = build_sql()
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_list_comprehension_walrus_binds_outer_scope(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    [(sql := build_sql()) for _value in values]
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_dict_comprehension_walrus_binds_outer_scope(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    {_value: (sql := build_sql()) for _value in values}
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_lazy_generator_walrus_is_conservative(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    _generator = ((sql := build_sql()) for _value in values)
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_comprehension_loop_target_does_not_leak(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    [sql for sql in values]
    conn.execute(sql)
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


@pytest.mark.parametrize("source", [
    """
def run(conn, build_sql, might_raise):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    try:
        sql = build_sql()
        might_raise()
    except RuntimeError:
        pass
    conn.execute(sql)
""",
    """
def run(conn, build_sql, might_raise, flag):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    try:
        if flag:
            sql = build_sql()
        might_raise()
    except RuntimeError:
        pass
    conn.execute(sql)
""",
])
def test_python_writer_try_handler_joins_every_exception_prefix(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn, build_sql, might_raise):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    try:
        pass
    except RuntimeError:
        pass
    else:
        sql = build_sql()
        might_raise()
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    finally:
        conn.execute(sql)
""",
    """
def run(conn, build_sql, might_raise):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    try:
        raise RuntimeError()
    except RuntimeError:
        sql = build_sql()
        might_raise()
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    finally:
        conn.execute(sql)
""",
])
def test_python_writer_finally_sees_else_and_handler_implicit_exceptions(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    for _value in values:
        sql = build_sql()
        break
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    conn.execute(sql)
""",
    """
def run(conn, build_sql, values, flag):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    for _value in values:
        if flag:
            sql = build_sql()
            break
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    conn.execute(sql)
""",
])
def test_python_writer_break_state_is_not_overwritten_by_unreachable_literal(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    for _value in values:
        sql = build_sql()
        continue
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    conn.execute(sql)
""",
    """
def run(conn, build_sql, values, flag):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    for _value in values:
        if flag:
            sql = build_sql()
            continue
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    conn.execute(sql)
""",
])
def test_python_writer_continue_state_reaches_loop_exit_conservatively(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    for _value in values:
        conn.execute(sql)
        sql = build_sql()
""",
    """
def run(conn, build_sql, values):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    for _value in values:
        conn.execute(sql)
        sql = build_sql()
        continue
""",
    """
def run(conn, build_sql, flag):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    while flag:
        conn.execute(sql)
        sql = build_sql()
""",
    """
def run(conn, build_sql, flag):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    while flag:
        conn.execute(sql)
        sql = build_sql()
        continue
""",
])
def test_python_writer_loop_back_edge_rescans_second_iteration(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_while_test_is_reevaluated_at_loop_fixpoint(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sql = "select 1"
    while conn.execute(sql):
        sql = build_sql()
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("body", [
    """
        sql = build_sql()
        might_raise()
        sql = "insert into biz.products(name_ko) values ('synthetic')"
""",
    """
        sql = build_sql()
        raise RuntimeError()
        sql = "insert into biz.products(name_ko) values ('synthetic')"
""",
])
def test_python_writer_with_suppression_keeps_exception_state_reachable(
        tmp_path, body):
    _write_synthetic_python(tmp_path, f"""
from contextlib import suppress

def run(conn, build_sql, might_raise):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    with suppress(RuntimeError):
{body}
    conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn, build_sql, outer_suppressor, make_context, reset_context):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    with outer_suppressor(), \
            make_context(sql := build_sql()), \
            reset_context(sql := "insert into biz.products(name_ko) values ('synthetic')"):
        pass
    conn.execute(sql)
""",
    """
async def run(conn, build_sql, outer_suppressor, make_context, reset_context):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    async with outer_suppressor(), \
            make_context(sql := build_sql()), \
            reset_context(sql := "insert into biz.products(name_ko) values ('synthetic')"):
        pass
    conn.execute(sql)
""",
    """
def run(conn, build_sql, outer_suppressor, make_context, reset_context,
        holders):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    with outer_suppressor(), \
            make_context() as holders[(sql := build_sql())], \
            reset_context(sql := "insert into biz.products(name_ko) values ('synthetic')"):
        pass
    conn.execute(sql)
""",
])
def test_python_writer_later_manager_setup_can_be_suppressed(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("terminator", ["return", "raise RuntimeError()"])
def test_python_writer_finally_observes_return_and_raise_states(
        tmp_path, terminator):
    _write_synthetic_python(tmp_path, f"""
def run(conn, build_sql):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    try:
        sql = build_sql()
        {terminator}
        sql = "insert into biz.products(name_ko) values ('synthetic')"
    finally:
        conn.execute(sql)
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_unconditional_final_literal_rebind_is_classified(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sql = build_sql()
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    conn.execute(sql)
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


@pytest.mark.parametrize("method", [
    "execute", "executemany", "copy", "copy_expert",
])
def test_python_writer_named_sql_method_aliases_fail_closed(tmp_path, method):
    _write_synthetic_python(tmp_path, f"""
def run(conn):
    writer = conn.{method}
    writer("insert into biz.products(name_ko) values ('synthetic')")
""")
    with pytest.raises(AssertionError, match="SQL method"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn):
    writers = [conn.execute]
    writers[0]("insert into biz.products(name_ko) values ('synthetic')")
""",
    """
def run(conn):
    [conn.execute][0](
        "insert into biz.products(name_ko) values ('synthetic')"
    )
""",
    """
def run(conn):
    writer = conn.execute
    propagated = writer
    propagated("insert into biz.products(name_ko) values ('synthetic')")
""",
])
def test_python_writer_non_direct_method_alias_shapes_fail_closed(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="SQL method"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def invoke(writer, sql):
    writer(sql)

def run(conn):
    invoke(
        conn.execute,
        "insert into biz.products(name_ko) values ('synthetic')",
    )
""",
    """
def invoke(*, writer, sql):
    writer(sql)

def run(conn):
    invoke(
        writer=conn.execute,
        sql="insert into biz.products(name_ko) values ('synthetic')",
    )
""",
])
def test_python_writer_method_alias_passed_to_wrapper_fails_closed(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(AssertionError, match="SQL method"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("source", [
    """
def run(conn):
    writer = conn.execute
    def nested():
        writer("insert into biz.products(name_ko) values ('synthetic')")
    nested()
""",
    """
def run(conn):
    def nested(writer=conn.execute):
        writer("insert into biz.products(name_ko) values ('synthetic')")
    nested()
""",
    """
def run(conn):
    class Holder:
        writer = conn.execute
    Holder.writer("insert into biz.products(name_ko) values ('synthetic')")
""",
])
def test_python_writer_source_parent_audit_rejects_nested_aliases(
        tmp_path, source):
    _write_synthetic_python(tmp_path, source)
    with pytest.raises(
            AssertionError, match="indirect SQL method alias reference"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_source_parent_audit_allows_direct_chained_call(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn):
    conn.execute(
        "insert into biz.products(name_ko) values ('synthetic')"
    ).fetchone()
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


def test_python_writer_name_derived_sql_element_alias_mutation_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    statement = "insert into biz.products(name_ko) values ('synthetic')"
    sqls = [statement]
    alias = sqls
    alias[0] = build_sql()
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_concatenated_sql_element_alias_mutation_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    prefix = "insert into biz.products"
    sqls = [prefix + "(name_ko) values ('synthetic')"]
    alias = sqls
    alias[0] = build_sql()
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_mixed_sql_metadata_dict_alias_mutation_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sql_by_key = {
        "product": "insert into biz.products(name_ko) values ('synthetic')",
        "metadata": "synthetic-label",
    }
    alias = sql_by_key
    alias["product"] = build_sql()
    conn.execute(sql_by_key["product"])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_comment_prefixed_sql_alias_mutation_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = [
        "/* synthetic */ "
        "insert into biz.products(name_ko) values ('synthetic')"
    ]
    alias = sqls
    alias[0] = build_sql()
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_concatenation_wrapped_lookup_alias_mutation_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    alias = sqls
    alias[0] = build_sql()
    conn.execute(sqls[0] + "")
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_nested_lookup_alias_mutation_fails_closed(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = {
        "outer": {
            "inner": "insert into biz.products(name_ko) values ('synthetic')",
        },
    }
    alias = sqls
    alias["outer"] = build_sql()
    conn.execute(sqls["outer"]["inner"])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_key_only_container_creates_no_sql_lookup_obligation(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, consume):
    mapping = {
        "product": "insert into biz.products(name_ko) values ('synthetic')",
    }
    keys = ["product"]
    consume(keys)
    conn.execute(mapping[keys[0]])
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


def test_python_writer_binop_then_subscript_alias_mutation_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    left = ["insert into biz.products(name_ko) values ('synthetic')"]
    right = [""]
    alias = left
    alias[0] = build_sql()
    conn.execute((left + right)[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_tuple_then_nested_subscript_alias_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    alias = sqls
    alias[0] = build_sql()
    conn.execute((sqls,)[0][0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_dict_then_nested_subscript_alias_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    alias = sqls
    alias[0] = build_sql()
    conn.execute({"wrapped": sqls}["wrapped"][0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_scalar_immutable_wrapper_is_conservatively_rejected(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn):
    sql = "insert into biz.products(name_ko) values ('synthetic')"
    conn.execute((sql,)[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_mutable_sql_alias_then_mutation_fails_closed(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, build_sql):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    alias = sqls
    alias[0] = build_sql()
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_mutable_sql_container_argument_fails_closed(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, mutate):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    mutate(sqls)
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_mutable_sql_unknown_call_subscript_fails_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, mutate):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    mutate(sqls[0])
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_mutable_sql_multiple_definitions_fail_closed(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn):
    sqls = ["insert into biz.products(name_ko) values ('synthetic')"]
    sqls = ["insert into biz.products(name_ko) values ('synthetic-2')"]
    conn.execute(sqls[0])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_mutable_sql_alias_rhs_definition_fails_closed(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn):
    source = {
        "product": "insert into biz.products(name_ko) values ('synthetic')",
    }
    sql_by_key = source
    conn.execute(sql_by_key["product"])
""")
    with pytest.raises(AssertionError, match="mutable SQL aggregate"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_writer_loader_shaped_mutable_sql_map_lookup_is_closed(
        tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, entity_type):
    sql_by_entity = {
        "product": "insert into biz.products(name_ko) values ('synthetic')",
        "lookup": "select id from biz.products where name_ko='synthetic'",
    }
    conn.execute(sql_by_entity[entity_type])
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


def test_python_writer_annotated_mutable_sql_map_lookup_is_closed(tmp_path):
    _write_synthetic_python(tmp_path, """
def run(conn, entity_type):
    sql_by_entity: dict[str, str] = {
        "product": "insert into biz.products(name_ko) values ('synthetic')",
        "lookup": "select id from biz.products where name_ko='synthetic'",
    }
    conn.execute(sql_by_entity[entity_type])
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


@pytest.mark.parametrize("declaration", ["def", "async def"])
def test_python_writer_all_parameter_annotation_kinds_are_scanned(
        tmp_path, declaration):
    _write_synthetic_python(tmp_path, f"""
def run(conn):
    {declaration} annotated(
        positional_only: conn.execute(
            "insert into biz.products(name_ko) values ('synthetic')"
        ), /,
        positional: conn.execute(
            "insert into biz.products(name_ko) values ('synthetic')"
        ),
        *args: conn.execute(
            "insert into biz.products(name_ko) values ('synthetic')"
        ),
        keyword_only: conn.execute(
            "insert into biz.products(name_ko) values ('synthetic')"
        ),
        **kwargs: conn.execute(
            "insert into biz.products(name_ko) values ('synthetic')"
        )
    ):
        pass
""")
    discovered, trusted = _production_python_participant_mutations(
        tmp_path, {("biz", "products")}
    )
    assert discovered == {
        "import/synthetic_writer.py": {("biz", "products")},
    }
    assert trusted == set()


@pytest.mark.parametrize("declaration", ["def", "async def"])
def test_python_writer_dynamic_parameter_annotation_fails_closed(
        tmp_path, declaration):
    _write_synthetic_python(tmp_path, f"""
def run(conn, build_sql):
    sql = build_sql()
    {declaration} annotated(value: conn.execute(sql)):
        pass
""")
    with pytest.raises(AssertionError, match="dynamic SQL call"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("method", sorted(_FORBIDDEN_SQL_METHODS))
def test_python_writer_forbidden_method_aliases_fail_closed(tmp_path, method):
    _write_synthetic_python(tmp_path, f"""
def run(conn):
    writer = conn.{method}
    writer("synthetic")
""")
    with pytest.raises(
            AssertionError, match="indirect SQL method alias reference"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("method", sorted(_FORBIDDEN_SQL_METHODS))
def test_python_writer_forbidden_method_arguments_fail_closed(tmp_path, method):
    _write_synthetic_python(tmp_path, f"""
def invoke(writer):
    writer("synthetic")

def run(conn):
    invoke(conn.{method})
""")
    with pytest.raises(
            AssertionError, match="indirect SQL method alias reference"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


@pytest.mark.parametrize("stamp", sorted(_PARTICIPATING_STAMPS))
def test_python_writer_rejects_every_explicit_participating_stamp(
        tmp_path, stamp):
    _write_synthetic_python(tmp_path, f"""
def run(conn):
    conn.execute(
        "insert into biz.products(name_ko,{stamp}) "
        "values ('synthetic', transaction_timestamp())"
    )
""")
    with pytest.raises(AssertionError, match="explicit stamp"):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )
```

  Retain `test_python_dynamic_sql_exemptions_are_exact_not_file_wide`,
  `test_all_production_python_reference_writers_are_inventoried`, and its exact
  expected production map unchanged. Run these new tests RED before replacing
  the old scanner; a syntax/fixture failure is not the expected RED.

- [ ] Run the red set:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_domain.py \
  db/tests/test_ppl_decision_policy.py \
  db/tests/test_ppl_offer_evaluation.py \
  db/tests/test_ppl_offer_cutoff.py \
  db/tests/test_rls_grants.py -q
```

Expected before migrations: missing `decision` schema and missing policy RPCs.
Do not proceed on a test syntax/fixture failure.

## Task 3A — Step 2: Create exact private policy/scenario schema

- [ ] Migration 005 starts exactly:

Every immutable Task-3 timestamp that can participate in an as-of selector or
paged projection—including `decision.evaluation_evidence_items.created_at`—uses
`default app.ppl_reference_created_at()`. Fixed public wrappers and private
production INSERTs use those defaults. Booking is the sole production INSERT
that supplies an explicit participating timestamp: its budget helper already
holds the same reference lock, obtains `booked_at` from
`app.ppl_reference_created_at()`, derives `business_month` from that exact
value, and passes both atomically. Any other explicit timestamp is allowed only
to a trusted administrator for synthetic fixtures or a
separately reviewed repair; that bypass does not participate in the pagination
guarantee.

```sql
do $$
declare helper regprocedure:=to_regprocedure(
  'app.ppl_rethrow_or_redact(text,text,text,text,text,text)');
        snapshot_lock regprocedure:=to_regprocedure(
  'app.ppl_reference_snapshot_lock()');
        created_stamp regprocedure:=to_regprocedure(
  'app.ppl_reference_created_at()');
begin
  if helper is null or
     has_function_privilege('authenticated',helper::oid,'EXECUTE') or
     has_function_privilege('anon',helper::oid,'EXECUTE') then
    raise exception 'Task-2 private PPL error boundary is absent or exposed';
  end if;
  if snapshot_lock is null or created_stamp is null or
     not exists(
       select 1 from pg_proc p where p.oid=snapshot_lock::oid
        and p.provolatile='v' and p.prosecdef
        and p.prorettype::regtype::text='void'
        and p.proconfig=array['search_path=pg_catalog, pg_temp']) or
     not exists(
       select 1 from pg_proc p where p.oid=created_stamp::oid
        and p.provolatile='v' and p.prosecdef
        and p.prorettype::regtype::text='timestamp with time zone'
        and p.proconfig=array['search_path=app, pg_catalog, pg_temp']) or
     has_function_privilege('authenticated',snapshot_lock::oid,'EXECUTE') or
     has_function_privilege('anon',snapshot_lock::oid,'EXECUTE') or
     has_function_privilege('authenticated',created_stamp::oid,'EXECUTE') or
     has_function_privilege('anon',created_stamp::oid,'EXECUTE') then
    raise exception 'Task-2 reference snapshot helpers are absent, mutable in contract, or exposed';
  end if;
end $$;

create schema decision;
revoke all on schema decision from public,anon,authenticated;

create table decision.formula_versions (
  id bigint generated always as identity primary key,
  version_label text not null unique,
  formula_doc_sha256 text not null,
  rule_set_sha256 text not null,
  target_metric_code text not null,
  scenario_input_net_of_returns boolean not null,
  package_allocation_mode text not null,
  timing_basis text not null,
  scenario_mode text not null,
  counterfactual_method text not null,
  scenario_input_scale smallint not null,
  owner_ruling_ref text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint formula_label_check check(version_label~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint formula_doc_hash_check check(formula_doc_sha256~'^[0-9a-f]{64}$'),
  constraint formula_rule_set_hash_check check(rule_set_sha256~'^[0-9a-f]{64}$'),
  constraint formula_metadata_text_check check(
    target_metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    package_allocation_mode~'^[a-z][a-z0-9_-]{0,63}$' and
    timing_basis~'^[a-z][a-z0-9_-]{0,63}$' and
    owner_ruling_ref=btrim(owner_ruling_ref) and
    char_length(owner_ruling_ref) between 1 and 500),
  constraint formula_scenario_mode_check check(
    scenario_mode in ('target_lines','direct_campaign_contribution')),
  constraint formula_counterfactual_method_check check(
    counterfactual_method in ('owner_manual_without_ppl','matched_internal',
      'pre_post_window','other_owner_approved')),
  constraint formula_scenario_input_scale_check check(
    scenario_input_scale between 0 and 12)
);

create table decision.formula_commission_rules (
  id bigint generated always as identity primary key,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  rule_key text not null,
  commission_model text,
  formula_kind text not null,
  metric_code text not null,
  unit_code text not null,
  rate numeric(30,12),
  contribution_per_unit numeric(30,12),
  scale smallint not null,
  rounding_mode text not null,
  rounding_point text not null,
  final_money_scale smallint not null,
  threshold_basis text not null,
  break_even_unit_rounding text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint formula_rule_key_check check(rule_key~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint formula_rule_unique unique(formula_version_id,rule_key),
  constraint formula_rule_model_unique unique(formula_version_id,commission_model),
  constraint formula_rule_text_check check(
    (commission_model is null or commission_model in
      ('정률','반특','완특','직매입','반반특','정액')) and
    metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    unit_code~'^[a-z][a-z0-9_-]{0,31}$'),
  constraint formula_kind_check check(formula_kind in
    ('linear_rate','per_settled_unit','direct_campaign_contribution')),
  constraint formula_parameter_check check(
    (formula_kind='linear_rate' and rate is not null and contribution_per_unit is null) or
    (formula_kind='per_settled_unit' and rate is null and contribution_per_unit is not null) or
    (formula_kind='direct_campaign_contribution' and rate is null and contribution_per_unit is null)),
  constraint formula_scale_check check(scale between 0 and 12),
  constraint formula_rounding_mode_check check(rounding_mode in ('half_up','half_even','truncate')),
  constraint formula_rounding_point_check check(rounding_point in ('per_line','final_only')),
  constraint formula_money_scale_check check(final_money_scale=0),
  constraint formula_threshold_check check(threshold_basis in ('pre_round','post_round')),
  constraint formula_unit_rounding_check check(break_even_unit_rounding in
    ('ceil','half_up','half_even','truncate','not_applicable'))
);
create unique index formula_rule_model_mapping_unique_idx
  on decision.formula_commission_rules(
    formula_version_id,coalesce(commission_model,'__NULL__'));

create table decision.formula_approvals (
  id bigint generated always as identity primary key,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  rule_set_sha256 text not null,
  approved_by uuid not null,
  approval_reason text not null,
  approved_at timestamptz not null default app.ppl_reference_created_at(),
  constraint formula_approval_unique unique(formula_version_id,approved_by),
  constraint formula_approval_hash_check check(rule_set_sha256~'^[0-9a-f]{64}$')
);

create table decision.risk_policies (
  id bigint generated always as identity primary key,
  version_label text not null unique,
  choice_set_budget_amount numeric(18,0),
  monthly_budget_amount numeric(18,0),
  downside_limit_amount numeric(18,0),
  experimental_budget_amount numeric(18,0),
  risk_reserve_amount numeric(18,0),
  manual_buy_allowed boolean not null,
  pilot_booking_allowed boolean not null,
  business_timezone text not null,
  monthly_budget_basis text not null,
  action_truth_table jsonb not null,
  policy_sha256 text not null,
  owner_ruling_ref text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint risk_label_check check(version_label~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint risk_metadata_check check(
    business_timezone=btrim(business_timezone) and
    char_length(business_timezone) between 1 and 64 and
    owner_ruling_ref=btrim(owner_ruling_ref) and
    char_length(owner_ruling_ref) between 1 and 500 and
    jsonb_typeof(action_truth_table)='array' and
    jsonb_array_length(action_truth_table) between 1 and 50),
  constraint risk_nonnegative_check check(
    (choice_set_budget_amount is null or choice_set_budget_amount>=0) and
    (monthly_budget_amount is null or monthly_budget_amount>=0) and
    (downside_limit_amount is null or downside_limit_amount>=0) and
    (experimental_budget_amount is null or experimental_budget_amount>=0) and
    (risk_reserve_amount is null or risk_reserve_amount>=0)),
  constraint risk_month_basis_check check(monthly_budget_basis='booked_at_calendar_month'),
  constraint risk_policy_hash_check check(policy_sha256~'^[0-9a-f]{64}$')
);

create table decision.risk_action_rules (
  id bigint generated always as identity primary key,
  risk_policy_id bigint not null
    references decision.risk_policies(id) on delete restrict,
  precedence smallint not null,
  condition_code text not null,
  comparison text not null,
  threshold_source text,
  action text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint risk_action_precedence_check check(precedence between 1 and 50),
  constraint risk_action_condition_check
    check(condition_code~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint risk_action_comparison_check check(comparison in
    ('lt','lte','eq','gte','gt','is_true','is_false','is_null','is_not_null')),
  constraint risk_action_threshold_check check(
    threshold_source is null or threshold_source~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint risk_action_value_check check(action in
    ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO')),
  constraint risk_action_precedence_unique unique(risk_policy_id,precedence)
);
create index risk_action_policy_condition_idx
  on decision.risk_action_rules(risk_policy_id,condition_code,id);

create table decision.risk_policy_approvals (
  id bigint generated always as identity primary key,
  risk_policy_id bigint not null references decision.risk_policies(id) on delete restrict,
  policy_sha256 text not null,
  approved_by uuid not null,
  approval_reason text not null,
  approved_at timestamptz not null default app.ppl_reference_created_at(),
  constraint risk_approval_unique unique(risk_policy_id,approved_by),
  constraint risk_approval_hash_check check(policy_sha256~'^[0-9a-f]{64}$')
);

create table decision.policy_pair_activation_events (
  id bigint generated always as identity primary key,
  supersedes_id bigint unique references decision.policy_pair_activation_events(id) on delete restrict,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  risk_policy_id bigint not null references decision.risk_policies(id) on delete restrict,
  formula_rule_set_sha256 text not null,
  risk_policy_sha256 text not null,
  activation_reason text not null,
  activated_by uuid not null,
  activated_at timestamptz not null default app.ppl_reference_created_at(),
  constraint policy_activation_formula_hash_check
    check(formula_rule_set_sha256~'^[0-9a-f]{64}$'),
  constraint policy_activation_risk_hash_check
    check(risk_policy_sha256~'^[0-9a-f]{64}$'),
  constraint policy_activation_reason_check check(
    activation_reason=btrim(activation_reason) and
    char_length(activation_reason) between 1 and 500)
);
create unique index policy_pair_one_root_idx on decision.policy_pair_activation_events((true))
where supersedes_id is null;
create unique index policy_pair_one_successor_idx
  on decision.policy_pair_activation_events(supersedes_id)
  where supersedes_id is not null;

create table decision.initial_format_rulings (
  id bigint generated always as identity primary key,
  format_status text not null,
  ruling_sha256 text not null,
  ruling_ref text not null,
  approved_by uuid not null,
  approved_at timestamptz not null default app.ppl_reference_created_at(),
  constraint initial_format_status_check
    check(format_status in ('manual_only','manual_csv_xlsx')),
  constraint initial_format_hash_check
    check(ruling_sha256~'^[0-9a-f]{64}$'),
  constraint initial_format_ref_check check(
    ruling_ref=btrim(ruling_ref) and char_length(ruling_ref) between 1 and 500),
  constraint initial_format_one_vote_per_owner unique(approved_by)
);

create table decision.manual_scenario_sets (
  id bigint generated always as identity primary key,
  choice_set_revision_id bigint not null references biz.ppl_choice_set_revisions(id) on delete restrict,
  offer_revision_id bigint not null references biz.ppl_offer_revisions(id) on delete restrict,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  scenario_mode text not null,
  uncertainty_rationale text not null,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint scenario_mode_check check(scenario_mode in
    ('target_lines','direct_campaign_contribution')),
  constraint scenario_offer_formula_unique
    unique(offer_revision_id,formula_version_id),
  constraint scenario_text_check check(
    uncertainty_rationale=btrim(uncertainty_rationale) and
    char_length(uncertainty_rationale) between 1 and 1000 and
    confirmation_reason=btrim(confirmation_reason) and
    char_length(confirmation_reason) between 1 and 500)
);

create table decision.manual_scenario_baselines (
  id bigint generated always as identity primary key,
  scenario_set_id bigint not null references decision.manual_scenario_sets(id) on delete restrict,
  client_ref text not null,
  target_id bigint references biz.ppl_choice_set_targets(id) on delete restrict,
  formula_rule_id bigint references decision.formula_commission_rules(id) on delete restrict,
  counterfactual_method text not null,
  metric_code text not null,
  unit_code text not null,
  source_ref text not null,
  assumption_rationale text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint scenario_baseline_unique unique(scenario_set_id,client_ref),
  constraint scenario_baseline_ref_check
    check(client_ref~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint scenario_baseline_text_check check(
    counterfactual_method~'^[a-z][a-z0-9_-]{0,63}$' and
    metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    unit_code~'^[a-z][a-z0-9_-]{0,31}$' and
    source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500 and
    assumption_rationale=btrim(assumption_rationale) and
    char_length(assumption_rationale) between 1 and 500),
  constraint scenario_baseline_grain_check check(
    (target_id is null and formula_rule_id is null) or
    (target_id is not null and formula_rule_id is not null))
);
create unique index scenario_baseline_target_rule_unique_idx
  on decision.manual_scenario_baselines(
    scenario_set_id,target_id,formula_rule_id)
  where target_id is not null and formula_rule_id is not null;
create unique index scenario_baseline_direct_unique_idx
  on decision.manual_scenario_baselines(scenario_set_id)
  where target_id is null and formula_rule_id is null;

create table decision.manual_scenario_values (
  id bigint generated always as identity primary key,
  baseline_id bigint not null references decision.manual_scenario_baselines(id) on delete restrict,
  scenario text not null,
  value numeric(30,12) not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint scenario_value_kind_check check(scenario in ('downside','base','upside')),
  constraint scenario_value_unique unique(baseline_id,scenario)
);
```

- [ ] Append this exact private-table closure to migration 005. Every private
  table has RLS enabled with zero policies, and no table/sequence privilege is
  available to a client:

```sql
do $$
declare t text;
begin
  foreach t in array array[
    'formula_versions','formula_commission_rules','formula_approvals',
    'risk_policies','risk_action_rules','risk_policy_approvals',
    'policy_pair_activation_events','initial_format_rulings',
    'manual_scenario_sets',
    'manual_scenario_baselines','manual_scenario_values'
  ] loop
    execute format('alter table decision.%I enable row level security',t);
    execute format(
      'revoke all on table decision.%I from public,anon,authenticated',t);
    execute format(
      'revoke all on sequence decision.%I_id_seq from public,anon,authenticated',t);
    execute format(
      'create trigger %I before update or delete on decision.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on decision.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

revoke all on schema decision from public,anon,authenticated;
```

Task 2 already enumerates every Task-3 operation in
`app.command_receipts.operation`; migration 005 asserts rather than conditionally
modifying that contract:

```sql
do $$
declare missing text; definition text;
begin
  select pg_get_constraintdef(c.oid,true) into definition
  from pg_constraint c
  where c.conrelid='app.command_receipts'::regclass
    and c.conname='receipt_operation_check';
  if definition is null then
    raise exception 'Task-2 command receipt operation constraint is absent';
  end if;
  select op into missing
  from unnest(array[
    'record_ppl_manual_scenarios','create_ppl_formula_version',
    'approve_ppl_formula_version','create_ppl_risk_policy',
    'approve_ppl_risk_policy','activate_ppl_policy_pair',
    'record_ppl_initial_format_ruling',
    'seal_ppl_offer_evaluation','record_ppl_owner_decision'
  ]) op
  where definition not like '%'||op||'%'
  limit 1;
  if missing is not null then
    raise exception 'Task-2 command receipt contract missing operation %',missing;
  end if;
end $$;
```

### Literal policy create/approve/activate infrastructure

These bodies are independent of the owner-selected values. Append them to
migration 005 exactly; Gate B/C supplies rows through these closed functions,
not edits to their validation or privilege behavior:

The legacy wire/table names `rule_set_sha256` and
`formula_rule_set_sha256` mean SHA-256 of UTF-8
`canonical_formula_body::jsonb::text` under `pg-jsonb-text-v1`. The canonical
body retains all eleven validated `create_ppl_formula_version.body` fields—
`version_label`, `formula_doc_sha256`, `target_metric_code`,
`scenario_input_net_of_returns`, `package_allocation_mode`, `timing_basis`,
`scenario_mode`, `counterfactual_method`, `scenario_input_scale`, complete
`rules`, and `owner_ruling_ref`—and only reorders `rules` by `rule_key ASC`.
There is no exclusion list and no other array/object normalization.

Activation uses the same formula-then-risk approval/member lock order as the
scenario, sealing, and owner-decision surfaces. After the pair-activation
advisory lock and current activation row, it locks the exact digest-qualified
formula approvals and their active-owner membership rows in
`approved_by, approval_id` order, then the exact risk approvals and membership
rows in that same order. It re-derives both exact two-owner counts and rechecks
both immutable version/digest rows only after those locks are held, before the
activation insert. A concurrent membership revocation therefore either lands
before these checks and makes activation fail closed, or waits until the
activation transaction commits. Activation never takes the membership-limit
advisory lock, so this order introduces no cycle with the membership update
trigger.

```sql
create function decision._formula_contract_digest(p_body jsonb) returns text
language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select encode(public.digest(convert_to(
    jsonb_set(p_body,'{rules}',coalesce((
      select jsonb_agg(rule order by rule->>'rule_key')
      from jsonb_array_elements(p_body->'rules') rule
    ),'[]'::jsonb),false)::text,'UTF8'),'sha256'),'hex')
$$;

create function decision._risk_policy_digest(p_body jsonb) returns text
language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select encode(public.digest(convert_to(
    jsonb_set(p_body,'{action_truth_table}',coalesce((
      select jsonb_agg(rule order by (rule->>'precedence')::integer)
      from jsonb_array_elements(p_body->'action_truth_table') rule
    ),'[]'::jsonb),false)::text,'UTF8'),'sha256'),'hex')
$$;

create function decision._validate_formula_body(b jsonb) returns void
language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r jsonb; n integer; seen_keys text[]:='{}'; seen_models text[]:='{}';
begin
  perform app.ppl_assert_keys(b,array[
    'version_label','formula_doc_sha256','target_metric_code',
    'scenario_input_net_of_returns','package_allocation_mode','timing_basis',
    'scenario_mode','counterfactual_method','scenario_input_scale',
    'rules','owner_ruling_ref'],'/body');
  perform app.ppl_required_text(b,'version_label','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_required_text(b,'formula_doc_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'target_metric_code','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_boolean(b,'scenario_input_net_of_returns','/body',false);
  perform app.ppl_required_text(b,'package_allocation_mode','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_required_text(b,'timing_basis','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  if jsonb_typeof(b->'scenario_mode')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','시나리오 모드는 문자열이어야 합니다.',
      '/body/scenario_mode');
  end if;
  if b->>'scenario_mode' not in
     ('target_lines','direct_campaign_contribution') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','시나리오 모드가 올바르지 않습니다.',
      '/body/scenario_mode');
  end if;
  if jsonb_typeof(b->'counterfactual_method')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','기준선 방법은 문자열이어야 합니다.',
      '/body/counterfactual_method');
  end if;
  if b->>'counterfactual_method' not in
     ('owner_manual_without_ppl','matched_internal','pre_post_window',
      'other_owner_approved') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','기준선 방법이 올바르지 않습니다.',
      '/body/counterfactual_method');
  end if;
  perform app.ppl_integer(
    b,'scenario_input_scale','/body',false,0,12);
  perform app.ppl_required_text(b,'owner_ruling_ref','/body',null,500);
  if jsonb_typeof(b->'rules')<>'array' or jsonb_array_length(b->'rules') not between 1 and 20 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','수식 규칙은 1~20개여야 합니다.','/body/rules');
  end if;
  for r in select value from jsonb_array_elements(b->'rules') loop
    perform app.ppl_assert_keys(r,array[
      'rule_key','commission_model','formula_kind','metric_code','unit_code',
      'rate','contribution_per_unit','scale','rounding_mode','rounding_point',
      'final_money_scale','threshold_basis','break_even_unit_rounding'],
      '/body/rules');
    perform app.ppl_required_text(r,'rule_key','/body/rules','^[a-z][a-z0-9_-]{0,63}$',64);
    if r->>'rule_key'=any(seen_keys) then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','수식 규칙 키가 중복됩니다.','/body/rules');
    end if;
    seen_keys:=array_append(seen_keys,r->>'rule_key');
    if r->'commission_model'<>'null'::jsonb then
      if jsonb_typeof(r->'commission_model')<>'string' then
        perform app.raise_ppl_error(
          'PPL_INVALID_TYPE','수수료 모델은 문자열 또는 null이어야 합니다.',
          '/body/rules/commission_model');
      end if;
      if r->>'commission_model' not in ('정률','반특','완특','직매입','반반특','정액') then
        perform app.raise_ppl_error('PPL_INVALID_ENUM','수수료 모델이 올바르지 않습니다.','/body/rules/commission_model');
      end if;
      if r->>'commission_model'=any(seen_models) then
        perform app.raise_ppl_error('PPL_DUPLICATE_KEY','수수료 모델 매핑이 중복됩니다.','/body/rules');
      end if;
      seen_models:=array_append(seen_models,r->>'commission_model');
    elsif '__NULL__'=any(seen_models) then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','미확정 수수료 규칙이 중복됩니다.','/body/rules');
    else seen_models:=array_append(seen_models,'__NULL__'); end if;
    if jsonb_typeof(r->'formula_kind')<>'string' or
       jsonb_typeof(r->'rounding_mode')<>'string' or
       jsonb_typeof(r->'rounding_point')<>'string' or
       jsonb_typeof(r->'threshold_basis')<>'string' or
       jsonb_typeof(r->'break_even_unit_rounding')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','수식 열거 필드는 문자열이어야 합니다.','/body/rules');
    end if;
    if r->>'formula_kind' not in
       ('linear_rate','per_settled_unit','direct_campaign_contribution') or
       r->>'rounding_mode' not in ('half_up','half_even','truncate') or
       r->>'rounding_point' not in ('per_line','final_only') or
       r->>'threshold_basis' not in ('pre_round','post_round') or
       r->>'break_even_unit_rounding' not in
         ('ceil','half_up','half_even','truncate','not_applicable') then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','수식 열거값이 올바르지 않습니다.','/body/rules');
    end if;
    if (r->>'formula_kind'='direct_campaign_contribution') <>
       (r->'commission_model'='null'::jsonb) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','직접 캠페인 규칙만 수수료 모델이 null이어야 합니다.',
        '/body/rules/commission_model');
    end if;
    perform app.ppl_required_text(r,'metric_code','/body/rules','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_required_text(r,'unit_code','/body/rules','^[a-z][a-z0-9_-]{0,31}$',32);
    perform app.ppl_integer(r,'scale','/body/rules',false,0,12);
    if app.ppl_integer(r,'final_money_scale','/body/rules',false,0,0)<>0 then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','최종 원화 스케일은 0입니다.','/body/rules/final_money_scale');
    end if;
    if r->>'formula_kind'='linear_rate' then
      perform app.ppl_decimal(r,'rate','/body/rules',false,12);
      if r->'contribution_per_unit'<>'null'::jsonb then
        perform app.raise_ppl_error('PPL_INVALID_TYPE','단위 기여값은 null이어야 합니다.','/body/rules/contribution_per_unit');
      end if;
    elsif r->>'formula_kind'='per_settled_unit' then
      perform app.ppl_decimal(r,'contribution_per_unit','/body/rules',false,12);
      if r->'rate'<>'null'::jsonb then
        perform app.raise_ppl_error('PPL_INVALID_TYPE','비율은 null이어야 합니다.','/body/rules/rate');
      end if;
    elsif r->'rate'<>'null'::jsonb or r->'contribution_per_unit'<>'null'::jsonb then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','직접 기여 규칙에는 숫자 매개변수가 없습니다.','/body/rules');
    end if;
  end loop;
  if b->>'scenario_mode'='direct_campaign_contribution' and
     (jsonb_array_length(b->'rules')<>1 or
      b->'rules'->0->>'formula_kind'<>'direct_campaign_contribution' or
      b->'rules'->0->'commission_model'<>'null'::jsonb) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '직접 캠페인 모드는 하나의 직접 기여 규칙만 허용합니다.',
      '/body/rules');
  elsif b->>'scenario_mode'='target_lines' and exists(
    select 1 from jsonb_array_elements(b->'rules') item
     where item->>'formula_kind'='direct_campaign_contribution' or
           item->'commission_model'='null'::jsonb) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '대상 행 모드는 수수료 모델별 규칙만 허용합니다.',
      '/body/rules');
  end if;
end $$;

create function biz.create_ppl_formula_version(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; v_id bigint; r jsonb;
        rule_id bigint; ids bigint[]:='{}'; digest_value text; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'create_ppl_formula_version');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then
    perform app.raise_ppl_error('PPL_STALE_HEAD','최신 ID는 null이어야 합니다.','/expected_head_id');
  end if;
  b:=p_command->'body'; perform decision._validate_formula_body(b);
  digest_value:=decision._formula_contract_digest(b);
  insert into decision.formula_versions(
    version_label,formula_doc_sha256,rule_set_sha256,target_metric_code,
    scenario_input_net_of_returns,package_allocation_mode,timing_basis,
    scenario_mode,counterfactual_method,scenario_input_scale,
    owner_ruling_ref,created_by)
  values(b->>'version_label',b->>'formula_doc_sha256',digest_value,
    b->>'target_metric_code',(b->>'scenario_input_net_of_returns')::boolean,
    b->>'package_allocation_mode',b->>'timing_basis',b->>'scenario_mode',
    b->>'counterfactual_method',(b->>'scenario_input_scale')::smallint,
    b->>'owner_ruling_ref',c.actor)
  returning id into v_id;
  for r in select value from jsonb_array_elements(b->'rules') order by value->>'rule_key' loop
    insert into decision.formula_commission_rules(
      formula_version_id,rule_key,commission_model,formula_kind,metric_code,
      unit_code,rate,contribution_per_unit,scale,rounding_mode,rounding_point,
      final_money_scale,threshold_basis,break_even_unit_rounding)
    values(v_id,r->>'rule_key',r->>'commission_model',r->>'formula_kind',
      r->>'metric_code',r->>'unit_code',case when r->'rate'='null'::jsonb then null else (r->>'rate')::numeric end,
      case when r->'contribution_per_unit'='null'::jsonb then null else (r->>'contribution_per_unit')::numeric end,
      (r->>'scale')::smallint,r->>'rounding_mode',r->>'rounding_point',
      (r->>'final_money_scale')::smallint,r->>'threshold_basis',r->>'break_even_unit_rounding')
    returning id into rule_id;
    ids:=array_append(ids,rule_id);
  end loop;
  result:=jsonb_build_object('formula_version_id',v_id,'version_label',b->>'version_label',
    'scenario_mode',b->>'scenario_mode',
    'counterfactual_method',b->>'counterfactual_method',
    'scenario_input_scale',(b->>'scenario_input_scale')::integer,
    'rule_set_sha256',digest_value,'formula_rule_ids',to_jsonb(ids));
  return app.ppl_finish_command(c,result,'[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function biz.approve_ppl_formula_version(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; v_id bigint; digest_value text;
        approval_id bigint; approval_count integer; result jsonb;
        failed_constraint text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'approve_ppl_formula_version');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array['formula_version_id','rule_set_sha256','approval_reason'],'/body');
  v_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  if c.expected_head_id is distinct from v_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','수식 버전 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  digest_value:=app.ppl_required_text(b,'rule_set_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'approval_reason','/body',null,500);
  if not exists(select 1 from decision.formula_versions where id=v_id and rule_set_sha256=digest_value) then
    perform app.raise_ppl_error('PPL_DIGEST_MISMATCH','수식 다이제스트가 일치하지 않습니다.','/body/rule_set_sha256');
  end if;
  insert into decision.formula_approvals(formula_version_id,rule_set_sha256,approved_by,approval_reason)
  values(v_id,digest_value,c.actor,b->>'approval_reason') returning id into approval_id;
  select count(*) into approval_count from decision.formula_approvals a
  join app.members m on m.user_id=a.approved_by and m.active and m.role='owner'
  where a.formula_version_id=v_id and a.rule_set_sha256=digest_value;
  result:=jsonb_build_object('formula_version_id',v_id,'formula_approval_id',approval_id,
    'rule_set_sha256',digest_value,'distinct_active_owner_approval_count',approval_count);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception when unique_violation then
  get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
  if failed_constraint='formula_approval_unique' then
    perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','같은 소유자의 수식 승인은 한 번만 기록할 수 있습니다.',
      '/body/formula_version_id');
  else
    perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  end if;
  end;
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function decision._validate_risk_body(b jsonb) returns void
language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r jsonb; expected integer:=1; v numeric;
begin
  perform app.ppl_assert_keys(b,array[
    'version_label','choice_set_budget_amount','monthly_budget_amount',
    'downside_limit_amount','experimental_budget_amount','risk_reserve_amount',
    'manual_buy_allowed','pilot_booking_allowed','business_timezone',
    'monthly_budget_basis','action_truth_table','owner_ruling_ref'],'/body');
  perform app.ppl_required_text(b,'version_label','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  foreach r in array array[b->'choice_set_budget_amount',b->'monthly_budget_amount',
      b->'downside_limit_amount',b->'experimental_budget_amount',b->'risk_reserve_amount'] loop
    if r<>'null'::jsonb and (jsonb_typeof(r)<>'string' or
       (r #>> '{}')!~'^(0|[1-9][0-9]*)$' or char_length(r #>> '{}')>18) then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','예산은 음이 아닌 원화 문자열이어야 합니다.','/body');
    end if;
  end loop;
  perform app.ppl_boolean(b,'manual_buy_allowed','/body',false);
  perform app.ppl_boolean(b,'pilot_booking_allowed','/body',false);
  perform app.ppl_required_text(b,'business_timezone','/body','^[A-Za-z_]+(/[A-Za-z0-9_+\-]+)*$',64);
  if not exists(select 1 from pg_timezone_names where name=b->>'business_timezone') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','IANA 시간대가 올바르지 않습니다.','/body/business_timezone');
  end if;
  if jsonb_typeof(b->'monthly_budget_basis')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','월 예산 기준은 문자열이어야 합니다.',
      '/body/monthly_budget_basis');
  end if;
  if b->>'monthly_budget_basis'<>'booked_at_calendar_month' then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','월 예산 기준이 올바르지 않습니다.','/body/monthly_budget_basis');
  end if;
  perform app.ppl_required_text(b,'owner_ruling_ref','/body',null,500);
  if jsonb_typeof(b->'action_truth_table')<>'array' or
     jsonb_array_length(b->'action_truth_table') not between 1 and 50 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','행동 규칙은 1~50개여야 합니다.','/body/action_truth_table');
  end if;
  for r in select value from jsonb_array_elements(b->'action_truth_table') loop
    perform app.ppl_assert_keys(r,array['precedence','condition_code','comparison',
      'threshold_source','action'],'/body/action_truth_table');
    if app.ppl_integer(r,'precedence','/body/action_truth_table',false,1,50)<>expected then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','행동 우선순위는 1부터 연속이어야 합니다.','/body/action_truth_table/precedence');
    end if;
    expected:=expected+1;
    perform app.ppl_required_text(r,'condition_code','/body/action_truth_table','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_nullable_text(r,'threshold_source','/body/action_truth_table','^[a-z][a-z0-9_-]{0,63}$',64);
    if r->>'condition_code' not in (
      'calculation_available','hard_constraint_failed','hard_constraint_unknown',
      'missing_critical_term','offer_expired','offer_withdrawn',
      'unsupported_objective','invalid_vat','invalid_scenario',
      'mixed_denominators','denominator_unavailable','choice_budget_exceeded',
      'monthly_budget_exceeded','experimental_budget_unavailable',
      'experimental_budget_exceeded','downside_cap_exceeded',
      'quote_above_ceiling','manual_buy_disabled','no_quote_curable_path',
      'all_in_cost','downside_loss','effective_downside_limit',
      'candidate_commitment','choice_spend','choice_budget','monthly_spend',
      'monthly_budget','experimental_spend','experimental_budget',
      'quoted_base_amount','scenario_based_quote_ceiling') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','닫힌 위험 조건 키가 아닙니다.',
        '/body/action_truth_table/condition_code');
    end if;
    if r->'threshold_source'<>'null'::jsonb and r->>'threshold_source' not in (
      'all_in_cost','downside_loss','effective_downside_limit',
      'candidate_commitment','choice_spend','choice_budget','monthly_spend',
      'monthly_budget','experimental_spend','experimental_budget',
      'quoted_base_amount','scenario_based_quote_ceiling') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','닫힌 위험 임계값 키가 아닙니다.',
        '/body/action_truth_table/threshold_source');
    end if;
    if jsonb_typeof(r->'comparison')<>'string' or
       jsonb_typeof(r->'action')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','행동 규칙 열거 필드는 문자열이어야 합니다.',
        '/body/action_truth_table');
    end if;
    if r->>'comparison' not in ('lt','lte','eq','gte','gt','is_true','is_false','is_null','is_not_null') or
       r->>'action' not in ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO') then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','행동 규칙 열거값이 올바르지 않습니다.','/body/action_truth_table');
    end if;
    if (r->>'comparison' in ('lt','lte','eq','gte','gt')) <>
       (r->'threshold_source'<>'null'::jsonb) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','숫자 비교에만 임계값 키가 필요합니다.',
        '/body/action_truth_table/threshold_source');
    end if;
  end loop;
end $$;

create function biz.create_ppl_risk_policy(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; policy_id bigint; digest_value text;
        rule jsonb; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'create_ppl_risk_policy');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then perform app.raise_ppl_error(
    'PPL_STALE_HEAD','최신 ID는 null이어야 합니다.','/expected_head_id'); end if;
  b:=p_command->'body'; perform decision._validate_risk_body(b);
  digest_value:=decision._risk_policy_digest(b);
  insert into decision.risk_policies(version_label,choice_set_budget_amount,
    monthly_budget_amount,downside_limit_amount,experimental_budget_amount,
    risk_reserve_amount,manual_buy_allowed,pilot_booking_allowed,business_timezone,
    monthly_budget_basis,action_truth_table,policy_sha256,owner_ruling_ref,created_by)
  values(b->>'version_label',(b->>'choice_set_budget_amount')::numeric,
    (b->>'monthly_budget_amount')::numeric,(b->>'downside_limit_amount')::numeric,
    (b->>'experimental_budget_amount')::numeric,(b->>'risk_reserve_amount')::numeric,
    (b->>'manual_buy_allowed')::boolean,(b->>'pilot_booking_allowed')::boolean,
    b->>'business_timezone',b->>'monthly_budget_basis',
    (select jsonb_agg(value order by (value->>'precedence')::integer)
       from jsonb_array_elements(b->'action_truth_table')),digest_value,
    b->>'owner_ruling_ref',c.actor) returning id into policy_id;
  for rule in select value from jsonb_array_elements(b->'action_truth_table')
              order by (value->>'precedence')::integer loop
    insert into decision.risk_action_rules(risk_policy_id,precedence,condition_code,
      comparison,threshold_source,action)
    values(policy_id,(rule->>'precedence')::smallint,rule->>'condition_code',
      rule->>'comparison',rule->>'threshold_source',rule->>'action');
  end loop;
  result:=jsonb_build_object('risk_policy_id',policy_id,'version_label',b->>'version_label',
    'policy_sha256',digest_value);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function biz.approve_ppl_risk_policy(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; policy_id bigint; digest_value text;
        approval_id bigint; approval_count integer; result jsonb;
        failed_constraint text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'approve_ppl_risk_policy');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body'; perform app.ppl_assert_keys(b,
    array['risk_policy_id','policy_sha256','approval_reason'],'/body');
  policy_id:=app.ppl_int64(b,'risk_policy_id','/body',false);
  if c.expected_head_id is distinct from policy_id then perform app.raise_ppl_error(
    'PPL_STALE_HEAD','위험 정책 ID가 일치하지 않습니다.','/expected_head_id'); end if;
  digest_value:=app.ppl_required_text(b,'policy_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'approval_reason','/body',null,500);
  if not exists(select 1 from decision.risk_policies where id=policy_id and policy_sha256=digest_value) then
    perform app.raise_ppl_error('PPL_DIGEST_MISMATCH','정책 다이제스트가 일치하지 않습니다.','/body/policy_sha256');
  end if;
  insert into decision.risk_policy_approvals(risk_policy_id,policy_sha256,approved_by,approval_reason)
  values(policy_id,digest_value,c.actor,b->>'approval_reason') returning id into approval_id;
  select count(*) into approval_count from decision.risk_policy_approvals a
  join app.members m on m.user_id=a.approved_by and m.active and m.role='owner'
  where a.risk_policy_id=policy_id and a.policy_sha256=digest_value;
  result:=jsonb_build_object('risk_policy_id',policy_id,'risk_policy_approval_id',approval_id,
    'policy_sha256',digest_value,'distinct_active_owner_approval_count',approval_count);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception when unique_violation then
  get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
  if failed_constraint='risk_approval_unique' then
    perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','같은 소유자의 위험 정책 승인은 한 번만 기록할 수 있습니다.',
      '/body/risk_policy_id');
  else
    perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  end if;
  end;
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function biz.activate_ppl_policy_pair(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; formula_id bigint; policy_id bigint;
        formula_hash text; policy_hash text; current_id bigint; event_id bigint;
        formula_approval_count integer; risk_approval_count integer;
        stamp timestamptz; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'activate_ppl_policy_pair');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body'; perform app.ppl_assert_keys(b,array[
    'formula_version_id','risk_policy_id','formula_rule_set_sha256',
    'risk_policy_sha256','activation_reason'],'/body');
  formula_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  policy_id:=app.ppl_int64(b,'risk_policy_id','/body',false);
  formula_hash:=app.ppl_required_text(b,'formula_rule_set_sha256','/body','^[0-9a-f]{64}$',64);
  policy_hash:=app.ppl_required_text(b,'risk_policy_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'activation_reason','/body',null,500);
  perform pg_advisory_xact_lock(hashtextextended('decision.policy_pair_activation',0));
  select a.id into current_id from decision.policy_pair_activation_events a
   where not exists(select 1 from decision.policy_pair_activation_events s where s.supersedes_id=a.id)
   order by a.activated_at desc,a.id desc limit 1 for update;
  if c.expected_head_id is distinct from current_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','정책 활성화 최신 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  perform 1 from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula_id
     and a.rule_set_sha256=formula_hash
     and m.active and m.role='owner'
   order by a.approved_by,a.id for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=policy_id
     and a.policy_sha256=policy_hash
     and m.active and m.role='owner'
   order by a.approved_by,a.id for share of a,m;
  select count(distinct a.approved_by) into formula_approval_count
    from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula_id
     and a.rule_set_sha256=formula_hash
     and m.active and m.role='owner';
  select count(distinct a.approved_by) into risk_approval_count
    from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=policy_id
     and a.policy_sha256=policy_hash
     and m.active and m.role='owner';
  if formula_approval_count<>2 or risk_approval_count<>2 or
     not exists(select 1 from decision.formula_versions where id=formula_id and rule_set_sha256=formula_hash) or
     not exists(select 1 from decision.risk_policies where id=policy_id and policy_sha256=policy_hash) then
    perform app.raise_ppl_error('PPL_POLICY_INACTIVE','두 명의 현재 소유자 승인이 필요합니다.','/body');
  end if;
  insert into decision.policy_pair_activation_events(supersedes_id,formula_version_id,
    risk_policy_id,formula_rule_set_sha256,risk_policy_sha256,activation_reason,activated_by)
  values(current_id,formula_id,policy_id,formula_hash,policy_hash,b->>'activation_reason',c.actor)
  returning id,activated_at into event_id,stamp;
  result:=jsonb_build_object('policy_activation_id',event_id,
    'supersedes_activation_id',current_id,'formula_version_id',formula_id,
    'risk_policy_id',policy_id,'activated_at',to_char(stamp at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'));
  return app.ppl_finish_command(c,result,'[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function biz.record_ppl_initial_format_ruling(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; ruling_id bigint;
        approval_count integer; result jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'record_ppl_initial_format_ruling');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','초기 형식 결정에는 최신 ID가 없어야 합니다.',
      '/expected_head_id');
  end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(
    b,array['format_status','ruling_sha256','ruling_ref'],'/body');
  if jsonb_typeof(b->'format_status')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','초기 형식 상태는 문자열이어야 합니다.',
      '/body/format_status');
  end if;
  if b->>'format_status' not in ('manual_only','manual_csv_xlsx') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','초기 형식 상태가 올바르지 않습니다.',
      '/body/format_status');
  end if;
  perform app.ppl_required_text(
    b,'ruling_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'ruling_ref','/body',null,500);
  perform pg_advisory_xact_lock(
    hashtextextended('decision.initial_format_ruling',0));
  insert into decision.initial_format_rulings(
    format_status,ruling_sha256,ruling_ref,approved_by)
  values(b->>'format_status',b->>'ruling_sha256',b->>'ruling_ref',c.actor)
  returning id into ruling_id;
  select count(distinct r.approved_by) into approval_count
    from decision.initial_format_rulings r
    join app.members m on m.user_id=r.approved_by
   where r.format_status=b->>'format_status'
     and r.ruling_sha256=b->>'ruling_sha256'
     and r.ruling_ref=b->>'ruling_ref'
     and m.active and m.role='owner';
  result:=jsonb_build_object(
    'initial_format_ruling_id',ruling_id,
    'format_status',b->>'format_status',
    'ruling_sha256',b->>'ruling_sha256',
    'distinct_active_owner_approval_count',approval_count);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception when unique_violation then
  get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
  if failed_constraint='initial_format_one_vote_per_owner' then
    perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','각 소유자는 초기 형식 결정을 한 번만 기록할 수 있습니다.',
      '/body/format_status');
  else
    perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  end if;
  end;
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke all on function
  decision._formula_contract_digest(jsonb),decision._risk_policy_digest(jsonb),
  decision._validate_formula_body(jsonb),decision._validate_risk_body(jsonb)
from public,anon,authenticated;
revoke all on function biz.create_ppl_formula_version(jsonb),
  biz.approve_ppl_formula_version(jsonb),biz.create_ppl_risk_policy(jsonb),
  biz.approve_ppl_risk_policy(jsonb),biz.activate_ppl_policy_pair(jsonb),
  biz.record_ppl_initial_format_ruling(jsonb)
from public,anon,authenticated;
grant execute on function biz.create_ppl_formula_version(jsonb),
  biz.approve_ppl_formula_version(jsonb),biz.create_ppl_risk_policy(jsonb),
  biz.approve_ppl_risk_policy(jsonb),biz.activate_ppl_policy_pair(jsonb),
  biz.record_ppl_initial_format_ruling(jsonb)
to authenticated;
```

The current-active helper lands in migration 005 before scenario recording, so
the write path and later read RPCs share the same approval/revocation rule:

```sql
create function decision._active_ppl_policy()
returns setof decision.policy_pair_activation_events
language sql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
  select a.* from decision.policy_pair_activation_events a
  where not exists(select 1 from decision.policy_pair_activation_events s
                   where s.supersedes_id=a.id)
    and (select count(distinct x.approved_by)
           from decision.formula_approvals x join app.members m
             on m.user_id=x.approved_by and m.active and m.role='owner'
          where x.formula_version_id=a.formula_version_id
            and x.rule_set_sha256=a.formula_rule_set_sha256)=2
    and (select count(distinct x.approved_by)
           from decision.risk_policy_approvals x join app.members m
             on m.user_id=x.approved_by and m.active and m.role='owner'
          where x.risk_policy_id=a.risk_policy_id
            and x.policy_sha256=a.risk_policy_sha256)=2
  order by a.activated_at desc,a.id desc limit 1
$$;
revoke all on function decision._active_ppl_policy()
  from public,anon,authenticated;
```

### Literal scenario infrastructure bound to the active formula version

The permitted scenario mode, counterfactual method, and input scale are required
owner-supplied fields on every immutable formula version. The body below reads
all three from the active version and validates the command against those stored
values. It contains no policy-code seam and no server default.

```sql
create function decision._record_ppl_manual_scenarios(
  b jsonb,p_expected_offer_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare choice_revision_id bigint; offer_revision_id bigint; formula_id bigint;
        mode text; offer_choice_id bigint; choice_id bigint; current_offer bigint;
        current_choice bigint; active_formula bigint; active_activation bigint;
        scenario_id bigint;
        active_scenario_mode text; active_counterfactual_method text;
        active_scenario_input_scale integer;
        baseline jsonb; value_row jsonb; baseline_id bigint; value_id bigint;
        baseline_map jsonb:='{}'::jsonb; baseline_ids jsonb:='[]'::jsonb;
        value_ids jsonb:='[]'::jsonb; matrix jsonb:='{}'::jsonb;
        target_id bigint; rule_id bigint; scale_value integer;
        target_model text; target_count integer; baseline_count integer;
begin
  perform app.ppl_reference_snapshot_lock();
  perform app.ppl_assert_keys(b,array[
    'choice_set_revision_id','offer_revision_id','formula_version_id',
    'scenario_mode','uncertainty_rationale','baselines','values',
    'confirmation_reason'],'/body');
  choice_revision_id:=app.ppl_int64(b,'choice_set_revision_id','/body',false);
  offer_revision_id:=app.ppl_int64(b,'offer_revision_id','/body',false);
  formula_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  if jsonb_typeof(b->'scenario_mode')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','시나리오 모드는 문자열이어야 합니다.',
      '/body/scenario_mode');
  end if;
  mode:=b->>'scenario_mode';
  if mode not in ('target_lines','direct_campaign_contribution') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','시나리오 모드가 올바르지 않습니다.','/body/scenario_mode');
  end if;
  perform app.ppl_required_text(b,'uncertainty_rationale','/body',null,1000);
  perform app.ppl_required_text(b,'confirmation_reason','/body',null,500);
  if jsonb_typeof(b->'baselines')<>'array' or
     jsonb_array_length(b->'baselines') not between 1 and 20 or
     jsonb_typeof(b->'values')<>'array' or
     jsonb_array_length(b->'values') not between 3 and 60 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','시나리오 배열 크기가 올바르지 않습니다.','/body');
  end if;

  select o.choice_set_id into offer_choice_id
    from biz.ppl_offer_revisions r join biz.ppl_offer_options o on o.id=r.option_id
   where r.id=offer_revision_id;
  select r.choice_set_id into choice_id from biz.ppl_choice_set_revisions r
   where r.id=choice_revision_id;
  select h.id into current_offer from biz.ppl_offer_heads h
   where h.id=offer_revision_id;
  select h.id into current_choice from biz.ppl_choice_set_heads h
   where h.id=choice_revision_id;
  if offer_choice_id is null or offer_choice_id is distinct from choice_id or
     current_offer is distinct from offer_revision_id or
     current_choice is distinct from choice_revision_id or
     p_expected_offer_head_id is distinct from offer_revision_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','현재 선택/제안 개정과 일치하지 않습니다.','/body/offer_revision_id');
  end if;
  perform 1 from biz.ppl_choice_sets where id=choice_id for update;
  perform 1 from biz.ppl_offer_options o
    join biz.ppl_offer_revisions r on r.option_id=o.id
   where r.id=offer_revision_id for update of o;
  select a.id,a.formula_version_id,f.scenario_mode,f.counterfactual_method,
         f.scenario_input_scale
    into active_activation,active_formula,active_scenario_mode,
         active_counterfactual_method,
         active_scenario_input_scale
    from decision._active_ppl_policy() a
   join decision.formula_versions f on f.id=a.formula_version_id
   limit 1;
  perform 1 from decision.policy_pair_activation_events
   where id=active_activation for update;
  perform 1 from decision.formula_approvals a
    join decision.policy_pair_activation_events x
      on x.formula_version_id=a.formula_version_id and x.id=active_activation
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=active_formula
     and a.rule_set_sha256=x.formula_rule_set_sha256
     and m.active and m.role='owner'
   for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join decision.policy_pair_activation_events x
      on x.risk_policy_id=a.risk_policy_id and x.id=active_activation
    join app.members m on m.user_id=a.approved_by
   where a.policy_sha256=x.risk_policy_sha256
     and m.active and m.role='owner' for share of a,m;
  if (select count(distinct a.approved_by)
        from decision.formula_approvals a
        join decision.policy_pair_activation_events x
          on x.formula_version_id=a.formula_version_id and x.id=active_activation
        join app.members m on m.user_id=a.approved_by
       where a.formula_version_id=active_formula
         and a.rule_set_sha256=x.formula_rule_set_sha256
         and m.active and m.role='owner')<>2 or
     (select count(distinct a.approved_by)
        from decision.risk_policy_approvals a
        join decision.policy_pair_activation_events x
          on x.risk_policy_id=a.risk_policy_id and x.id=active_activation
        join app.members m on m.user_id=a.approved_by
       where a.policy_sha256=x.risk_policy_sha256
         and m.active and m.role='owner')<>2 then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','현재 소유자 두 명의 승인이 유지되지 않습니다.',
      '/body/formula_version_id');
  end if;
  if active_formula is null or active_formula<>formula_id then
    perform app.raise_ppl_error('PPL_POLICY_INACTIVE','활성 수식 버전이 아닙니다.','/body/formula_version_id');
  end if;
  if mode<>active_scenario_mode then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO','활성 수식의 시나리오 모드와 일치하지 않습니다.',
      '/body/scenario_mode');
  end if;
  if mode='target_lines' and (
       not exists(select 1 from biz.ppl_choice_set_targets t
                   where t.choice_set_revision_id=choice_revision_id) or
       exists(select 1 from biz.ppl_choice_set_targets t
               where t.choice_set_revision_id=choice_revision_id
                 and (t.weight is null or t.weight<=0)) or
       (select sum(t.weight) from biz.ppl_choice_set_targets t
         where t.choice_set_revision_id=choice_revision_id)<>1
     ) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '대상별 시나리오에는 합계가 1인 양수 가중치가 모두 필요합니다.',
      '/body/choice_set_revision_id');
  elsif mode='direct_campaign_contribution' and exists(
    select 1 from biz.ppl_choice_set_targets t
     where t.choice_set_revision_id=choice_revision_id and t.weight is not null
  ) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '직접 캠페인 시나리오에는 대상 가중치를 둘 수 없습니다.',
      '/body/choice_set_revision_id');
  end if;

  insert into decision.manual_scenario_sets(choice_set_revision_id,
    offer_revision_id,formula_version_id,scenario_mode,uncertainty_rationale,
    confirmation_reason,created_by)
  values(choice_revision_id,offer_revision_id,formula_id,mode,
    b->>'uncertainty_rationale',b->>'confirmation_reason',p_actor)
  returning id into scenario_id;

  for baseline in select value from jsonb_array_elements(b->'baselines')
                  order by value->>'client_ref' loop
    perform app.ppl_assert_keys(baseline,array[
      'client_ref','target_id','formula_rule_id','counterfactual_method',
      'metric_code','unit_code','source_ref','assumption_rationale'],
      '/body/baselines');
    perform app.ppl_required_text(baseline,'client_ref','/body/baselines','^[a-z][a-z0-9_-]{0,63}$',64);
    if baseline_map ? (baseline->>'client_ref') then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','기준선 키가 중복됩니다.','/body/baselines/client_ref');
    end if;
    if jsonb_typeof(baseline->'counterfactual_method')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','기준선 방법은 문자열이어야 합니다.',
        '/body/baselines/counterfactual_method');
    end if;
    if baseline->>'counterfactual_method'<>active_counterfactual_method then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','승인된 기준선 방법이 아닙니다.','/body/baselines/counterfactual_method');
    end if;
    perform app.ppl_required_text(baseline,'metric_code','/body/baselines','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_required_text(baseline,'unit_code','/body/baselines','^[a-z][a-z0-9_-]{0,31}$',32);
    perform app.ppl_required_text(baseline,'source_ref','/body/baselines',null,500);
    perform app.ppl_required_text(baseline,'assumption_rationale','/body/baselines',null,500);
    target_id:=app.ppl_int64(baseline,'target_id','/body/baselines',true);
    rule_id:=app.ppl_int64(baseline,'formula_rule_id','/body/baselines',true);
    if (mode='target_lines' and (target_id is null or rule_id is null)) or
       (mode='direct_campaign_contribution' and (target_id is not null or rule_id is not null)) then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','시나리오 기준선 단위가 올바르지 않습니다.','/body/baselines');
    end if;
    if target_id is not null and not exists(
      select 1 from biz.ppl_choice_set_targets t
       where t.id=target_id and t.choice_set_revision_id=choice_revision_id) then
      perform app.raise_ppl_error('PPL_SCOPE_MISMATCH','대상이 선택 개정에 속하지 않습니다.','/body/baselines/target_id');
    end if;
    if target_id is not null then
      select coalesce(t.commission_model_assumption,s.commission_model)
        into target_model
        from biz.ppl_choice_set_targets t
        left join biz.broadcast_slots s on s.id=t.slot_id
       where t.id=target_id and t.choice_set_revision_id=choice_revision_id;
      if target_model is null then
        perform app.raise_ppl_error(
          'PPL_MISSING_INFO','대상의 수수료 모델이 확인되지 않았습니다.',
          '/body/baselines/target_id');
      end if;
      if not exists(
        select 1 from decision.formula_commission_rules r
         where r.id=rule_id and r.formula_version_id=formula_id
           and r.commission_model=target_model
           and r.metric_code=baseline->>'metric_code'
           and r.unit_code=baseline->>'unit_code') then
        perform app.raise_ppl_error(
          'PPL_SCOPE_MISMATCH','대상 수수료 모델과 수식 규칙이 일치하지 않습니다.',
          '/body/baselines/formula_rule_id');
      end if;
    elsif not exists(
      select 1 from decision.formula_commission_rules r
       where r.formula_version_id=formula_id and r.commission_model is null
         and r.formula_kind='direct_campaign_contribution'
         and r.metric_code=baseline->>'metric_code'
         and r.unit_code=baseline->>'unit_code') then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','직접 캠페인 기준선 단위가 수식 규칙과 일치하지 않습니다.',
        '/body/baselines');
    end if;
    insert into decision.manual_scenario_baselines(scenario_set_id,client_ref,
      target_id,formula_rule_id,counterfactual_method,metric_code,unit_code,
      source_ref,assumption_rationale)
    values(scenario_id,baseline->>'client_ref',target_id,rule_id,
      baseline->>'counterfactual_method',baseline->>'metric_code',
      baseline->>'unit_code',baseline->>'source_ref',baseline->>'assumption_rationale')
    returning id into baseline_id;
    baseline_map:=baseline_map||jsonb_build_object(baseline->>'client_ref',baseline_id);
    baseline_ids:=baseline_ids||jsonb_build_array(jsonb_build_object(
      'client_ref',baseline->>'client_ref','baseline_id',baseline_id));
  end loop;

  select count(*) into baseline_count
    from decision.manual_scenario_baselines
   where scenario_set_id=scenario_id;
  if mode='target_lines' then
    select count(*) into target_count from biz.ppl_choice_set_targets
     where choice_set_revision_id=choice_revision_id;
    if baseline_count<>target_count or exists(
      select 1 from biz.ppl_choice_set_targets t
       where t.choice_set_revision_id=choice_revision_id
         and not exists(
           select 1 from decision.manual_scenario_baselines x
            where x.scenario_set_id=scenario_id and x.target_id=t.id)) then
      perform app.raise_ppl_error(
        'PPL_INVALID_SCENARIO','모든 대상에는 정확히 하나의 기준선이 필요합니다.',
        '/body/baselines');
    end if;
  elsif baseline_count<>1 then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO','직접 캠페인 모드에는 기준선이 정확히 하나여야 합니다.',
      '/body/baselines');
  end if;

  for value_row in select value from jsonb_array_elements(b->'values')
    order by case value->>'scenario' when 'downside' then 1 when 'base' then 2 else 3 end,
             value->>'baseline_client_ref' loop
    perform app.ppl_assert_keys(value_row,array['baseline_client_ref','scenario','value'],'/body/values');
    perform app.ppl_required_text(
      value_row,'baseline_client_ref','/body/values',
      '^[a-z][a-z0-9_-]{0,63}$',64);
    if jsonb_typeof(value_row->'scenario')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','시나리오 값 종류는 문자열이어야 합니다.',
        '/body/values/scenario');
    end if;
    if not (baseline_map ? (value_row->>'baseline_client_ref')) then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','시나리오 값의 기준선이 현재 명령에 없습니다.',
        '/body/values/baseline_client_ref');
    end if;
    if value_row->>'scenario' not in ('downside','base','upside') then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','시나리오 값 종류가 올바르지 않습니다.','/body/values/scenario');
    end if;
    if matrix ? ((value_row->>'baseline_client_ref')||':'||(value_row->>'scenario')) then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','시나리오 값이 중복됩니다.','/body/values');
    end if;
    perform app.ppl_decimal(value_row,'value','/body/values',false,
      active_scenario_input_scale);
    baseline_id:=(baseline_map->>(value_row->>'baseline_client_ref'))::bigint;
    insert into decision.manual_scenario_values(baseline_id,scenario,value)
    values(baseline_id,value_row->>'scenario',(value_row->>'value')::numeric)
    returning id into value_id;
    value_ids:=value_ids||jsonb_build_array(value_id);
    matrix:=matrix||jsonb_build_object(
      (value_row->>'baseline_client_ref')||':'||(value_row->>'scenario'),
      value_row->>'value');
  end loop;
  if exists(select 1 from jsonb_object_keys(baseline_map) ref where
      not (matrix ? (ref||':downside') and matrix ? (ref||':base') and matrix ? (ref||':upside')) or
      (matrix->>(ref||':downside'))::numeric>(matrix->>(ref||':base'))::numeric or
      (matrix->>(ref||':base'))::numeric>(matrix->>(ref||':upside'))::numeric) then
    perform app.raise_ppl_error('PPL_INVALID_SCENARIO','각 기준선은 하방 ≤ 기준 ≤ 상방이어야 합니다.','/body/values');
  end if;
  return jsonb_build_object('scenario_set_id',scenario_id,
    'choice_set_revision_id',choice_revision_id,'offer_revision_id',offer_revision_id,
    'formula_version_id',formula_id,'scenario_mode',mode,
    'baseline_ids',baseline_ids,'scenario_value_ids',value_ids);
end $$;

create function biz.record_ppl_manual_scenarios(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; offer_id bigint; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'record_ppl_manual_scenarios');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array[
    'choice_set_revision_id','offer_revision_id','formula_version_id',
    'scenario_mode','uncertainty_rationale','baselines','values',
    'confirmation_reason'],'/body');
  offer_id:=app.ppl_int64(b,'offer_revision_id','/body',false);
  if c.expected_head_id is distinct from offer_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','제안 개정 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  result:=decision._record_ppl_manual_scenarios(b,c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke all on function decision._record_ppl_manual_scenarios(jsonb,bigint,uuid)
  from public,anon,authenticated;
revoke all on function biz.record_ppl_manual_scenarios(jsonb)
  from public,anon,authenticated;
grant execute on function biz.record_ppl_manual_scenarios(jsonb) to authenticated;
```

## Task 3A — Step 3: Freeze table-specific as-of selectors

- [ ] Append the exact indexes and selectors below. The stable identity argument
  is explicit for every revision table; no current-head view participates.
  `booking_spend_as_of` is deliberately absent from migration 005 because its
  source table is created in migration 006; its literal body appears immediately
  after the booking indexes in Step 4.

```sql
create index vendor_revision_as_of_idx
  on biz.vendor_revisions(vendor_id,created_at desc,id desc);
create index choice_revision_as_of_idx
  on biz.ppl_choice_set_revisions(choice_set_id,created_at desc,id desc);
create index offer_revision_as_of_idx
  on biz.ppl_offer_revisions(option_id,created_at desc,id desc);
create index scenario_set_as_of_idx
  on decision.manual_scenario_sets(
    offer_revision_id,formula_version_id,created_at desc,id desc);
create index policy_activation_as_of_idx
  on decision.policy_pair_activation_events(activated_at desc,id desc);

create function decision.vendor_revision_as_of(
  p_vendor_id bigint,p_cutoff timestamptz
) returns setof biz.vendor_revisions
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select r.*
  from biz.vendor_revisions r
  where r.vendor_id=p_vendor_id
    and r.created_at<=p_cutoff
    and not exists (
      select 1 from biz.vendor_revisions s
      where s.supersedes_id=r.id and s.created_at<=p_cutoff)
  order by r.created_at desc,r.id desc
  limit 1
$$;

create function decision.choice_revision_as_of(
  p_choice_set_id bigint,p_cutoff timestamptz
) returns setof biz.ppl_choice_set_revisions
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select r.*
  from biz.ppl_choice_set_revisions r
  where r.choice_set_id=p_choice_set_id
    and r.created_at<=p_cutoff
    and not exists (
      select 1 from biz.ppl_choice_set_revisions s
      where s.supersedes_id=r.id and s.created_at<=p_cutoff)
  order by r.created_at desc,r.id desc
  limit 1
$$;

create function decision.offer_revision_as_of(
  p_option_id bigint,p_cutoff timestamptz
) returns setof biz.ppl_offer_revisions
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select r.*
  from biz.ppl_offer_revisions r
  where r.option_id=p_option_id
    and r.created_at<=p_cutoff
    and not exists (
      select 1 from biz.ppl_offer_revisions s
      where s.supersedes_id=r.id and s.created_at<=p_cutoff)
  order by r.created_at desc,r.id desc
  limit 1
$$;

create function decision.scenario_set_as_of(
  p_offer_revision_id bigint,p_formula_version_id bigint,
  p_cutoff timestamptz
) returns setof decision.manual_scenario_sets
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select s.*
  from decision.manual_scenario_sets s
  where s.offer_revision_id=p_offer_revision_id
    and s.formula_version_id=p_formula_version_id
    and s.created_at<=p_cutoff
  order by s.created_at desc,s.id desc
  limit 1
$$;

create function decision.policy_activation_as_of(p_cutoff timestamptz)
returns setof decision.policy_pair_activation_events
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select a.*
  from decision.policy_pair_activation_events a
  where a.activated_at<=p_cutoff
    and not exists (
      select 1 from decision.policy_pair_activation_events s
      where s.supersedes_id=a.id and s.activated_at<=p_cutoff)
  order by a.activated_at desc,a.id desc
  limit 1
$$;

create function decision.approved_policy_activation_as_of(p_cutoff timestamptz)
returns setof decision.policy_pair_activation_events
language sql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
  select a.*
  from decision.policy_activation_as_of(p_cutoff) a
  where (select count(distinct x.approved_by)
           from decision.formula_approvals x
           join app.members m
             on m.user_id=x.approved_by and m.active and m.role='owner'
          where x.formula_version_id=a.formula_version_id
            and x.rule_set_sha256=a.formula_rule_set_sha256)=2
    and (select count(distinct x.approved_by)
           from decision.risk_policy_approvals x
           join app.members m
             on m.user_id=x.approved_by and m.active and m.role='owner'
          where x.risk_policy_id=a.risk_policy_id
            and x.policy_sha256=a.risk_policy_sha256)=2
  order by a.activated_at desc,a.id desc
  limit 1
$$;

revoke all on function
  decision.vendor_revision_as_of(bigint,timestamptz),
  decision.choice_revision_as_of(bigint,timestamptz),
  decision.offer_revision_as_of(bigint,timestamptz),
  decision.scenario_set_as_of(bigint,bigint,timestamptz),
  decision.policy_activation_as_of(timestamptz),
  decision.approved_policy_activation_as_of(timestamptz)
from public,anon,authenticated;
```

## Task 3A — Step 4: Create the exact sealed snapshot contract

Migration 006 starts with this literal DDL. These columns are independent of the
owner-selected formula/risk values and therefore MUST land byte-for-byte before
the fixed closed-row interpreter and sealed writer:

```sql
create function decision.sorted_unique_text_array(p_values text[]) returns text[]
language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select coalesce(array_agg(v order by v),'{}'::text[])
  from (select distinct unnest(p_values) v) q
$$;
revoke all on function decision.sorted_unique_text_array(text[])
  from public,anon,authenticated;

alter table trust.evidence drop constraint evidence_kind_check;
alter table trust.evidence add constraint evidence_kind_check check (kind in (
  'import_root','merge_checklist','import_report','reconciliation_report',
  'ppl_offer_evaluation'
));

-- The legacy trigger resolved pgcrypto through its caller's search_path.
-- Every definer caller, including sealing, must instead execute a fixed,
-- fully-qualified hash implementation.
create or replace function trust.evidence_chain() returns trigger
language plpgsql
set search_path=trust,pg_catalog,pg_temp as $$
declare prev text;
begin
  select e.chain_hash into prev
    from trust.evidence e order by e.id desc limit 1;
  new.content_sha256:=encode(
    public.digest(new.payload::text,'sha256'),'hex');
  new.prev_hash:=prev;
  new.chain_hash:=encode(public.digest(
    coalesce(prev,'')||new.content_sha256,'sha256'),'hex');
  return new;
end $$;
revoke all on function trust.evidence_chain()
  from public,anon,authenticated;

create table decision.evaluation_batches (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null,
  choice_set_revision_id bigint not null,
  formula_version_id bigint not null,
  risk_policy_id bigint not null,
  policy_activation_id bigint not null,
  decision_cutoff_at timestamptz not null,
  evidence_mode text not null default 'manual_scenarios',
  contract_version text not null default 'ppl-offer-api-v1',
  snapshot_hash_contract text not null default 'pg-jsonb-text-v1',
  input_snapshot jsonb not null,
  snapshot_sha256 text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint evaluation_batch_choice_fk foreign key(choice_set_id)
    references biz.ppl_choice_sets(id) on delete restrict,
  constraint evaluation_batch_choice_revision_fk
    foreign key(choice_set_revision_id)
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  constraint evaluation_batch_formula_fk foreign key(formula_version_id)
    references decision.formula_versions(id) on delete restrict,
  constraint evaluation_batch_risk_fk foreign key(risk_policy_id)
    references decision.risk_policies(id) on delete restrict,
  constraint evaluation_batch_activation_fk foreign key(policy_activation_id)
    references decision.policy_pair_activation_events(id) on delete restrict,
  constraint evaluation_batch_evidence_mode_check
    check(evidence_mode='manual_scenarios'),
  constraint evaluation_batch_contract_check
    check(contract_version='ppl-offer-api-v1'),
  constraint evaluation_batch_hash_contract_check
    check(snapshot_hash_contract='pg-jsonb-text-v1'),
  constraint evaluation_batch_snapshot_object_check
    check(jsonb_typeof(input_snapshot)='object'),
  constraint evaluation_batch_snapshot_hash_check
    check(snapshot_sha256~'^[0-9a-f]{64}$')
);
create index evaluation_batch_choice_created_idx
  on decision.evaluation_batches(choice_set_id,created_at desc,id desc);
create index evaluation_batch_revision_idx
  on decision.evaluation_batches(choice_set_revision_id,id);

create table decision.offer_evaluations (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null,
  option_id bigint not null,
  offer_revision_id bigint not null,
  scenario_set_id bigint,
  quoted_base_amount numeric(30,12),
  nonrecoverable_vat_amount numeric(30,12),
  agency_fee numeric(30,12),
  production_cost numeric(30,12),
  other_cost numeric(30,12),
  all_in_cost numeric(30,12),
  downside_contribution numeric(30,12),
  base_contribution numeric(30,12),
  upside_contribution numeric(30,12),
  downside_profit numeric(30,12),
  base_profit numeric(30,12),
  upside_profit numeric(30,12),
  downside_loss numeric(30,12),
  policy_downside_loss numeric(30,12),
  required_contribution_to_break_even numeric(30,12),
  break_even_incremental_settled_sales numeric(30,12),
  break_even_incremental_settled_units numeric(30,12),
  scenario_based_quote_ceiling numeric(30,12),
  policy_scenario_based_quote_ceiling numeric(30,12),
  manual_policy_action text not null,
  reason_codes text[] not null default '{}'::text[],
  missing_fields jsonb not null default '[]'::jsonb,
  probability_of_profit numeric(30,12),
  quantile_low numeric(30,12),
  quantile_high numeric(30,12),
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint offer_evaluation_batch_fk foreign key(evaluation_batch_id)
    references decision.evaluation_batches(id) on delete restrict,
  constraint offer_evaluation_option_fk foreign key(option_id)
    references biz.ppl_offer_options(id) on delete restrict,
  constraint offer_evaluation_offer_revision_fk foreign key(offer_revision_id)
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint offer_evaluation_scenario_fk foreign key(scenario_set_id)
    references decision.manual_scenario_sets(id) on delete restrict,
  constraint offer_evaluation_batch_option_unique
    unique(evaluation_batch_id,option_id),
  constraint offer_evaluation_cost_nonnegative_check check(
    all_in_cost is null or all_in_cost>=0),
  constraint offer_evaluation_policy_loss_nonnegative_check check(
    policy_downside_loss is null or policy_downside_loss>=0),
  constraint offer_evaluation_action_check check(manual_policy_action in
    ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO')),
  constraint offer_evaluation_reason_sorted_check check(
    reason_codes=decision.sorted_unique_text_array(reason_codes)),
  constraint offer_evaluation_missing_array_check
    check(jsonb_typeof(missing_fields)='array'),
  constraint offer_evaluation_missing_scenario_check check(
    (scenario_set_id is null)=(missing_fields @>
      '[{"code":"missing_scenario"}]'::jsonb) and
    (scenario_set_id is not null or
      (manual_policy_action='NEEDS_INFO' and
       reason_codes @> array['missing_critical_term']::text[]))),
  constraint offer_evaluation_manual_probability_check check(
    probability_of_profit is null and quantile_low is null and quantile_high is null)
);
create index offer_evaluation_batch_created_idx
  on decision.offer_evaluations(evaluation_batch_id,created_at desc,id desc);
create index offer_evaluation_offer_revision_idx
  on decision.offer_evaluations(offer_revision_id,id);

create table decision.evaluation_evidence_items (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null references decision.evaluation_batches(id) on delete restrict,
  section text not null,
  kind text not null,
  revision_id bigint,
  scope_id bigint,
  code text,
  value_text text,
  source_ref text,
  confirmed_by_member boolean not null,
  confirmed_at timestamptz default app.ppl_reference_created_at(),
  content_sha256 text,
  chain_hash text,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint evaluation_evidence_section_check check(section in
    ('input_bindings','constraints','scenarios','ledger')),
  constraint evaluation_evidence_kind_check check(
    (section='input_bindings' and kind in
      ('vendor_revision','choice_set_revision','offer_revision','target','deliverable')) or
    (section='constraints' and kind='constraint') or
    (section='scenarios' and kind in
      ('formula_rule','risk_policy','scenario_baseline','scenario_value')) or
    (section='ledger' and kind in ('booking_spend','trust_evidence'))),
  constraint evaluation_evidence_revision_check check(
    (kind in ('vendor_revision','choice_set_revision','offer_revision') and revision_id is not null) or
    (kind not in ('vendor_revision','choice_set_revision','offer_revision') and revision_id is null)),
  constraint evaluation_evidence_confirmation_check check(
    confirmed_by_member=(confirmed_at is not null)),
  constraint evaluation_evidence_hash_check check(
    ((kind in ('booking_spend','trust_evidence')) and
      content_sha256~'^[0-9a-f]{64}$' and chain_hash~'^[0-9a-f]{64}$') or
    ((kind not in ('booking_spend','trust_evidence')) and
      content_sha256 is null and chain_hash is null))
);
create index evaluation_evidence_page_idx
  on decision.evaluation_evidence_items(
    evaluation_batch_id,section,created_at desc,id desc);

create table biz.ppl_owner_decisions (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null,
  offer_evaluation_id bigint not null,
  offer_revision_id bigint not null,
  owner_action text not null,
  reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint owner_decision_batch_fk foreign key(evaluation_batch_id)
    references decision.evaluation_batches(id) on delete restrict,
  constraint owner_decision_evaluation_fk foreign key(offer_evaluation_id)
    references decision.offer_evaluations(id) on delete restrict,
  constraint owner_decision_offer_revision_fk foreign key(offer_revision_id)
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint owner_decision_action_check check(owner_action in
    ('accept_buy','accept_test','negotiate','decline','request_info','override')),
  constraint owner_decision_reason_check check(
    reason=btrim(reason) and char_length(reason) between 1 and 1000),
  constraint owner_decision_one_per_evaluation unique(offer_evaluation_id)
);
create index owner_decision_batch_created_idx
  on biz.ppl_owner_decisions(evaluation_batch_id,created_at desc,id desc);

create table biz.ppl_bookings (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null,
  owner_decision_id bigint not null,
  offer_revision_id bigint not null,
  formula_version_id bigint not null,
  risk_policy_id bigint not null,
  booking_mode text not null,
  committed_amount numeric(18,0) not null,
  business_month date not null,
  active boolean not null default true,
  booked_by uuid not null,
  booked_at timestamptz not null default app.ppl_reference_created_at(),
  constraint booking_choice_fk foreign key(choice_set_id)
    references biz.ppl_choice_sets(id) on delete restrict,
  constraint booking_owner_decision_fk foreign key(owner_decision_id)
    references biz.ppl_owner_decisions(id) on delete restrict,
  constraint booking_offer_revision_fk foreign key(offer_revision_id)
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint booking_formula_fk foreign key(formula_version_id)
    references decision.formula_versions(id) on delete restrict,
  constraint booking_risk_fk foreign key(risk_policy_id)
    references decision.risk_policies(id) on delete restrict,
  constraint booking_mode_check check(booking_mode in ('full','pilot')),
  constraint booking_amount_check check(committed_amount>=0),
  constraint booking_month_check check(extract(day from business_month)=1),
  constraint booking_owner_decision_unique unique(owner_decision_id)
);
create unique index booking_one_active_choice_idx
  on biz.ppl_bookings(choice_set_id) where active;
create index booking_month_active_idx
  on biz.ppl_bookings(business_month,booked_at,id) where active;

-- Migration 006 defines this selector only after ppl_bookings and its indexes
-- exist. Migration 005 contains neither this body nor its REVOKE statement.
create function decision.booking_spend_as_of(
  p_choice_set_id bigint,p_business_timezone text,p_cutoff timestamptz
) returns table(
  choice_set_spend numeric,
  monthly_spend numeric,
  experimental_spend numeric
)
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  with bounded as (
    select b.choice_set_id,b.booking_mode,b.committed_amount,b.booked_at
    from biz.ppl_bookings b
    where b.active and b.booked_at<=p_cutoff
  ), month_key as (
    select date_trunc('month',p_cutoff at time zone p_business_timezone)::date m
  )
  select
    coalesce(sum(b.committed_amount)
      filter(where b.choice_set_id=p_choice_set_id),0),
    coalesce(sum(b.committed_amount)
      filter(where date_trunc(
        'month',b.booked_at at time zone p_business_timezone)::date=month_key.m),0),
    coalesce(sum(b.committed_amount)
      filter(where b.booking_mode='pilot' and date_trunc(
        'month',b.booked_at at time zone p_business_timezone)::date=month_key.m),0)
  from bounded b cross join month_key
$$;
revoke all on function decision.booking_spend_as_of(bigint,text,timestamptz)
  from public,anon,authenticated;

create function decision.enforce_evaluation_batch_scope() returns trigger
language plpgsql set search_path=decision,biz,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from biz.ppl_choice_set_revisions r
     where r.id=new.choice_set_revision_id
       and r.choice_set_id=new.choice_set_id) or not exists(
    select 1 from decision.policy_pair_activation_events a
     where a.id=new.policy_activation_id
       and a.formula_version_id=new.formula_version_id
       and a.risk_policy_id=new.risk_policy_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','평가 배치의 선택 또는 정책 범위가 일치하지 않습니다.',
      null);
  end if;
  return new;
end $$;
create trigger evaluation_batch_scope
before insert on decision.evaluation_batches
for each row execute function decision.enforce_evaluation_batch_scope();

create function decision.enforce_offer_evaluation_scope() returns trigger
language plpgsql set search_path=decision,biz,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from decision.evaluation_batches b
    join biz.ppl_offer_options o
      on o.id=new.option_id and o.choice_set_id=b.choice_set_id
    join biz.ppl_offer_revisions r
      on r.id=new.offer_revision_id and r.option_id=o.id
     where b.id=new.evaluation_batch_id and (
       (new.scenario_set_id is not null and exists(
         select 1 from decision.manual_scenario_sets s
          where s.id=new.scenario_set_id and s.offer_revision_id=r.id
            and s.formula_version_id=b.formula_version_id)) or
       (new.scenario_set_id is null and
        new.manual_policy_action='NEEDS_INFO' and
        new.reason_codes @> array['missing_critical_term']::text[] and
        new.missing_fields @> '[{"code":"missing_scenario"}]'::jsonb)
     )) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','제안 평가의 배치, 제안, 시나리오 범위가 일치하지 않습니다.',
      null);
  end if;
  return new;
end $$;
create trigger offer_evaluation_scope
before insert on decision.offer_evaluations
for each row execute function decision.enforce_offer_evaluation_scope();

create function biz.enforce_owner_decision_scope() returns trigger
language plpgsql set search_path=biz,decision,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from decision.offer_evaluations e
     where e.id=new.offer_evaluation_id
       and e.evaluation_batch_id=new.evaluation_batch_id
       and e.offer_revision_id=new.offer_revision_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','소유자 결정의 평가 범위가 일치하지 않습니다.',null);
  end if;
  return new;
end $$;
create trigger owner_decision_scope
before insert on biz.ppl_owner_decisions
for each row execute function biz.enforce_owner_decision_scope();

create function biz.enforce_booking_scope() returns trigger
language plpgsql set search_path=biz,decision,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from biz.ppl_owner_decisions d
    join decision.offer_evaluations e on e.id=d.offer_evaluation_id
    join decision.evaluation_batches b on b.id=d.evaluation_batch_id
    join biz.ppl_offer_options o on o.id=e.option_id
     where d.id=new.owner_decision_id
       and d.offer_revision_id=new.offer_revision_id
       and o.choice_set_id=new.choice_set_id
       and b.formula_version_id=new.formula_version_id
       and b.risk_policy_id=new.risk_policy_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','예약의 결정, 제안, 선택, 정책 범위가 일치하지 않습니다.',
      null);
  end if;
  return new;
end $$;
create trigger booking_scope before insert on biz.ppl_bookings
for each row execute function biz.enforce_booking_scope();

revoke all on function decision.enforce_evaluation_batch_scope(),
  decision.enforce_offer_evaluation_scope(),biz.enforce_owner_decision_scope(),
  biz.enforce_booking_scope() from public,anon,authenticated;

do $$
declare t text;
begin
  foreach t in array array[
    'evaluation_batches','offer_evaluations','evaluation_evidence_items'] loop
    execute format('alter table decision.%I enable row level security',t);
    execute format(
      'revoke all on table decision.%I from public,anon,authenticated',t);
    execute format(
      'revoke all on sequence decision.%I_id_seq from public,anon,authenticated',t);
    execute format(
      'create trigger %I before update or delete on decision.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on decision.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
  foreach t in array array['ppl_owner_decisions','ppl_bookings'] loop
    execute format('alter table biz.%I enable row level security',t);
    execute format(
      'create policy read_active_member on biz.%I for select to authenticated using (app.is_active_member())',t);
    execute format('grant select on table biz.%I to authenticated',t);
    execute format(
      'revoke insert,update,delete,truncate on table biz.%I from public,anon,authenticated',t);
    execute format(
      'revoke all on sequence biz.%I_id_seq from public,anon,authenticated',t);
    execute format(
      'create trigger %I before update or delete on biz.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on biz.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;
```

`input_snapshot` has exactly these top-level keys:

```text
contract_version, snapshot_hash_contract, decision_cutoff_at,
choice_set, vendor, targets, offers, constraints, deliverables,
formula, risk_policy, activation, scenarios, booked_spend, results
```

Deterministic order is binding: targets by ID; offers by option key then offer
revision ID; constraints by offer revision/code/scope/scope ID; deliverables by
offer revision/client ref/ID; the formula object includes its stored
`scenario_mode`, `counterfactual_method`, and `scenario_input_scale`; formula
rules sort by rule key/ID; approvals sort by approver UUID/ID inside the private
snapshot; scenario baselines by target nulls last/
rule/client ref/ID; values by baseline then downside/base/upside; bookings by
booked_at/ID; results by stable option key then bound offer revision ID;
reason/missing/warning codes lexicographically. Generated evaluation batch,
offer-evaluation, evidence-item, receipt, and ledger IDs plus insertion
timestamps are excluded from the hashed snapshot. Objects are JSONB. Snapshot text is exactly
`input_snapshot::jsonb::text`; digest is SHA-256 of its UTF-8 bytes. Golden tests
pin the complete text and digest and never call it RFC 8785.
Here `results` means the deterministic per-offer calculation outputs produced
inside the sealed evaluation. Task 3 does not select, index, lock, or add an
as-of helper for `biz.broadcast_results`; internal settled sales remain an
authoritative outcome source for later outcome analysis, not an input to this
offer-decision seal.
Each result also binds the private `policy_downside_loss` and
`policy_scenario_based_quote_ceiling` computed with each rule's
`threshold_basis`; presentation serializers omit those private fields and keep
showing the final-money-rounded values. Booking rechecks the persisted private
loss, never a reconstructed or displayed value.

## Task 3A — Step 5: Implement the fixed closed-row interpreter and sealed writer

Task 3A lands only after Tasks 1–2 each receive reviewed GO. It is not blocked
by owner values. The functions below interpret only the immutable enum-bounded
formula and action rows stored by Step 2. They never generate SQL and have no
default rate, VAT treatment, action, cap, timezone, or probability. With no
currently approved active pair, the writer fails before inserting a batch.

```sql
create function decision._ppl_round(
  p_value numeric,p_scale integer,p_mode text
) returns numeric language plpgsql stable strict security definer
set search_path=app,pg_catalog,pg_temp as $$
declare factor numeric:=power(10::numeric,p_scale); scaled numeric;
        lower_value numeric; rounded_value numeric;
begin
  if p_scale not between 0 and 12 or
     p_mode not in ('half_up','half_even','truncate') then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','수식 반올림 규칙이 올바르지 않습니다.',null);
  end if;
  if p_mode='truncate' then return trunc(p_value,p_scale); end if;
  scaled:=abs(p_value)*factor;
  lower_value:=floor(scaled);
  if scaled-lower_value<0.5 then rounded_value:=lower_value;
  elsif scaled-lower_value>0.5 or p_mode='half_up' then
    rounded_value:=lower_value+1;
  else
    rounded_value:=lower_value+case when mod(lower_value,2)=0 then 0 else 1 end;
  end if;
  return (case when p_value<0 then -1 else 1 end)*rounded_value/factor;
end $$;

create function decision._ppl_select_action(
  p_risk_policy_id bigint,p_facts jsonb
) returns text language plpgsql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r decision.risk_action_rules%rowtype; lhs jsonb; rhs jsonb;
        matched boolean;
begin
  for r in select * from decision.risk_action_rules
            where risk_policy_id=p_risk_policy_id
            order by precedence,id loop
    if not (p_facts ? r.condition_code) then
      perform app.raise_ppl_error(
        'PPL_POLICY_INACTIVE','알 수 없는 위험 조건 키가 있습니다.',null);
    end if;
    lhs:=p_facts->r.condition_code;
    if r.comparison in ('lt','lte','eq','gte','gt') then
      if r.threshold_source is null or not (p_facts ? r.threshold_source) then
        perform app.raise_ppl_error(
          'PPL_POLICY_INACTIVE','위험 조건의 임계값 키가 없습니다.',null);
      end if;
      rhs:=p_facts->r.threshold_source;
      if jsonb_typeof(lhs)<>'number' or jsonb_typeof(rhs)<>'number' then
        perform app.raise_ppl_error(
          'PPL_POLICY_INACTIVE','숫자 위험 조건의 형식이 잘못되었습니다.',null);
      end if;
      matched:=case r.comparison
        when 'lt' then (lhs#>>'{}')::numeric<(rhs#>>'{}')::numeric
        when 'lte' then (lhs#>>'{}')::numeric<=(rhs#>>'{}')::numeric
        when 'eq' then (lhs#>>'{}')::numeric=(rhs#>>'{}')::numeric
        when 'gte' then (lhs#>>'{}')::numeric>=(rhs#>>'{}')::numeric
        when 'gt' then (lhs#>>'{}')::numeric>(rhs#>>'{}')::numeric end;
    elsif r.comparison='is_true' then
      matched:=jsonb_typeof(lhs)='boolean' and (lhs#>>'{}')::boolean;
    elsif r.comparison='is_false' then
      matched:=jsonb_typeof(lhs)='boolean' and not (lhs#>>'{}')::boolean;
    elsif r.comparison='is_null' then matched:=lhs='null'::jsonb;
    elsif r.comparison='is_not_null' then matched:=lhs<>'null'::jsonb;
    else
      perform app.raise_ppl_error(
        'PPL_POLICY_INACTIVE','알 수 없는 위험 비교 연산이 있습니다.',null);
    end if;
    if matched then return r.action; end if;
  end loop;
  perform app.raise_ppl_error(
    'PPL_POLICY_INACTIVE','완전한 위험 행동 규칙이 없습니다.',null);
  return null;
end $$;

create function decision._ppl_calculate_offer(
  p_choice_set_revision_id bigint,p_option_id bigint,
  p_offer_revision_id bigint,p_formula_version_id bigint,
  p_risk_policy_id bigint,p_scenario_set_id bigint,p_cutoff timestamptz
) returns jsonb language plpgsql stable security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare c biz.ppl_choice_set_revisions%rowtype;
        o biz.ppl_offer_revisions%rowtype;
        f decision.formula_versions%rowtype;
        p decision.risk_policies%rowtype;
        s decision.manual_scenario_sets%rowtype;
        scenario_name text; missing_code text; contribution numeric;
        threshold_contribution numeric;
        downside_contribution numeric; base_contribution numeric;
        upside_contribution numeric; threshold_downside_contribution numeric;
        threshold_base_contribution numeric; threshold_upside_contribution numeric;
        all_in numeric; non_quote numeric;
        downside_profit numeric; base_profit numeric; upside_profit numeric;
        downside_loss numeric; threshold_downside_loss numeric;
        required_contribution numeric; break_even_sales numeric;
        break_even_units numeric; quote_ceiling numeric;
        threshold_quote_ceiling numeric;
        choice_spend numeric; month_spend numeric; experimental_spend numeric;
        effective_choice_cap numeric; effective_downside_cap numeric;
        denominator_count integer; denominator_kind text;
        denominator_rate numeric; denominator_units numeric;
        denominator_rounding text;
        baseline_count integer; target_count integer; value_count integer;
        hard_failed boolean; hard_unknown boolean; calculation_available boolean;
        choice_exceeded boolean; month_exceeded boolean;
        experimental_exceeded boolean; downside_exceeded boolean;
        facts jsonb; action_value text; reason_codes text[]:='{}';
        missing_fields jsonb:='[]'::jsonb;
begin
  select * into c from biz.ppl_choice_set_revisions
   where id=p_choice_set_revision_id;
  select * into o from biz.ppl_offer_revisions
   where id=p_offer_revision_id and option_id=p_option_id;
  select * into f from decision.formula_versions where id=p_formula_version_id;
  select * into p from decision.risk_policies where id=p_risk_policy_id;
  select * into s from decision.manual_scenario_sets
   where id=p_scenario_set_id
     and choice_set_revision_id=p_choice_set_revision_id
     and offer_revision_id=p_offer_revision_id
     and formula_version_id=p_formula_version_id;
  if c.id is null or o.id is null or f.id is null or p.id is null or
     (p_scenario_set_id is not null and s.id is null) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','평가 입력의 불변 범위가 일치하지 않습니다.',null);
  end if;

  if o.state='withdrawn' then reason_codes:=array_append(reason_codes,'offer_withdrawn');
  elsif o.state<>'confirmed' then
    reason_codes:=array_append(reason_codes,'missing_critical_term');
  end if;
  if o.quote_expiry is not null and
     o.quote_expiry<=(p_cutoff at time zone 'UTC')::date then
    reason_codes:=array_append(reason_codes,'offer_expired');
  end if;
  if c.objective<>'direct_sales' then
    reason_codes:=array_append(reason_codes,'unsupported_objective');
  end if;

  if o.quoted_base_amount is null then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_offer_amount','path','/offers/quoted_base_amount',
      'scope_id',o.id));
  end if;
  if o.quote_vat_basis='unknown' or o.nonrecoverable_vat_amount is null then
    reason_codes:=array_append(reason_codes,'invalid_vat');
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_vat_basis','path','/offers/quote_vat_basis',
      'scope_id',o.id));
  end if;
  if o.agency_fee is null or o.production_cost is null or o.other_cost is null then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_non_quote_cost','path','/offers/non_quote_costs',
      'scope_id',o.id));
  end if;

  select count(*) into target_count from biz.ppl_choice_set_targets
   where choice_set_revision_id=c.id;
  if target_count=0 then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_target','path','/choice_set/targets','scope_id',c.id));
  end if;
  if f.scenario_mode='target_lines' and (
       exists(select 1 from biz.ppl_choice_set_targets t
               where t.choice_set_revision_id=c.id
                 and (t.weight is null or t.weight<=0)) or
       (select coalesce(sum(t.weight),0) from biz.ppl_choice_set_targets t
         where t.choice_set_revision_id=c.id)<>1) then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_target','path','/choice_set/targets/weight','scope_id',c.id));
  elsif f.scenario_mode='direct_campaign_contribution' and exists(
    select 1 from biz.ppl_choice_set_targets t
     where t.choice_set_revision_id=c.id and t.weight is not null) then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_target','path','/choice_set/targets/weight','scope_id',c.id));
  end if;
  if not exists(select 1 from biz.ppl_offer_deliverables
                where offer_revision_id=o.id) then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_deliverable','path','/offers/deliverables','scope_id',o.id));
  end if;
  for missing_code in select x from unnest(array[
      'inventory_available','timing_operationally_usable','regulatory_approved',
      'target_audience_fit','price_promotion_compatible',
      'competing_promotion_clear','category_exclusivity_clear',
      'required_deliverables_complete','make_good_refund_adequate',
      'outcome_measurable']) x
    where not exists(select 1 from biz.ppl_offer_constraint_facts q
                     where q.offer_revision_id=o.id and q.constraint_code=x)
    order by x loop
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_constraint','path','/constraints/'||missing_code,
      'scope_id',o.id));
  end loop;
  select exists(select 1 from biz.ppl_offer_constraint_facts
                where offer_revision_id=o.id and value='fail'),
         exists(select 1 from biz.ppl_offer_constraint_facts
                where offer_revision_id=o.id and value='unknown')
    into hard_failed,hard_unknown;
  if hard_failed then reason_codes:=array_append(reason_codes,'hard_constraint_failed'); end if;
  if hard_unknown then reason_codes:=array_append(reason_codes,'hard_constraint_unknown'); end if;
  if jsonb_array_length(missing_fields)>0 then
    reason_codes:=array_append(reason_codes,'missing_critical_term');
  end if;

  if s.id is null then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_scenario','path','/scenarios','scope_id',o.id));
    reason_codes:=array_append(reason_codes,'missing_critical_term');
  end if;

  select count(*) into baseline_count from decision.manual_scenario_baselines
   where scenario_set_id=s.id;
  select count(*) into value_count from decision.manual_scenario_values v
   join decision.manual_scenario_baselines b on b.id=v.baseline_id
   where b.scenario_set_id=s.id;
  if s.scenario_mode<>f.scenario_mode or
     (s.scenario_mode='target_lines' and baseline_count<>target_count) or
     (s.scenario_mode='direct_campaign_contribution' and baseline_count<>1) or
     value_count<>baseline_count*3 or exists(
       select 1 from decision.manual_scenario_baselines b
       left join decision.formula_commission_rules r
         on r.id=b.formula_rule_id and r.formula_version_id=f.id
       where b.scenario_set_id=s.id and
        ((s.scenario_mode='target_lines' and
          (b.target_id is null or r.id is null or not exists(
            select 1 from biz.ppl_choice_set_targets t
             where t.id=b.target_id and t.choice_set_revision_id=c.id))) or
         (s.scenario_mode='direct_campaign_contribution' and
          (b.target_id is not null or b.formula_rule_id is not null)))) or exists(
       select 1 from decision.manual_scenario_baselines b
       join decision.manual_scenario_values d
         on d.baseline_id=b.id and d.scenario='downside'
       join decision.manual_scenario_values m
         on m.baseline_id=b.id and m.scenario='base'
       join decision.manual_scenario_values u
         on u.baseline_id=b.id and u.scenario='upside'
       where b.scenario_set_id=s.id and (d.value>m.value or m.value>u.value)) then
    reason_codes:=array_append(reason_codes,'invalid_scenario');
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_scenario','path','/scenarios','scope_id',s.id));
  end if;

  foreach scenario_name in array array['downside','base','upside'] loop
    contribution:=null;
    threshold_contribution:=null;
    if s.id is not null and not ('invalid_scenario'=any(reason_codes)) then
      select sum(decision._ppl_round(
                   g.amount,g.final_money_scale,g.rounding_mode)),
             sum(case g.threshold_basis when 'pre_round' then g.amount
                 else decision._ppl_round(
                   g.amount,g.final_money_scale,g.rounding_mode) end)
        into contribution,threshold_contribution
        from (
          select r.id,r.final_money_scale,r.rounding_mode,r.threshold_basis,
            case r.rounding_point
              when 'per_line' then sum(decision._ppl_round(
                case r.formula_kind
                  when 'linear_rate' then v.value*r.rate
                  when 'per_settled_unit' then
                    v.value*r.contribution_per_unit
                  when 'direct_campaign_contribution' then v.value end,
                r.scale,r.rounding_mode))
              when 'final_only' then decision._ppl_round(sum(
                case r.formula_kind
                  when 'linear_rate' then v.value*r.rate
                  when 'per_settled_unit' then
                    v.value*r.contribution_per_unit
                  when 'direct_campaign_contribution' then v.value end),
                r.scale,r.rounding_mode) end amount
          from decision.manual_scenario_baselines b
          join decision.manual_scenario_values v
            on v.baseline_id=b.id and v.scenario=scenario_name
          join decision.formula_commission_rules r on
            (r.id=b.formula_rule_id or
             (b.formula_rule_id is null and r.formula_version_id=f.id and
              r.formula_kind='direct_campaign_contribution'))
           and r.formula_version_id=f.id
          where b.scenario_set_id=s.id
          group by r.id,r.final_money_scale,r.rounding_mode,r.rounding_point,
                   r.scale,r.threshold_basis
        ) g;
    end if;
    if scenario_name='downside' then
      downside_contribution:=contribution;
      threshold_downside_contribution:=threshold_contribution;
    elsif scenario_name='base' then
      base_contribution:=contribution;
      threshold_base_contribution:=threshold_contribution;
    else
      upside_contribution:=contribution;
      threshold_upside_contribution:=threshold_contribution;
    end if;
  end loop;

  if o.quoted_base_amount is not null and o.nonrecoverable_vat_amount is not null
     and o.agency_fee is not null and o.production_cost is not null and
     o.other_cost is not null then
    non_quote:=o.nonrecoverable_vat_amount+o.agency_fee+
               o.production_cost+o.other_cost;
    all_in:=o.quoted_base_amount+non_quote;
  end if;
  if all_in is not null and downside_contribution is not null and
     base_contribution is not null and upside_contribution is not null and
     threshold_downside_contribution is not null and
     threshold_base_contribution is not null and
     threshold_upside_contribution is not null then
    downside_profit:=downside_contribution-all_in;
    base_profit:=base_contribution-all_in;
    upside_profit:=upside_contribution-all_in;
    downside_loss:=greatest(0,-downside_profit);
    required_contribution:=all_in;
    quote_ceiling:=greatest(0,downside_contribution-non_quote-
                              coalesce(p.risk_reserve_amount,0));
    threshold_downside_loss:=greatest(
      0,all_in-threshold_downside_contribution);
    threshold_quote_ceiling:=greatest(
      0,threshold_downside_contribution-non_quote-
        coalesce(p.risk_reserve_amount,0));
  end if;

  if s.id is not null then
    select count(distinct (
             r.formula_kind,r.rate,r.contribution_per_unit,
             r.break_even_unit_rounding)),
           min(r.formula_kind),min(r.rate),min(r.contribution_per_unit),
           min(r.break_even_unit_rounding)
      into denominator_count,denominator_kind,denominator_rate,
           denominator_units,denominator_rounding
      from decision.manual_scenario_baselines b
      join decision.formula_commission_rules r on
        (r.id=b.formula_rule_id or
         (b.formula_rule_id is null and r.formula_version_id=f.id and
          r.formula_kind='direct_campaign_contribution'))
       and r.formula_version_id=f.id
     where b.scenario_set_id=s.id;
    if all_in is not null and denominator_count=1 and
       denominator_kind='linear_rate' and denominator_rate>0 then
      break_even_sales:=all_in/denominator_rate;
    elsif all_in is not null and denominator_count=1 and
          denominator_kind='per_settled_unit' and denominator_units>0 and
          denominator_rounding in
            ('ceil','half_up','half_even','truncate') then
      break_even_units:=case
        when denominator_rounding='ceil' then ceil(all_in/denominator_units)
        else decision._ppl_round(all_in/denominator_units,0,
          denominator_rounding) end;
    elsif denominator_count>1 then
      reason_codes:=array_append(reason_codes,'mixed_denominators');
      missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
        'code','missing_denominator','path','/formula/rules','scope_id',f.id));
    else
      reason_codes:=array_append(reason_codes,'denominator_unavailable');
    end if;
  end if;

  select min(v) into effective_choice_cap from unnest(array[
    c.choice_set_budget_amount,p.choice_set_budget_amount]) v where v is not null;
  select min(v) into effective_downside_cap from unnest(array[
    c.downside_limit_amount,p.downside_limit_amount]) v where v is not null;
  select * into choice_spend,month_spend,experimental_spend
    from decision.booking_spend_as_of(c.choice_set_id,p.business_timezone,p_cutoff);
  choice_exceeded:=all_in is not null and effective_choice_cap is not null and
                   choice_spend+all_in>effective_choice_cap;
  month_exceeded:=all_in is not null and p.monthly_budget_amount is not null and
                  month_spend+all_in>p.monthly_budget_amount;
  experimental_exceeded:=all_in is not null and
    p.experimental_budget_amount is not null and
    experimental_spend+all_in>p.experimental_budget_amount;
  downside_exceeded:=threshold_downside_loss is not null and
    effective_downside_cap is not null and
    threshold_downside_loss>effective_downside_cap;
  if choice_exceeded then reason_codes:=array_append(reason_codes,'choice_budget_exceeded'); end if;
  if month_exceeded then reason_codes:=array_append(reason_codes,'monthly_budget_exceeded'); end if;
  if p.experimental_budget_amount is null then
    reason_codes:=array_append(reason_codes,'experimental_budget_unavailable');
  elsif experimental_exceeded then
    reason_codes:=array_append(reason_codes,'experimental_budget_exceeded');
  end if;
  if downside_exceeded then reason_codes:=array_append(reason_codes,'downside_cap_exceeded'); end if;
  if threshold_quote_ceiling is not null and
     o.quoted_base_amount>threshold_quote_ceiling then
    reason_codes:=array_append(reason_codes,'quote_above_ceiling');
  end if;
  if not p.manual_buy_allowed then reason_codes:=array_append(reason_codes,'manual_buy_disabled'); end if;

  calculation_available:=all_in is not null and downside_contribution is not null
    and base_contribution is not null and upside_contribution is not null
    and threshold_downside_contribution is not null
    and threshold_base_contribution is not null
    and threshold_upside_contribution is not null
    and not hard_failed and not hard_unknown
    and not ('missing_critical_term'=any(reason_codes))
    and not ('unsupported_objective'=any(reason_codes))
    and not ('offer_expired'=any(reason_codes))
    and not ('offer_withdrawn'=any(reason_codes))
    and not ('mixed_denominators'=any(reason_codes));
  if calculation_available then reason_codes:=array_append(reason_codes,'calculation_available'); end if;
  facts:=jsonb_build_object(
    'calculation_available',calculation_available,
    'hard_constraint_failed',hard_failed,'hard_constraint_unknown',hard_unknown,
    'missing_critical_term','missing_critical_term'=any(reason_codes),
    'offer_expired','offer_expired'=any(reason_codes),
    'offer_withdrawn','offer_withdrawn'=any(reason_codes),
    'unsupported_objective','unsupported_objective'=any(reason_codes),
    'invalid_vat','invalid_vat'=any(reason_codes),
    'invalid_scenario','invalid_scenario'=any(reason_codes),
    'mixed_denominators','mixed_denominators'=any(reason_codes),
    'denominator_unavailable','denominator_unavailable'=any(reason_codes),
    'choice_budget_exceeded',choice_exceeded,
    'monthly_budget_exceeded',month_exceeded,
    'experimental_budget_unavailable',p.experimental_budget_amount is null,
    'experimental_budget_exceeded',experimental_exceeded,
    'downside_cap_exceeded',downside_exceeded,
    'quote_above_ceiling',threshold_quote_ceiling is not null and
      o.quoted_base_amount>threshold_quote_ceiling,
    'manual_buy_disabled',not p.manual_buy_allowed,
    'no_quote_curable_path',threshold_quote_ceiling is null or
      threshold_quote_ceiling<=0,
    'all_in_cost',to_jsonb(all_in),
    'downside_loss',to_jsonb(threshold_downside_loss),
    'effective_downside_limit',to_jsonb(effective_downside_cap),
    'candidate_commitment',to_jsonb(all_in),
    'choice_spend',to_jsonb(choice_spend),'choice_budget',to_jsonb(effective_choice_cap),
    'monthly_spend',to_jsonb(month_spend),'monthly_budget',to_jsonb(p.monthly_budget_amount),
    'experimental_spend',to_jsonb(experimental_spend),
    'experimental_budget',to_jsonb(p.experimental_budget_amount),
    'quoted_base_amount',to_jsonb(o.quoted_base_amount),
    'scenario_based_quote_ceiling',to_jsonb(threshold_quote_ceiling));
  action_value:=decision._ppl_select_action(p.id,facts);
  if action_value='BUY' and (not p.manual_buy_allowed or not calculation_available or
      'unsupported_objective'=any(reason_codes) or choice_exceeded or
      month_exceeded or downside_exceeded) then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','BUY 규칙이 고정 안전 조건과 충돌합니다.',null);
  end if;
  if action_value='TEST' and (not p.pilot_booking_allowed or
      not c.experimental_allowed or p.experimental_budget_amount is null or
      not calculation_available or 'unsupported_objective'=any(reason_codes) or
      choice_exceeded or month_exceeded or
      experimental_exceeded or downside_exceeded) then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','TEST 규칙이 고정 안전 조건과 충돌합니다.',null);
  end if;
  if action_value='NEGOTIATE' and
     (threshold_quote_ceiling is null or threshold_quote_ceiling<=0) then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','NEGOTIATE에는 양수 견적 상한이 필요합니다.',null);
  end if;

  reason_codes:=decision.sorted_unique_text_array(reason_codes);
  select coalesce(jsonb_agg(x order by x->>'code',x->>'path',
    coalesce((x->>'scope_id')::bigint,0)),'[]'::jsonb)
    into missing_fields from jsonb_array_elements(missing_fields) x;
  return jsonb_build_object(
    'option_id',p_option_id,'offer_revision_id',o.id,'scenario_set_id',s.id,
    'quoted_base_amount',o.quoted_base_amount,
    'nonrecoverable_vat_amount',o.nonrecoverable_vat_amount,
    'agency_fee',o.agency_fee,'production_cost',o.production_cost,
    'other_cost',o.other_cost,'all_in_cost',all_in,
    'downside_contribution',downside_contribution,
    'base_contribution',base_contribution,'upside_contribution',upside_contribution,
    'downside_profit',downside_profit,'base_profit',base_profit,
    'upside_profit',upside_profit,'downside_loss',downside_loss,
    'policy_downside_loss',threshold_downside_loss,
    'required_contribution_to_break_even',required_contribution,
    'break_even_incremental_settled_sales',break_even_sales,
    'break_even_incremental_settled_units',break_even_units,
    'scenario_based_quote_ceiling',quote_ceiling,
    'policy_scenario_based_quote_ceiling',threshold_quote_ceiling,
    'manual_policy_action',action_value,'reason_codes',to_jsonb(reason_codes),
    'missing_fields',missing_fields,'probability_of_profit',null,
    'quantile_low',null,'quantile_high',null);
end $$;

create function decision._ppl_decimal_text(p_value numeric) returns text
language sql immutable set search_path=pg_catalog,pg_temp as $$
  select case when p_value is null then null
    when position('.' in p_value::text)=0 then p_value::text
    else coalesce(nullif(rtrim(rtrim(p_value::text,'0'),'.'),'-0'),'0') end
$$;

create function decision._ppl_offer_item(p_offer_evaluation_id bigint)
returns jsonb language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select jsonb_build_object(
    'offer_evaluation_id',e.id,'option_id',e.option_id,'option_key',o.option_key,
    'offer_revision_id',e.offer_revision_id,'scenario_set_id',e.scenario_set_id,
    'quoted_base_amount',decision._ppl_decimal_text(e.quoted_base_amount),
    'nonrecoverable_vat_amount',decision._ppl_decimal_text(e.nonrecoverable_vat_amount),
    'agency_fee',decision._ppl_decimal_text(e.agency_fee),
    'production_cost',decision._ppl_decimal_text(e.production_cost),
    'other_cost',decision._ppl_decimal_text(e.other_cost),
    'all_in_cost',decision._ppl_decimal_text(e.all_in_cost),
    'downside_contribution',decision._ppl_decimal_text(e.downside_contribution),
    'base_contribution',decision._ppl_decimal_text(e.base_contribution),
    'upside_contribution',decision._ppl_decimal_text(e.upside_contribution),
    'downside_profit',decision._ppl_decimal_text(e.downside_profit),
    'base_profit',decision._ppl_decimal_text(e.base_profit),
    'upside_profit',decision._ppl_decimal_text(e.upside_profit),
    'downside_loss',decision._ppl_decimal_text(e.downside_loss),
    'required_contribution_to_break_even',
      decision._ppl_decimal_text(e.required_contribution_to_break_even),
    'break_even_incremental_settled_sales',
      decision._ppl_decimal_text(e.break_even_incremental_settled_sales),
    'break_even_incremental_settled_units',
      decision._ppl_decimal_text(e.break_even_incremental_settled_units),
    'scenario_based_quote_ceiling',
      decision._ppl_decimal_text(e.scenario_based_quote_ceiling),
    'manual_policy_action',e.manual_policy_action,'reason_codes',to_jsonb(e.reason_codes),
    'missing_fields',e.missing_fields,'probability_of_profit',null,
    'quantile_low',null,'quantile_high',null,
    'created_at',to_char(e.created_at at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'))
  from decision.offer_evaluations e
  join biz.ppl_offer_options o on o.id=e.option_id
  where e.id=p_offer_evaluation_id
$$;

create function decision._ppl_build_snapshot(
  p_cutoff timestamptz,
  p_choice_set jsonb,p_vendor jsonb,p_targets jsonb,p_offers jsonb,
  p_constraints jsonb,p_deliverables jsonb,p_formula jsonb,p_risk_policy jsonb,
  p_activation jsonb,p_scenarios jsonb,p_booked_spend jsonb,p_results jsonb
) returns table(input_snapshot jsonb,snapshot_sha256 text)
language sql stable security definer
set search_path=app,pg_catalog,pg_temp as $$
  with built(value) as (values(jsonb_build_object(
    'contract_version','ppl-offer-api-v1',
    'snapshot_hash_contract','pg-jsonb-text-v1',
    'decision_cutoff_at',to_char(p_cutoff at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'choice_set',p_choice_set,'vendor',p_vendor,'targets',p_targets,
    'offers',p_offers,'constraints',p_constraints,
    'deliverables',p_deliverables,'formula',p_formula,
    'risk_policy',p_risk_policy,'activation',p_activation,
    'scenarios',p_scenarios,'booked_spend',p_booked_spend,
    'results',p_results)))
  select value,
    encode(public.digest(convert_to(value::text,'UTF8'),'sha256'),'hex')
  from built
$$;

create function decision._seal_ppl_offer_evaluation_at(
  p_choice_set_id bigint,
  p_choice_set_revision_id bigint,
  p_cutoff timestamptz,
  p_actor uuid
) returns jsonb
language plpgsql security definer
set search_path=decision,biz,app,trust,pg_catalog,pg_temp as $$
declare choice_identity biz.ppl_choice_sets%rowtype;
        choice_revision biz.ppl_choice_set_revisions%rowtype;
        vendor_revision biz.vendor_revisions%rowtype;
        activation decision.policy_pair_activation_events%rowtype;
        formula decision.formula_versions%rowtype;
        risk decision.risk_policies%rowtype;
        offer_row record; scenario_row decision.manual_scenario_sets%rowtype;
        calculation jsonb; results jsonb:='[]'::jsonb;
        targets_json jsonb; offers_json jsonb; constraints_json jsonb;
        deliverables_json jsonb; formula_json jsonb; risk_json jsonb;
        scenarios_json jsonb; booked_spend jsonb; snapshot jsonb;
        snapshot_hash text; batch_id bigint; evaluation_id bigint;
        result_row jsonb; item_json jsonb; items jsonb;
        choice_spend numeric; month_spend numeric; experimental_spend numeric;
        approval_count integer; offer_count integer; trust_id bigint;
        trust_content_hash text; trust_chain_hash text;
        booking_content_hash text; booking_chain_hash text;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_cutoff is null or p_actor is null then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','봉인 시각과 행위자는 필수입니다.',null);
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('ppl-evaluation:choice:'||p_choice_set_id::text,0));
  select * into choice_identity from biz.ppl_choice_sets
   where id=p_choice_set_id for update;
  if not found then
    perform app.raise_ppl_error(
      'PPL_NOT_FOUND','선택 묶음을 찾을 수 없습니다.','/body/choice_set_id');
  end if;
  select * into choice_revision
    from decision.choice_revision_as_of(p_choice_set_id,p_cutoff);
  if choice_revision.id is distinct from p_choice_set_revision_id then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','봉인 시점의 선택 개정이 일치하지 않습니다.',
      '/body/choice_set_revision_id');
  end if;
  select * into vendor_revision
    from decision.vendor_revision_as_of(choice_identity.vendor_id,p_cutoff);
  if vendor_revision.id is null or not vendor_revision.active then
    perform app.raise_ppl_error(
      'PPL_MISSING_INFO','봉인 시점의 활성 공급자 개정이 없습니다.',null);
  end if;

  select * into activation
    from decision.approved_policy_activation_as_of(p_cutoff);
  if activation.id is null then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','현재 승인된 수식/위험 정책 묶음이 없습니다.',null);
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('ppl-policy-activation:'||activation.id::text,0));
  perform 1 from decision.policy_pair_activation_events
   where id=activation.id for update;
  select * into formula from decision.formula_versions
   where id=activation.formula_version_id
     and rule_set_sha256=activation.formula_rule_set_sha256;
  select * into risk from decision.risk_policies
   where id=activation.risk_policy_id
     and policy_sha256=activation.risk_policy_sha256;
  if formula.id is null or risk.id is null then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','활성 정책 다이제스트가 일치하지 않습니다.',null);
  end if;
  perform 1 from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula.id
     and a.rule_set_sha256=formula.rule_set_sha256
     and m.active and m.role='owner' for share of a,m;
  select count(distinct a.approved_by) into approval_count
    from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula.id
     and a.rule_set_sha256=formula.rule_set_sha256
     and m.active and m.role='owner';
  if approval_count<>2 then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','수식 정책의 현재 소유자 승인이 두 개가 아닙니다.',null);
  end if;
  perform 1 from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=risk.id and a.policy_sha256=risk.policy_sha256
     and m.active and m.role='owner' for share of a,m;
  select count(distinct a.approved_by) into approval_count
    from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=risk.id and a.policy_sha256=risk.policy_sha256
     and m.active and m.role='owner';
  if approval_count<>2 then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','위험 정책의 현재 소유자 승인이 두 개가 아닙니다.',null);
  end if;
  perform pg_advisory_xact_lock(hashtextextended(
    'ppl-booking:policy:'||risk.id::text||':month:'||
    to_char(p_cutoff at time zone risk.business_timezone,'YYYY-MM'),0));

  select count(*) into offer_count
    from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
   where x.choice_set_id=p_choice_set_id;
  if offer_count>50 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','한 번에 봉인할 제안은 최대 50개입니다.',null);
  end if;
  for offer_row in
    select x.id option_id,x.option_key,r.id offer_revision_id
      from biz.ppl_offer_options x
      join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
     where x.choice_set_id=p_choice_set_id
     order by x.option_key,r.id
  loop
    select * into scenario_row from decision.scenario_set_as_of(
      offer_row.offer_revision_id,formula.id,p_cutoff);
    calculation:=decision._ppl_calculate_offer(
      choice_revision.id,offer_row.option_id,offer_row.offer_revision_id,
      formula.id,risk.id,
      scenario_row.id,p_cutoff)||jsonb_build_object('option_key',offer_row.option_key);
    results:=results||jsonb_build_array(calculation);
  end loop;

  select coalesce(jsonb_agg(to_jsonb(t) order by t.id),'[]'::jsonb)
    into targets_json from biz.ppl_choice_set_targets t
   where t.choice_set_revision_id=choice_revision.id;
  select coalesce(jsonb_agg(q.item order by q.option_key,q.offer_revision_id),
    '[]'::jsonb) into offers_json from (
      select to_jsonb(r)||jsonb_build_object(
        'option_id',x.id,'option_key',x.option_key) item,
        x.option_key,r.id offer_revision_id
        from biz.ppl_offer_options x
        join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
       where x.choice_set_id=p_choice_set_id) q;
  select coalesce(jsonb_agg(to_jsonb(q) order by q.offer_revision_id,
    q.constraint_code,q.scope_type,coalesce(q.target_id,q.deliverable_id,0),q.id),
    '[]'::jsonb) into constraints_json
    from biz.ppl_offer_constraint_facts q
   where q.offer_revision_id in (
    select r.id from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
    where x.choice_set_id=p_choice_set_id);
  select coalesce(jsonb_agg(to_jsonb(d) order by d.offer_revision_id,d.client_ref,d.id),
    '[]'::jsonb) into deliverables_json
    from biz.ppl_offer_deliverables d
   where d.offer_revision_id in (
    select r.id from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
    where x.choice_set_id=p_choice_set_id);
  formula_json:=jsonb_build_object('version',to_jsonb(formula),
    'rules',coalesce((select jsonb_agg(to_jsonb(r) order by r.rule_key,r.id)
      from decision.formula_commission_rules r
      where r.formula_version_id=formula.id),'[]'::jsonb),
    'approvals',coalesce((select jsonb_agg(to_jsonb(a) order by a.approved_by,a.id)
      from decision.formula_approvals a
      where a.formula_version_id=formula.id
        and a.rule_set_sha256=formula.rule_set_sha256),'[]'::jsonb));
  risk_json:=jsonb_build_object('policy',to_jsonb(risk),
    'rules',coalesce((select jsonb_agg(to_jsonb(r) order by r.precedence,r.id)
      from decision.risk_action_rules r where r.risk_policy_id=risk.id),'[]'::jsonb),
    'approvals',coalesce((select jsonb_agg(to_jsonb(a) order by a.approved_by,a.id)
      from decision.risk_policy_approvals a where a.risk_policy_id=risk.id
        and a.policy_sha256=risk.policy_sha256),'[]'::jsonb));
  select coalesce(jsonb_agg(jsonb_build_object(
      'set',to_jsonb(s),
      'baselines',coalesce((select jsonb_agg(to_jsonb(b) order by
        b.target_id nulls last,b.formula_rule_id nulls last,b.client_ref,b.id)
        from decision.manual_scenario_baselines b where b.scenario_set_id=s.id),
        '[]'::jsonb),
      'values',coalesce((select jsonb_agg(to_jsonb(v) order by v.baseline_id,
        case v.scenario when 'downside' then 1 when 'base' then 2 else 3 end,v.id)
        from decision.manual_scenario_values v
        join decision.manual_scenario_baselines b on b.id=v.baseline_id
        where b.scenario_set_id=s.id),'[]'::jsonb))
      order by s.offer_revision_id,s.id),'[]'::jsonb) into scenarios_json
    from decision.manual_scenario_sets s
   where s.id in (select (x->>'scenario_set_id')::bigint
                  from jsonb_array_elements(results) x);
  select * into choice_spend,month_spend,experimental_spend
    from decision.booking_spend_as_of(
      p_choice_set_id,risk.business_timezone,p_cutoff);
  booked_spend:=jsonb_build_object(
    'choice_set_spend',choice_spend,'monthly_spend',month_spend,
    'experimental_spend',experimental_spend,
    'business_timezone',risk.business_timezone,
    'business_month',to_char(date_trunc('month',p_cutoff at time zone
      risk.business_timezone),'YYYY-MM-DD'),
    'bookings',coalesce((select jsonb_agg(to_jsonb(k) order by k.booked_at,k.id)
      from biz.ppl_bookings k where k.active and k.booked_at<=p_cutoff and
       (k.choice_set_id=p_choice_set_id or k.business_month=date_trunc(
         'month',p_cutoff at time zone risk.business_timezone)::date)),'[]'::jsonb));
  select b.input_snapshot,b.snapshot_sha256 into snapshot,snapshot_hash
    from decision._ppl_build_snapshot(
      p_cutoff,
      jsonb_build_object('identity',to_jsonb(choice_identity),
        'revision',to_jsonb(choice_revision)),
      jsonb_build_object('identity',(select to_jsonb(v) from biz.vendors v
        where v.id=choice_identity.vendor_id),'revision',to_jsonb(vendor_revision)),
      targets_json,offers_json,constraints_json,deliverables_json,
      formula_json,risk_json,to_jsonb(activation),scenarios_json,
      booked_spend,results) b;
  for result_row in select value from jsonb_array_elements(results) loop
    if ((result_row->>'scenario_set_id' is null) is distinct from
          (result_row->'missing_fields' @>
            '[{"code":"missing_scenario"}]'::jsonb)) or
       (result_row->>'scenario_set_id' is null and
          (result_row->>'manual_policy_action'<>'NEEDS_INFO' or
           not (result_row->'reason_codes' @>
             '["missing_critical_term"]'::jsonb))) then
      perform app.raise_ppl_error(
        'PPL_POLICY_INACTIVE',
        '시나리오 부재 결과가 NEEDS_INFO 불변식과 일치하지 않습니다.',null);
    end if;
  end loop;
  insert into decision.evaluation_batches(choice_set_id,choice_set_revision_id,
    formula_version_id,risk_policy_id,policy_activation_id,decision_cutoff_at,
    input_snapshot,snapshot_sha256,created_by)
  values(p_choice_set_id,choice_revision.id,formula.id,risk.id,activation.id,
    p_cutoff,snapshot,snapshot_hash,p_actor) returning id into batch_id;
  for result_row in select value from jsonb_array_elements(results) loop
    insert into decision.offer_evaluations(evaluation_batch_id,option_id,
      offer_revision_id,scenario_set_id,quoted_base_amount,
      nonrecoverable_vat_amount,agency_fee,production_cost,other_cost,all_in_cost,
      downside_contribution,base_contribution,upside_contribution,
      downside_profit,base_profit,upside_profit,downside_loss,
      policy_downside_loss,
      required_contribution_to_break_even,break_even_incremental_settled_sales,
      break_even_incremental_settled_units,scenario_based_quote_ceiling,
      policy_scenario_based_quote_ceiling,
      manual_policy_action,reason_codes,missing_fields,probability_of_profit,
      quantile_low,quantile_high)
    values(batch_id,(result_row->>'option_id')::bigint,
      (result_row->>'offer_revision_id')::bigint,
      (result_row->>'scenario_set_id')::bigint,
      (result_row->>'quoted_base_amount')::numeric,
      (result_row->>'nonrecoverable_vat_amount')::numeric,
      (result_row->>'agency_fee')::numeric,(result_row->>'production_cost')::numeric,
      (result_row->>'other_cost')::numeric,(result_row->>'all_in_cost')::numeric,
      (result_row->>'downside_contribution')::numeric,
      (result_row->>'base_contribution')::numeric,
      (result_row->>'upside_contribution')::numeric,
      (result_row->>'downside_profit')::numeric,(result_row->>'base_profit')::numeric,
      (result_row->>'upside_profit')::numeric,(result_row->>'downside_loss')::numeric,
      (result_row->>'policy_downside_loss')::numeric,
      (result_row->>'required_contribution_to_break_even')::numeric,
      (result_row->>'break_even_incremental_settled_sales')::numeric,
      (result_row->>'break_even_incremental_settled_units')::numeric,
      (result_row->>'scenario_based_quote_ceiling')::numeric,
      (result_row->>'policy_scenario_based_quote_ceiling')::numeric,
      result_row->>'manual_policy_action',array(select jsonb_array_elements_text(
        result_row->'reason_codes')),result_row->'missing_fields',null,null,null)
    returning id into evaluation_id;
  end loop;

  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    revision_id,scope_id,code,value_text,source_ref,confirmed_by_member)
  values(batch_id,'input_bindings','vendor_revision',vendor_revision.id,
    choice_identity.vendor_id,null,vendor_revision.name_ko,vendor_revision.source_ref,
    true),
    (batch_id,'input_bindings','choice_set_revision',choice_revision.id,
    p_choice_set_id,null,choice_revision.title,choice_revision.source_ref,
    true);
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    revision_id,scope_id,code,value_text,source_ref,confirmed_by_member)
  select batch_id,'input_bindings','offer_revision',r.id,x.id,x.option_key,
    r.state,r.source_ref,true
    from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
   where x.choice_set_id=p_choice_set_id;
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,source_ref,confirmed_by_member)
  select batch_id,'input_bindings','target',t.id,t.client_ref,
    coalesce(t.slot_id::text,t.window_label),t.source_ref,true
    from biz.ppl_choice_set_targets t where t.choice_set_revision_id=choice_revision.id
  union all
  select batch_id,'input_bindings','deliverable',d.id,d.client_ref,
    d.integration_level,null,true
    from biz.ppl_offer_deliverables d
   where d.offer_revision_id in (select (x->>'offer_revision_id')::bigint
                                 from jsonb_array_elements(results) x);
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,source_ref,confirmed_by_member)
  select batch_id,'constraints','constraint',q.id,q.constraint_code,q.value,
    q.source_ref,true
    from biz.ppl_offer_constraint_facts q
   where q.offer_revision_id in (select (x->>'offer_revision_id')::bigint
                                 from jsonb_array_elements(results) x);
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,confirmed_by_member)
  select batch_id,'scenarios','formula_rule',r.id,r.rule_key,r.formula_kind,
    true from decision.formula_commission_rules r
   where r.formula_version_id=formula.id
  union all
  select batch_id,'scenarios','risk_policy',risk.id,risk.version_label,
    risk.policy_sha256,true
  union all
  select batch_id,'scenarios','scenario_baseline',b.id,b.client_ref,
    b.metric_code,true
    from decision.manual_scenario_baselines b
   where b.scenario_set_id in (select (x->>'scenario_set_id')::bigint
                               from jsonb_array_elements(results) x)
  union all
  select batch_id,'scenarios','scenario_value',v.id,v.scenario,v.value::text,
    true from decision.manual_scenario_values v
    join decision.manual_scenario_baselines b on b.id=v.baseline_id
   where b.scenario_set_id in (select (x->>'scenario_set_id')::bigint
                               from jsonb_array_elements(results) x);
  booking_content_hash:=encode(public.digest(convert_to(booked_spend::text,'UTF8'),
    'sha256'),'hex');
  booking_chain_hash:=encode(public.digest(convert_to(
    'booking-spend:'||booking_content_hash,'UTF8'),'sha256'),'hex');
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,confirmed_by_member,confirmed_at,content_sha256,
    chain_hash)
  values(batch_id,'ledger','booking_spend',p_choice_set_id,'booked_spend',
    booked_spend::text,false,null,booking_content_hash,booking_chain_hash);
  insert into trust.evidence(kind,payload,content_sha256,chain_hash)
  values('ppl_offer_evaluation',jsonb_build_object(
    'evaluation_batch_id',batch_id,'choice_set_id',p_choice_set_id,
    'snapshot_sha256',snapshot_hash,'snapshot_hash_contract','pg-jsonb-text-v1'),
    repeat('0',64),repeat('0',64))
  returning id,content_sha256,chain_hash
    into trust_id,trust_content_hash,trust_chain_hash;
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,confirmed_by_member,confirmed_at,content_sha256,
    chain_hash)
  values(batch_id,'ledger','trust_evidence',trust_id,'ppl_offer_evaluation',
    snapshot_hash,false,null,trust_content_hash,trust_chain_hash);

  select coalesce(jsonb_agg(decision._ppl_offer_item(e.id)
    order by o.option_key,e.offer_revision_id),'[]'::jsonb) into items
    from decision.offer_evaluations e
    join biz.ppl_offer_options o on o.id=e.option_id
   where e.evaluation_batch_id=batch_id;
  return jsonb_build_object(
    'evaluation_batch_id',batch_id,'choice_set_id',p_choice_set_id,
    'choice_set_revision_id',choice_revision.id,'formula_version_id',formula.id,
    'risk_policy_id',risk.id,'policy_activation_id',activation.id,
    'decision_cutoff_at',to_char(p_cutoff at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'snapshot_sha256',snapshot_hash,
    'snapshot_hash_contract','pg-jsonb-text-v1',
    'evidence_mode','manual_scenarios','stale',false,
    'owner_decision',null,'items',items);
end $$;

create function biz.seal_ppl_offer_evaluation(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; choice_id bigint;
        choice_revision_id bigint; cutoff timestamptz; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'seal_ppl_offer_evaluation');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(
    b,array['choice_set_id','choice_set_revision_id'],'/body');
  choice_id:=app.ppl_int64(b,'choice_set_id','/body',false);
  choice_revision_id:=app.ppl_int64(
    b,'choice_set_revision_id','/body',false);
  if c.expected_head_id is distinct from choice_revision_id or not exists(
    select 1 from biz.ppl_choice_set_heads h
     where h.id=choice_revision_id and h.choice_set_id=choice_id
  ) then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','선택 묶음 최신 개정이 일치하지 않습니다.',
      '/body/choice_set_revision_id');
  end if;
  cutoff:=app.ppl_reference_created_at();
  result:=decision._seal_ppl_offer_evaluation_at(
    choice_id,choice_revision_id,cutoff,c.actor);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke all on function
  decision._ppl_round(numeric,integer,text),
  decision._ppl_select_action(bigint,jsonb),
  decision._ppl_calculate_offer(bigint,bigint,bigint,bigint,bigint,bigint,timestamptz),
  decision._ppl_decimal_text(numeric),
  decision._ppl_offer_item(bigint),
  decision._ppl_build_snapshot(timestamptz,
    jsonb,jsonb,jsonb,jsonb,jsonb,jsonb,
    jsonb,jsonb,jsonb,jsonb,jsonb,jsonb),
  decision._seal_ppl_offer_evaluation_at(bigint,bigint,timestamptz,uuid),
  biz.seal_ppl_offer_evaluation(jsonb)
from public,anon,authenticated;
grant execute on function biz.seal_ppl_offer_evaluation(jsonb)
to authenticated;
```

There is no code-insertion marker or generator step. Dispatch copies the
literal helpers and writer above; Gates B/C later create only immutable rows
through the already-defined operations RPCs.

The literal body performs in this exact order in one transaction:

1. lock the choice-set identity and policy/month budget scope;
2. select the table-specific as-of choice/vendor/offer/scenario/activation
   rows and booked-spend inputs;
3. verify two currently active distinct approvers on both exact digests;
4. validate VAT, targets, deliverables, every critical constraint, scenario
   grain/unit/rule/scale/monotonicity, and active owner state;
5. interpret only the stored structured formula rows at their recorded
   scale/rounding point and the closed ordered action rows;
6. build the fully ordered input/result snapshot, compute `pg-jsonb-text-v1`
   SHA-256, insert batch and offer rows, then project the same bound rows into
   `decision.evaluation_evidence_items` using its closed section/kind mapping;
7. extend/append `trust.evidence(kind='ppl_offer_evaluation')` with batch ID and
   snapshot hash;
8. read persisted rows through the presentation serializer and return them.

There is no branch for an unrecognized formula/condition/rounding code; it
raises a stable fail-closed error. There is no fallback rate, inferred VAT,
refund credit, package allocation, timezone, action, or probability.

Public `seal_ppl_offer_evaluation(p_command jsonb)` begins with
`require_active_owner`, uses the Task-2 receipt boundary, rejects every key
except API §5.6, checks expected choice head, and only after the receipt helper
has acquired the global barrier calls `app.ppl_reference_created_at()`
reentrantly for the cutoff passed to the private function. This is a server
stamp, never client input. Database tests alone may call the private function
with a fixed cutoff.

## Task 3A — Step 6: Owner decision, booking, reads, and operations client

### Owner-decision/booking migration body

The following is the complete non-math write path. Owner-action compatibility
and budget arithmetic are fixed milestone rules, not owner-substituted policy.
The helper locks the stable choice identity and the shared policy/business-month
scope, derives the commitment from the selected persisted evaluation, then
rechecks the effective choice, month, experimental, and downside caps under
those locks.

```sql
create function decision._owner_action_disposition(
  p_calculated text,p_owner_action text
) returns table(allowed boolean,booking_mode text,lifecycle_status text)
language plpgsql immutable strict
set search_path=pg_catalog,pg_temp as $$
begin
  return query
  select true,v.booking_mode,v.lifecycle_status
  from (values
    ('BUY','accept_buy','full'::text,'booked'::text),
    ('BUY','negotiate',null,'negotiating'),
    ('BUY','request_info',null,'awaiting_info'),
    ('BUY','decline',null,'declined'),
    ('BUY','override',null,'awaiting_info'),
    ('TEST','accept_test','pilot','booked'),
    ('TEST','negotiate',null,'negotiating'),
    ('TEST','request_info',null,'awaiting_info'),
    ('TEST','decline',null,'declined'),
    ('TEST','override',null,'awaiting_info'),
    ('NEGOTIATE','negotiate',null,'negotiating'),
    ('NEGOTIATE','request_info',null,'awaiting_info'),
    ('NEGOTIATE','decline',null,'declined'),
    ('NEGOTIATE','override',null,'awaiting_info'),
    ('NEEDS_INFO','request_info',null,'awaiting_info'),
    ('NEEDS_INFO','decline',null,'declined'),
    ('NEEDS_INFO','override',null,'awaiting_info'),
    ('SKIP','decline',null,'declined'),
    ('SKIP','override',null,'awaiting_info')
  ) v(calculated,owner_action,booking_mode,lifecycle_status)
  where v.calculated=p_calculated and v.owner_action=p_owner_action;
  if not found then return query select false,null::text,null::text; end if;
end;
$$;

create function decision._assert_ppl_booking_budget(
  p_choice_set_id bigint,p_choice_set_revision_id bigint,
  p_risk_policy_id bigint,p_offer_evaluation_id bigint,
  p_booking_mode text
) returns table(committed_amount numeric,booked_at timestamptz,business_month date)
language plpgsql security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare r decision.risk_policies%rowtype;
        c biz.ppl_choice_set_revisions%rowtype;
        amount numeric; downside numeric; effective_choice numeric;
        effective_downside numeric; choice_spend numeric; month_spend numeric;
        experimental_spend numeric; check_stamp timestamptz; month_value date;
        lock_month date;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_booking_mode not in ('full','pilot') then
    perform app.raise_ppl_error(
      'PPL_INCOMPATIBLE_ACTION','예약 모드가 올바르지 않습니다.',null);
  end if;
  select * into r from decision.risk_policies where id=p_risk_policy_id;
  select * into c from biz.ppl_choice_set_revisions
   where id=p_choice_set_revision_id and choice_set_id=p_choice_set_id;
  if r.id is null or c.id is null then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','예약의 선택 또는 정책 범위가 일치하지 않습니다.',null);
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('ppl-booking:choice:'||p_choice_set_id::text,0));
  perform 1 from biz.ppl_choice_sets where id=p_choice_set_id for update;
  loop
    lock_month:=date_trunc('month',clock_timestamp() at time zone
      r.business_timezone)::date;
    perform pg_advisory_xact_lock(hashtextextended(
      'ppl-booking:policy:'||r.id::text||':month:'||to_char(lock_month,'YYYY-MM'),0));
    check_stamp:=app.ppl_reference_created_at();
    month_value:=date_trunc('month',check_stamp at time zone
      r.business_timezone)::date;
    exit when month_value=lock_month;
  end loop;
  select e.all_in_cost,e.policy_downside_loss into amount,downside
    from decision.offer_evaluations e
    join decision.evaluation_batches b on b.id=e.evaluation_batch_id
    join biz.ppl_offer_options o on o.id=e.option_id
   where e.id=p_offer_evaluation_id and b.choice_set_id=p_choice_set_id
     and b.choice_set_revision_id=p_choice_set_revision_id
     and b.risk_policy_id=p_risk_policy_id and o.choice_set_id=p_choice_set_id;
  if amount is null or amount<0 or amount<>trunc(amount) or
     amount>999999999999999999 or downside is null or downside<0 then
    perform app.raise_ppl_error(
      'PPL_STALE_EVALUATION','예약 금액을 현재 평가에서 확정할 수 없습니다.',null);
  end if;
  select min(v) into effective_choice from unnest(array[
    c.choice_set_budget_amount,r.choice_set_budget_amount]) v where v is not null;
  select min(v) into effective_downside from unnest(array[
    c.downside_limit_amount,r.downside_limit_amount]) v where v is not null;
  select * into choice_spend,month_spend,experimental_spend
    from decision.booking_spend_as_of(
      p_choice_set_id,r.business_timezone,check_stamp);
  if (effective_choice is not null and choice_spend+amount>effective_choice) or
     (r.monthly_budget_amount is not null and
      month_spend+amount>r.monthly_budget_amount) or
     (effective_downside is not null and downside>effective_downside) then
    perform app.raise_ppl_error(
      'PPL_BUDGET_EXCEEDED','잠금 후 예산 또는 하방 한도를 초과합니다.',null);
  end if;
  if p_booking_mode='full' and not r.manual_buy_allowed then
    perform app.raise_ppl_error(
      'PPL_INCOMPATIBLE_ACTION','현재 정책은 수동 BUY 예약을 허용하지 않습니다.',null);
  elsif p_booking_mode='pilot' and
        (not r.pilot_booking_allowed or not c.experimental_allowed) then
    perform app.raise_ppl_error(
      'PPL_INCOMPATIBLE_ACTION','현재 정책은 시험 예약을 허용하지 않습니다.',null);
  elsif p_booking_mode='pilot' and (r.experimental_budget_amount is null or
        experimental_spend+amount>r.experimental_budget_amount) then
    perform app.raise_ppl_error(
      'PPL_BUDGET_EXCEEDED','현재 실험 예산으로 시험 예약을 만들 수 없습니다.',null);
  end if;
  return query select amount,check_stamp,month_value;
end $$;

create function biz.record_ppl_owner_decision(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; batch_id bigint; evaluation_id bigint;
        v_offer_revision_id bigint; owner_action text; calculated text;
        choice_id bigint; choice_revision_id bigint; formula_id bigint;
        risk_id bigint; activation_id bigint; scenario_id bigint;
        current_choice bigint; current_offer bigint; current_activation bigint;
        disposition record; decision_id bigint; booking_id bigint;
        committed numeric; booked_stamp timestamptz; event_id bigint;
        booking_month date; failed_constraint text;
        booking jsonb:=null; result jsonb; offer_state text; expiry date;
        lifecycle text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'record_ppl_owner_decision');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array[
    'evaluation_batch_id','offer_evaluation_id','offer_revision_id',
    'owner_action','reason'],'/body');
  batch_id:=app.ppl_int64(b,'evaluation_batch_id','/body',false);
  evaluation_id:=app.ppl_int64(b,'offer_evaluation_id','/body',false);
  v_offer_revision_id:=app.ppl_int64(
    b,'offer_revision_id','/body',false);
  if c.expected_head_id is distinct from batch_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','평가 배치 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  if jsonb_typeof(b->'owner_action')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','소유자 결정은 문자열이어야 합니다.',
      '/body/owner_action');
  end if;
  owner_action:=b->>'owner_action';
  if owner_action not in
     ('accept_buy','accept_test','negotiate','decline','request_info','override') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','소유자 결정이 올바르지 않습니다.','/body/owner_action');
  end if;
  perform app.ppl_required_text(b,'reason','/body',null,1000);

  select e.manual_policy_action,e.scenario_set_id,x.choice_set_id,
         x.choice_set_revision_id,x.formula_version_id,x.risk_policy_id,
         x.policy_activation_id,r.state,r.quote_expiry
    into calculated,scenario_id,choice_id,choice_revision_id,formula_id,
         risk_id,activation_id,offer_state,expiry
    from decision.offer_evaluations e
    join decision.evaluation_batches x on x.id=e.evaluation_batch_id
    join biz.ppl_offer_revisions r on r.id=e.offer_revision_id
   where e.id=evaluation_id and e.evaluation_batch_id=batch_id
     and e.offer_revision_id=v_offer_revision_id;
  if not found then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','평가, 배치, 제안 범위가 일치하지 않습니다.',
      '/body/offer_evaluation_id');
  end if;
  perform pg_advisory_xact_lock(hashtextextended('ppl-booking:choice:'||choice_id::text,0));
  perform 1 from biz.ppl_choice_sets where id=choice_id for update;
  select id into current_choice from biz.ppl_choice_set_heads
   where choice_set_id=choice_id;
  select h.id into current_offer from biz.ppl_offer_heads h
   where h.id=v_offer_revision_id;
  select a.id into current_activation from decision._active_ppl_policy() a;
  perform 1 from decision.policy_pair_activation_events a
   where a.id=current_activation for update;
  perform 1 from decision.formula_approvals a
    join decision.policy_pair_activation_events x
      on x.id=current_activation and x.formula_version_id=a.formula_version_id
     and x.formula_rule_set_sha256=a.rule_set_sha256
    join app.members m on m.user_id=a.approved_by
   where m.active and m.role='owner' for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join decision.policy_pair_activation_events x
      on x.id=current_activation and x.risk_policy_id=a.risk_policy_id
     and x.risk_policy_sha256=a.policy_sha256
    join app.members m on m.user_id=a.approved_by
   where m.active and m.role='owner' for share of a,m;
  select a.id into current_activation from decision._active_ppl_policy() a;
  select event_type into lifecycle from biz.ppl_choice_set_events
   where choice_set_id=choice_id
   order by created_at desc,id desc limit 1;
  if current_choice is distinct from choice_revision_id or
     current_offer is distinct from v_offer_revision_id or
     current_activation is distinct from activation_id or offer_state<>'confirmed' or
     lifecycle not in ('opened','revised','reopened','evaluating',
                       'negotiating','awaiting_info') or
     (expiry is not null and expiry<=(transaction_timestamp() at time zone 'UTC')::date) or
     not (
       (scenario_id is not null and exists(
         select 1 from decision.manual_scenario_sets s
          where s.id=scenario_id and s.offer_revision_id=v_offer_revision_id
            and s.formula_version_id=formula_id)) or
       (scenario_id is null and calculated='NEEDS_INFO' and exists(
         select 1 from decision.offer_evaluations e
          where e.id=evaluation_id and
            e.missing_fields @> '[{"code":"missing_scenario"}]'::jsonb))
     ) then
    perform app.raise_ppl_error('PPL_STALE_EVALUATION','평가 입력이 더 이상 현재 상태가 아닙니다.','/body/evaluation_batch_id');
  end if;
  select * into disposition
    from decision._owner_action_disposition(calculated,owner_action);
  if disposition.allowed is distinct from true then
    perform app.raise_ppl_error('PPL_INCOMPATIBLE_ACTION','현재 계산 결과와 호환되지 않는 결정입니다.','/body/owner_action');
  end if;
  if disposition.booking_mode is not null then
    select x.committed_amount,x.booked_at,x.business_month
      into committed,booked_stamp,booking_month
      from decision._assert_ppl_booking_budget(
        choice_id,choice_revision_id,risk_id,evaluation_id,
        disposition.booking_mode) x;
  end if;
  insert into biz.ppl_owner_decisions(evaluation_batch_id,offer_evaluation_id,
    offer_revision_id,owner_action,reason,created_by)
  values(batch_id,evaluation_id,v_offer_revision_id,
    owner_action,b->>'reason',c.actor)
  returning id into decision_id;
  if disposition.booking_mode is not null then
    insert into biz.ppl_bookings(choice_set_id,owner_decision_id,
      offer_revision_id,formula_version_id,risk_policy_id,booking_mode,
      committed_amount,business_month,booked_by,booked_at)
    select choice_id,decision_id,v_offer_revision_id,formula_id,risk_id,
      disposition.booking_mode,committed,booking_month,c.actor,booked_stamp
      from decision.risk_policies p where p.id=risk_id
    returning id,booked_at into booking_id,booked_stamp;
    booking:=jsonb_build_object('booking_id',booking_id,
      'booking_mode',disposition.booking_mode,'created_at',
      to_char(booked_stamp at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'));
  end if;
  insert into biz.ppl_choice_set_events(choice_set_id,choice_set_revision_id,
    event_type,related_offer_revision_id,reason,created_by)
  values(choice_id,choice_revision_id,disposition.lifecycle_status,
    v_offer_revision_id,b->>'reason',c.actor) returning id into event_id;
  result:=jsonb_build_object('owner_decision_id',decision_id,
    'evaluation_batch_id',batch_id,'offer_evaluation_id',evaluation_id,
    'offer_revision_id',v_offer_revision_id,'owner_action',owner_action,
    'booking',booking,'lifecycle_status',disposition.lifecycle_status);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception
  when unique_violation then
    get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
    if failed_constraint in ('owner_decision_one_per_evaluation',
      'booking_owner_decision_unique','booking_one_active_choice_idx') then
      perform app.raise_ppl_error(
        'PPL_DUPLICATE_KEY','이 평가에는 이미 소유자 결정 또는 예약이 있습니다.',
        '/body/offer_evaluation_id');
    else
      perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end if;
  when foreign_key_violation then
    get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
    if failed_constraint in ('owner_decision_batch_fk',
      'owner_decision_evaluation_fk','owner_decision_offer_revision_fk',
      'booking_choice_fk','booking_owner_decision_fk','booking_offer_revision_fk',
      'booking_formula_fk','booking_risk_fk') then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','결정 범위 참조가 일치하지 않습니다.','/body');
    else
      perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end if;
  end;
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke all on function decision._owner_action_disposition(text,text),
  decision._assert_ppl_booking_budget(bigint,bigint,bigint,bigint,text),
  biz.record_ppl_owner_decision(jsonb) from public,anon,authenticated;
grant execute on function biz.record_ppl_owner_decision(jsonb) to authenticated;
```

### Complete read/cursor patch

- [ ] Create `supabase/migrations/20260717000600_offer_evaluation.sql` with
  `decision._ppl_cursor_encode`, `decision._ppl_cursor_decode`, and the six
  public read bodies—one authenticated capability probe plus five active-member
  paged reads—from the literal patch in
  **Appendix A — Task-3 read RPC patch** at the end of this plan. That appendix
  is part of this step, not advisory prose. It defines every request key check,
  static query/projection, canonical decimal conversion, `limit+1` boundary,
  cursor digest, first executable member check, and ACL statement. Do not
  substitute Task 2's reference-data cursor implementation.

### Complete operations client

- [ ] TDD order is binding: create
  `tests/unit/test_configure_ppl_decision_policy.py` from Appendix B's second
  block first and run it RED. Then create
  `scripts/configure_ppl_decision_policy.py` from Appendix B's first block and
  rerun GREEN. Its only arguments are `--input` and `--supabase-url`; the token
  is read only from `PPL_OWNER_ACCESS_TOKEN` or a hidden prompt.
- [ ] The client requires independently reviewed expected formula/risk digests
  in create mode, validates both before any RPC, compares both create responses
  before the first approval, and rechecks every approval response. Its origin
  validation runs before opener construction; HTTPS is mandatory except literal
  loopback IP HTTP; explicit-empty ports, embedded whitespace, and Unicode
  control/format characters are invalid. Environment/platform proxies are
  disabled, and every redirect is rejected before a second request. The paired
  unit body pins the two-server
  no-leak proof, dirty origins, malformed expected hashes with zero RPCs, create
  digest mismatch before approval, distinct-owner sequencing, no direct DB
  import, and no body/digest/token/identity/path output. Both digest values stay
  internal to request construction and response comparison: `run()` returns
  only its mode, formula/risk IDs, and the activation ID when activated.
  The proxy-construction test intercepts `build_opener` and inspects its exact
  arguments: CPython does not retain an empty `ProxyHandler({})` in the returned
  opener's `handlers` list even though passing it is what suppresses environment
  and platform proxy discovery.

## Task 3A — Step 7: Measurement instrument

- [ ] TDD order is binding: first create
  `tests/unit/test_ppl_offer_measurement.py` from the second complete block in
  this step and run it. Expected RED is the missing measurement module or the
  absent persisted projection, never a test syntax/fixture failure. Then create
  `scripts/measure_ppl_offer_decision.py` from the first complete block and
  rerun the unit test GREEN.
- [ ] The measurement script performs one privileged local SELECT over the
  immutable sealed batch/evaluation rows. It never sets JWT claims, calls a
  read RPC, obtains current time, recomputes formula/action output, or projects
  a later owner decision:

```python
from __future__ import annotations

import argparse
import json
import pathlib
import uuid
from typing import Callable, Sequence

import psycopg

SYNTHETIC_MEMBER_ID = "11111111-1111-4111-8111-111111111111"
INPUT_KEYS = {"schema_version", "member_id", "evaluation_batch_id"}


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic-fixture", action="store_true")
    source.add_argument("--input", type=pathlib.Path)
    return parser.parse_args(argv)


def _binding(args: argparse.Namespace, conn) -> tuple[str, int]:
    if args.synthetic_fixture:
        row = conn.execute(
            """select id from decision.evaluation_batches
                where created_by=%s order by created_at desc,id desc limit 1""",
            (SYNTHETIC_MEMBER_ID,),
        ).fetchone()
        if row is None:
            raise SystemExit("synthetic evaluation batch not found")
        return SYNTHETIC_MEMBER_ID, row[0]
    try:
        value = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise SystemExit("invalid measurement input") from error
    if not isinstance(value, dict) or set(value) != INPUT_KEYS or \
            value["schema_version"] != 1 or \
            not isinstance(value["member_id"], str) or \
            isinstance(value["evaluation_batch_id"], bool) or \
            not isinstance(value["evaluation_batch_id"], int) or \
            value["evaluation_batch_id"] <= 0:
        raise SystemExit("invalid measurement input")
    try:
        member_id = str(uuid.UUID(value["member_id"]))
    except ValueError as error:
        raise SystemExit("invalid measurement input") from error
    return member_id, value["evaluation_batch_id"]


def measure(conn, member_id: str, batch_id: int) -> dict:
    row = conn.execute(
        """select b.contract_version,b.id,b.formula_version_id,b.risk_policy_id,
                  b.policy_activation_id,decision._ppl_utc(b.decision_cutoff_at),
                  b.snapshot_hash_contract,b.snapshot_sha256,b.input_snapshot,
                  coalesce((
                    select jsonb_agg(decision._ppl_offer_item(e.id)
                                     order by o.option_key,e.offer_revision_id)
                      from decision.offer_evaluations e
                      join biz.ppl_offer_options o on o.id=e.option_id
                     where e.evaluation_batch_id=b.id
                  ),'[]'::jsonb)
             from decision.evaluation_batches b
            where b.id=%s and b.created_by=%s""",
        (batch_id, member_id),
    ).fetchone()
    if row is None:
        raise SystemExit("evaluation batch not found")
    return {
        "contract_version": row[0], "evaluation_batch_id": row[1],
        "formula_version_id": row[2], "risk_policy_id": row[3],
        "policy_activation_id": row[4], "decision_cutoff_at": row[5],
        "snapshot_hash_contract": row[6], "snapshot_sha256": row[7],
        "exact_inputs": row[8], "persisted_results": row[9],
    }


def main(
        argv: Sequence[str] | None = None,
        connect: Callable[..., object] = psycopg.connect) -> int:
    args = _arguments(argv)
    with connect(args.dsn, autocommit=True) as conn:
        member_id, batch_id = _binding(args, conn)
        output = measure(conn, member_id, batch_id)
    print(json.dumps(
        output, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] Create `tests/unit/test_ppl_offer_measurement.py` with this byte-exact
  synthetic golden. The fake connection proves no DSN, member ID, or local path
  is emitted:

```python
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load():
    path = ROOT / "scripts/measure_ppl_offer_decision.py"
    spec = importlib.util.spec_from_file_location("measure_ppl_offer_decision", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Result:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self):
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if "select id from decision.evaluation_batches" in sql:
            return Result((77,))
        if "select b.contract_version,b.id" in sql:
            return Result((
                "ppl-offer-api-v1", 77, 11, 12, 13,
                "2026-12-01T00:00:00.000000Z", "pg-jsonb-text-v1", "a" * 64,
                {"choice_set": {"choice_set_id": 21}, "results": [{"action": "TEST"}]},
                [{"offer_evaluation_id": 31, "manual_policy_action": "TEST"}],
            ))
        return Result()


def test_synthetic_measurement_stdout_is_byte_exact_and_secret_free(capsys, tmp_path):
    module = _load()
    dsn = "postgresql://synthetic-secret@127.0.0.1/synthetic"
    connection = FakeConnection()
    assert module.main(
        ["--dsn", dsn, "--synthetic-fixture"],
        connect=lambda *args, **kwargs: connection,
    ) == 0
    expected = {
        "contract_version": "ppl-offer-api-v1",
        "decision_cutoff_at": "2026-12-01T00:00:00.000000Z",
        "evaluation_batch_id": 77,
        "exact_inputs": {
            "choice_set": {"choice_set_id": 21},
            "results": [{"action": "TEST"}],
        },
        "formula_version_id": 11,
        "persisted_results": [{
            "offer_evaluation_id": 31,
            "manual_policy_action": "TEST",
        }],
        "policy_activation_id": 13,
        "risk_policy_id": 12,
        "snapshot_hash_contract": "pg-jsonb-text-v1",
        "snapshot_sha256": "a" * 64,
    }
    output = capsys.readouterr()
    assert output.out == json.dumps(
        expected, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    assert output.err == ""
    for secret in (dsn, module.SYNTHETIC_MEMBER_ID, str(tmp_path)):
        assert secret not in output.out + output.err
    sql = "\n".join(statement for statement, _ in connection.statements).lower()
    for forbidden in (
        "get_ppl_offer_comparison", "set_config(", "clock_timestamp(",
        "transaction_timestamp(", "current_timestamp", "now()",
    ):
        assert forbidden not in sql
```

## Task 3A — Step 8: Infrastructure verification and bounded commit

- [ ] Confirm the dispatch evidence records reviewed GO for both Task 1 and Task
  2. If either review is absent, NITS without an accepted correction, or FAIL,
  stop before editing or running Task 3A migrations.
- [ ] Run the exact Task-2 sibling inventory and Task-3 catalog-wide inventory
  together. They are complementary: the first preserves the original private
  helper guarantees while accounting for the new owner-decision writer; the
  second proves comprehensive Task-3 participant coverage and ordering:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_domain.py::test_all_production_sql_reference_writers_are_inventoried_and_ordered \
  db/tests/test_ppl_offer_cutoff.py::test_every_participating_writer_is_discovered_and_lock_ordered \
  -q
```

- [ ] Run after the generic infrastructure implementation and before any owner
  policy values are supplied. The focused ACL selector is explicit even though
  `scripts/db_test.sh` also discovers it:

```bash
scripts/db_test.sh
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_rls_grants.py \
  tests/unit/test_configure_ppl_decision_policy.py \
  tests/unit/test_ppl_offer_measurement.py -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

- [ ] Run the audit-correction probes explicitly before the complete suites:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_evaluation.py \
  -k 'formula_digest or break_even_unit_rounding or measurement_is_stable' -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_domain.py \
  -k 'python_writer or dynamic_sql_exemptions' -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit/test_configure_ppl_decision_policy.py \
  -k 'origin or opener or redirect or digest' -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit/test_ppl_offer_measurement.py -q
```

  Expected: the full-body digest/order/mutation probes, both participating-rule
  rounding probes, all annotation/container/exception/finally/context,
  loop-fixpoint, comprehension-scope, multi-manager, content-independent
  resolver-shape-complete use-driven mutable-SQL-aggregate escape (including
  context-propagated composite/nested lookups, key-slice exclusion, and the
  conservative scalar-wrapper result), sync/async
  parameter-annotation, allowed/forbidden nested-alias, and
  stamp scanner probes, strict origin and two-server redirect no-leak
  probes, owner-output privacy probes, and deterministic persisted-results
  golden all pass.
- [ ] Prove the snapshot barrier, volatility, bounded credential transport,
  deterministic measurement, and all six production approval-digest checks
  from the implemented sources:

```bash
rg -n 'transaction_timestamp\(\)|clock_timestamp\(\)|ppl_reference_(snapshot_lock|created_at)' \
  supabase/migrations/20260717000500_decision_policy.sql \
  supabase/migrations/20260717000600_offer_evaluation.sql
rg -n -U '_ppl_page_context[\s\S]{0,1800}transaction_timestamp\(\)' \
  supabase/migrations/20260717000600_offer_evaluation.sql
rg -n -U 'create function biz\.(get_ppl_scenario_requirements|list_ppl_choice_set_cards|get_ppl_offer_comparison|get_ppl_offer_evidence|get_ppl_revision_history)\([\s\S]{0,220}language plpgsql stable security definer' \
  supabase/migrations/20260717000600_offer_evaluation.sql
rg -n 'def read\(self, size=-1\)|read\(1_048_577\)|read_size.*1_048_577|_expect_hash\(' \
  scripts/configure_ppl_decision_policy.py \
  tests/unit/test_configure_ppl_decision_policy.py
rg -n '_validated_origin|ProxyHandler\(\{\}\)|_RejectRedirects|_http_opener' \
  scripts/configure_ppl_decision_policy.py \
  tests/unit/test_configure_ppl_decision_policy.py
rg -n 'urllib\.request\.urlopen' scripts/configure_ppl_decision_policy.py
rg -n 'persisted_results|_ppl_offer_item|evaluation_batches|offer_evaluations' \
  scripts/measure_ppl_offer_decision.py \
  tests/unit/test_ppl_offer_measurement.py
rg -n 'get_ppl_offer_comparison|set_config\(|clock_timestamp\(|transaction_timestamp\(|current_timestamp|now\(\)' \
  scripts/measure_ppl_offer_decision.py
```

  Expected: no `_ppl_page_context` `transaction_timestamp()` match and no
  STABLE match for any of the five named paged wrappers; the broader timestamp
  output may retain non-pagination transaction cutoffs and must be reviewed by
  purpose. The client output must show the bounded production read, a fake that
  accepts/captures its size, one `_expect_hash` definition, and six production
  call sites (formula+risk create responses plus formula+risk approvals in both
  owner modes). The production client has no global `urlopen` match. The origin
  safety symbols are present. The measurement positive grep shows the sealed
  projection; its forbidden live-RPC/current-time grep has zero matches. Derive
  database and complete-unit collection totals from the fresh runs; do not
  preserve or paste a precomputed pass count into the plan or truth docs.
- [ ] Grep every Task-3 INSERT into a table with a participating default and
  verify production column lists omit `created_at`, `approved_at`,
  `activated_at`, and `booked_at`. Confirmed participant evidence also omits
  `confirmed_at` and receives the shared monotonic default. The sole
  `evaluation_evidence_items.confirmed_at` exception is a ledger row with the
  pinned pair `confirmed_by_member=false, confirmed_at=null`. Other explicit
  timestamp columns may occur only in the budget-locked booking insert and
  synthetic/trusted-admin fixture helpers whose handling is documented:

```bash
rg -n -U 'insert into (decision\.(formula_versions|formula_commission_rules|formula_approvals|risk_policies|risk_action_rules|risk_policy_approvals|policy_pair_activation_events|initial_format_rulings|manual_scenario_sets|manual_scenario_baselines|manual_scenario_values|evaluation_batches|offer_evaluations|evaluation_evidence_items)|biz\.(ppl_owner_decisions|ppl_bookings))[\s\S]{0,650}(created_at|approved_at|activated_at|booked_at)' \
  supabase/migrations/20260717000500_decision_policy.sql \
  supabase/migrations/20260717000600_offer_evaluation.sql
```

- [ ] Pin the inherited receipt→global order and private-helper global→domain
  order, and run the adversarial seal-vs-booking test. With the global lock held
  by a blocker, both command backends must wait on that advisory lock while a
  third connection can still take the target choice row `FOR UPDATE`; after
  release, neither future may end with SQLSTATE `40P01`, `55P03`, or `57014`:

```bash
rg -n -U 'create function app\.ppl_begin_command[\s\S]{0,2200}pg_advisory_xact_lock[\s\S]{0,1800}replay_response[\s\S]{0,350}ppl_reference_snapshot_lock\(\)[\s\S]{0,180}return c' \
  supabase/migrations/20260717000300_ppl_offer_write_path.sql
rg -n -U 'create function decision\.(_record_ppl_manual_scenarios|_seal_ppl_offer_evaluation_at|_assert_ppl_booking_budget)[\s\S]{0,900}ppl_reference_snapshot_lock\(\)[\s\S]{0,900}(for update|pg_advisory_xact_lock)' \
  supabase/migrations/20260717000500_decision_policy.sql \
  supabase/migrations/20260717000600_offer_evaluation.sql
```

- [ ] Run the activation-vs-owner-revocation pin explicitly. Its test-only
  `BEFORE INSERT` advisory barrier stops activation after approval validation
  while preserving its transaction locks. The OWNER2 revocation backend must
  report the activation PID as its blocker and must not finish before the
  barrier is released; both workers have bounded statement/future waits and
  the blocker/trigger/function are cleaned in `finally`. After release,
  activation commits first and revocation may commit, so the activation event
  exists while `_active_ppl_policy()` correctly closes again:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_decision_policy.py::test_activation_holds_approver_membership_until_activation_commit \
  -q
```

- [ ] Run the focused executable concurrency/history pins explicitly: the two
  choice-card tests use the same public read/write surface; the import test
  calls the production `run_import` lock helpers; and the history tests cover
  both persisted scenario and nullable `missing_scenario` shapes:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_evaluation.py \
  -k 'choice_card or import_global_first_order or missing_scenario or comparison_and_history' \
  -q
```

- [ ] Independently review money math, every action branch, approval digest,
  cutoff selectors, snapshot/hash, budget concurrency, RLS/ACL, and R-DATA.
- [ ] Update `ARCHITECTURE.md` with command-backed facts and the actual Task-3A
  verification stamp. Make all of these truth corrections in the same change:

  1. Point the evidence-chain function symbol, hash-chain fence, and
     `trust.evidence` write-site row to the currently executed
     `create or replace trust.evidence_chain` body in
     `20260717000600_offer_evaluation.sql`; cite the original trigger install at
     `20260702000600_trust_evidence.sql` separately, never as the current body.
  2. Call the Task-3 cursor a **canonical SHA-256-digest-bound cursor (not an
     authenticated signature)**. State that it binds the surface/filter digest,
     validates canonical base64url/JSON/timestamps, and reuses the first-page
     stamp on later pages; cite the implemented encode/decode/page-context body.
  3. Replace every “six active-member/member reads” claim with **one
     authenticated capability probe plus five active-member paged reads**.
     `get_ppl_decision_capabilities` intentionally reports closed
     `nonmember`/`revoked` state without `require_active_member`; the role grant
     still covers all six read signatures. Correct the slice summary, symbol
     row, read fence, and public-interface inventory.
  4. Describe `measure_ppl_offer_decision.py` as a **privileged persisted
     batch/result measurement** over immutable sealed batch/evaluation sources,
     not a read-RPC measurement. Refresh the performance section to count both
     committed measurement instruments after this task lands.
  5. Re-derive database and full-unit totals from the fresh commands above and
     update both Last-verified stamps to the actual reviewed Task-3A commit/worktree
     truth. Use `rg -n` on the final migrations to refresh every line anchor.
- [ ] Stage only the named Task-3A files. The formula document, `data/`, owner
  private values, approval receipts, and activation data MUST be absent:

```bash
env -u GIT_INDEX_FILE git add \
  supabase/migrations/20260717000500_decision_policy.sql \
  supabase/migrations/20260717000600_offer_evaluation.sql \
  scripts/configure_ppl_decision_policy.py \
  tests/unit/test_configure_ppl_decision_policy.py \
  db/tests/test_ppl_offer_domain.py \
  db/tests/test_ppl_decision_policy.py db/tests/test_ppl_offer_evaluation.py \
  db/tests/test_ppl_offer_cutoff.py scripts/measure_ppl_offer_decision.py \
  tests/unit/test_ppl_offer_measurement.py db/tests/test_rls_grants.py ARCHITECTURE.md
env -u GIT_INDEX_FILE git diff --cached --exit-code -- \
  docs/domain/ppl-financial-formula-v1.md data
env -u GIT_INDEX_FILE git diff --cached --name-only
env -u GIT_INDEX_FILE git diff --cached --check
env -u GIT_INDEX_FILE git commit \
  -m "feat(decision): add fail-closed PPL engine infrastructure"
```

- [ ] Obtain independent verification over the exact Task-3A commit. If it
  returns NITS/FAIL, correct only Task-3A files, amend the same local commit,
  rerun the complete Task-3A suite, and re-review the new exact SHA until GO.

Stop after the reviewed local Task-3A commit. Do not push/merge, author the
formula document, prepare owner private values, call approval/activation RPCs,
or begin Task 4.

## Task 3B — Step 9: Reviewed formula commit, authorized operations, and manual truth commit

- [ ] Enter only after both Gate B and Gate C are durably recorded and the exact
  Task-3A commit has independent GO. Re-read the rulings and confirm that they
  fit the closed formula-kind allowlist; otherwise stop for a separate
  design/API/plan change.
- [ ] Author `docs/domain/ppl-financial-formula-v1.md` with the exact sections in
  the Gate data/activation protocol above. Use symbols and synthetic examples
  only. Compute and record its exact byte hash without placing owner private
  values in the document:

```bash
shasum -a 256 docs/domain/ppl-financial-formula-v1.md
env -u GIT_INDEX_FILE git diff --check -- \
  docs/domain/ppl-financial-formula-v1.md
```

- [ ] Stage only the formula document and create the separate local Task-3B
  tracked commit. The commit itself does not authorize policy writes:

```bash
env -u GIT_INDEX_FILE git add \
  docs/domain/ppl-financial-formula-v1.md
env -u GIT_INDEX_FILE git diff --cached --name-only
env -u GIT_INDEX_FILE git diff --cached --check
env -u GIT_INDEX_FILE git commit \
  -m "docs(decision): bind approved PPL financial formula"
```

- [ ] Independently verify the exact Task-3B formula-document commit against
  both recorded rulings. If it is not GO, amend and re-review that same local
  docs commit; do not proceed to private configuration.
- [ ] Prepare the two exact owner-operation inputs only at
  `data/ppl-decision-policy-owner1.json` (`create_and_approve`) and
  `data/ppl-decision-policy-owner2.json` (`approve_and_activate`). Confirm both
  are ignored and absent from the index:

  In a disposable local database at the exact reviewed migrations, load each
  ignored JSON without printing it and execute these bound-parameter queries:

```python
formula_digest = conn.execute(
    "select decision._formula_contract_digest(%s::jsonb)",
    (json.dumps(owner1["formula"], ensure_ascii=False,
                separators=(",", ":")),),
).fetchone()[0]
risk_digest = conn.execute(
    "select decision._risk_policy_digest(%s::jsonb)",
    (json.dumps(owner1["risk"], ensure_ascii=False,
                separators=(",", ":")),),
).fetchone()[0]
```

  Record both only in approved private evidence and place the same independently
  reviewed values in each packet's `formula_rule_set_sha256` and
  `risk_policy_sha256`. Never print or commit the body or either private digest.

```bash
env -u GIT_INDEX_FILE git check-ignore -v \
  data/ppl-decision-policy-owner1.json \
  data/ppl-decision-policy-owner2.json
env -u GIT_INDEX_FILE git diff --cached --exit-code -- data
```

- [ ] Run the full Task-3A suite again and the private Gate-B/C owner-value
  acceptance packet in the approved private environment. Record its GO in
  private evidence. This permits only the exact reviewed digests; it does not
  permit SQL edits or activation.
- [ ] Obtain separate explicit owner authorization for operations. With the
  first owner's token, run `create_and_approve`. Bind only the returned version
  IDs into the second private input; both packets must already contain the
  same independently reviewed expected formula/risk digests, and owner 2 must
  compare rather than copy server values. A mismatch in either create response
  stops before the first approval. With the second distinct active owner's
  token, run `approve_and_activate`. Load `PPL_SUPABASE_URL` and
  `PPL_SUPABASE_ANON_KEY` through the approved private operator environment;
  let the script prompt separately for each owner's access token so no token is
  present in shell history:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python \
  scripts/configure_ppl_decision_policy.py \
  --input data/ppl-decision-policy-owner1.json \
  --supabase-url "$PPL_SUPABASE_URL"
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python \
  scripts/configure_ppl_decision_policy.py \
  --input data/ppl-decision-policy-owner2.json \
  --supabase-url "$PPL_SUPABASE_URL"
```

- [ ] Independently verify the two distinct active-owner approval digests and
  the exact activation event in private evidence. Confirm tracked source,
  migrations, tests, and `ARCHITECTURE.md` are unchanged by Task-3B operations.
- [ ] Immediately after that private activation verification, execute the
  separate Task-3B manual-truth task. Replace—not append beside—Task 2 prose
  that says the calculation/risk/decision surfaces are categorically
  unavailable. Keep the wording state-neutral because runtime activation can
  later change and the manual is not activation evidence. It must include this
  literal feature row and paragraph (no private IDs, hashes, rates, thresholds,
  receipts, or owner references):

```text
| PPL 제안 비교·판단 | **[개발 중]** · 데이터베이스 계산·위험 판단 기반은 구현되어 있으며 승인된 정책 쌍의 런타임 활성 상태에서만 사용 가능; 비교 화면과 앱 화면은 **[예정]** |

PPL 계산·위험 판단의 현재 사용 가능 여부는 `get_ppl_decision_capabilities` 응답의 `feature_status`로 확인합니다. 코드·문서·정책 행이 존재한다는 사실만으로 활성화를 뜻하지 않으며, 이 문서는 현재 활성 상태의 증거가 아닙니다. 활성 상태에서는 시나리오 기록, 봉인 계산, 비교·근거·이력 조회와 소유자 결정 기록을 데이터베이스 경계에서 사용할 수 있지만, 비교 화면·앱 UI·채팅·자동 추천은 아직 사용할 수 없습니다.
```

  Update Promise 4 and the decision digest in place so they retain the two
  legacy owner writes, five Task-2 owner writes, and two Task-2 member reads,
  then add the exact 15 Task-3 fixed RPCs from `PUBLIC_TASK3_DEFINERS`, grouped
  as owner-only policy/scenario/seal/decision operations, one authenticated
  capability probe, and five active-member paged reads. Do not describe any
  Task-3 private helper or table as a client surface. Remove all stale matches
  that say the Task-3 database engine itself is unavailable; retain the clear
  statement that UI/chat/recommendation remains unavailable.
- [ ] Verify the manual semantics and ensure the tracked diff contains no
  private operation material:

```bash
rg -n 'get_ppl_decision_capabilities|feature_status|정책 쌍|봉인 계산|비교 화면|앱 UI|채팅|자동 추천' \
  docs/MANUAL.md
rg -n '계산식 승인.*아직 사용할 수 없습니다|위험 정책 활성화.*아직 사용할 수 없습니다|계산 엔진.*아직 사용할 수 없습니다' \
  docs/MANUAL.md
env -u GIT_INDEX_FILE git diff --check -- docs/MANUAL.md
env -u GIT_INDEX_FILE git diff -- docs/MANUAL.md
```

  Expected: the first search shows the state-neutral capability language; the
  stale-unavailable search has no matches; UI/chat/recommendation remain
  explicitly unavailable. Review the diff for accidental private values.
- [ ] Stage only `docs/MANUAL.md`, create one local commit for this reviewed
  post-operation truth task, and independently verify that exact commit. A
  FAIL/NITS correction amends only this manual commit and repeats review:

```bash
env -u GIT_INDEX_FILE git add docs/MANUAL.md
env -u GIT_INDEX_FILE git diff --cached --name-only
env -u GIT_INDEX_FILE git diff --cached --check
env -u GIT_INDEX_FILE git commit \
  -m "docs(manual): describe runtime-gated PPL decision capability"
```

## Completion checklist

### Task 3A committed GO

- [ ] Task 1 and Task 2 each had reviewed GO before dispatch.
- [ ] The focused ACL regression and complete Task-3A suite pass.
- [ ] The exact 15 public RPC signatures are the complete Task-3-scoped
  authenticated execute allowlist. Existing Task-2 and legacy grants remain
  separately pinned by their own ACL tests; Task 4 is not installed or implied
  by this count. Anon executes none of the 15 and authenticated executes no
  Task-3 private helper.
- [ ] All 16 Task-3 relations have RLS enabled. The 14 private `decision`
  tables expose zero authenticated/anon privilege and zero client policy; the
  two `biz` tables expose exactly authenticated `SELECT`, zero other
  authenticated privilege, zero anon privilege, and only the exact
  `read_active_member` SELECT policy using `app.is_active_member()`.
- [ ] All 16 new sequences expose zero authenticated/anon privilege as pinned
  by `db/tests/test_rls_grants.py`.
- [ ] Exactly one reviewed local Task-3A commit contains only the named
  infrastructure files and excludes the formula document, private owner
  values/configuration, approval receipts, and activation data.
- [ ] No push, merge, Task-3B operation, or Task-4 work occurred.

### Task 3B committed and operational GO

- [ ] Both Gate B and Gate C rulings are durable and match the closed engine.
- [ ] The formula document contains only symbols/synthetic examples and has its
  own independently reviewed local commit.
- [ ] Both owner input files and all operation receipts remain gitignored and
  absent from commits/logs.
- [ ] The private acceptance packet is GO for the exact formula/risk digests.
- [ ] Two distinct current active owners approved those exact digests, and a
  separate explicit operations authorization preceded activation.
- [ ] Independent verification confirms the exact activation evidence and no
  Task-3A source/trust/concurrency drift.
- [ ] Immediately after activation verification, `docs/MANUAL.md` received its
  own state-neutral, independently reviewed local truth commit; it exposes no
  private values and still marks UI/chat/recommendation unavailable.
- [ ] Task 3 as a whole is GO; stop before push/merge or Task 4.

## Appendix A — Task-3 read RPC patch

Task 3 reports `initial_format_status=owner_ruling_required` until two current
active owners record the same Gate-D status, digest, and ruling reference through
`record_ppl_initial_format_ruling`. The capability derives `manual_only` or
`manual_csv_xlsx` from those immutable private rows; Task 4 never substitutes
source text for runtime state. Scenario mode, counterfactual method, and input
scale are not substitution tokens: the read body selects them from the policy
activation as of the cursor snapshot while rechecking that both immutable
digests still have two current active-owner approvals. A successor activated
after that snapshot cannot mix formula rows into a later page. Cursor
encode/decode remains Task-3-local, but first-page snapshot creation and every
participating immutable timestamp default intentionally consume Task 2's one
shared lock/stamp pair. Later cursor pages do not reacquire that lock.
They retain the frozen API §3 check
`snapshot_at <= transaction_timestamp()` for the new page transaction.

```sql
create function decision._ppl_cursor_encode(
  p_surface text,p_filters jsonb,p_snapshot timestamptz,
  p_last_created timestamptz,p_last_id bigint
) returns text language plpgsql immutable strict
set search_path=pg_catalog,pg_temp as $$
declare body jsonb; raw bytea; encoded text;
begin
  body:=jsonb_build_object(
    'filter_sha256',encode(public.digest(convert_to(p_filters::text,'UTF8'),'sha256'),'hex'),
    'last_created_at',to_char(p_last_created at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'last_id',p_last_id,
    'snapshot_at',to_char(p_snapshot at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'surface',p_surface,'v',1);
  raw:=convert_to(body::text,'UTF8');
  encoded:=replace(translate(replace(encode(raw,'base64'),E'\n',''),'+/','-_'),'=','');
  return 'ppl1.'||encoded||'.'||encode(public.digest(raw,'sha256'),'hex');
end $$;

create function decision._ppl_cursor_decode(
  p_cursor text,p_surface text,p_filters jsonb
) returns jsonb language plpgsql stable strict
set search_path=decision,app,pg_catalog,pg_temp as $$
declare parts text[]; encoded text; raw bytea; body jsonb;
        snapshot_value timestamptz; last_created_value timestamptz;
begin
  parts:=string_to_array(p_cursor,'.');
  if cardinality(parts)<>3 or parts[1]<>'ppl1' or
     parts[2]!~'^[A-Za-z0-9_-]+$' or parts[3]!~'^[0-9a-f]{64}$' then
    perform app.raise_ppl_error('PPL_INVALID_CURSOR','커서 형식이 올바르지 않습니다.','/after');
  end if;
  encoded:=translate(parts[2],'-_','+/')||repeat('=',(4-length(parts[2])%4)%4);
  begin raw:=decode(encoded,'base64'); body:=convert_from(raw,'UTF8')::jsonb;
  exception when others then
    perform app.raise_ppl_error('PPL_INVALID_CURSOR','커서 형식이 올바르지 않습니다.','/after');
  end;
  if replace(translate(
       replace(encode(raw,'base64'),E'\n',''),'+/','-_'),'=','')<>parts[2] or
     encode(public.digest(raw,'sha256'),'hex')<>parts[3] or
     convert_to(body::text,'UTF8')<>raw or jsonb_typeof(body)<>'object' or
     (select array_agg(key order by key) from jsonb_object_keys(body) key) <>
       array['filter_sha256','last_created_at','last_id','snapshot_at','surface','v'] or
     body->'v'<>'1'::jsonb or body->>'surface'<>p_surface or
     jsonb_typeof(body->'filter_sha256')<>'string' or
     jsonb_typeof(body->'surface')<>'string' or
     jsonb_typeof(body->'last_id')<>'number' or
     jsonb_typeof(body->'last_created_at')<>'string' or
     jsonb_typeof(body->'snapshot_at')<>'string' or
     body->>'filter_sha256'<>encode(public.digest(convert_to(p_filters::text,'UTF8'),'sha256'),'hex') then
    perform app.raise_ppl_error('PPL_INVALID_CURSOR','커서가 요청과 일치하지 않습니다.','/after');
  end if;
  begin
    perform app.ppl_int64(body,'last_id','/after',false);
    snapshot_value:=app.ppl_timestamp(body,'snapshot_at','/after',false);
    last_created_value:=app.ppl_timestamp(
      body,'last_created_at','/after',false);
    if snapshot_value>transaction_timestamp() or
       last_created_value>snapshot_value then
      raise exception 'invalid cursor timestamp';
    end if;
  exception when others then
    perform app.raise_ppl_error(
      'PPL_INVALID_CURSOR','커서가 요청과 일치하지 않습니다.','/after');
  end;
  return body;
end $$;

create function biz.get_ppl_decision_capabilities() returns jsonb
language plpgsql stable security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare actor uuid; member app.members%rowtype;
        active decision.policy_pair_activation_events%rowtype;
        member_state text; readable boolean:=false; mutable boolean:=false;
        format_status text;
begin
  actor:=auth.uid();
  select * into member from app.members where user_id=actor;
  if not found then member_state:='nonmember';
  elsif not member.active then member_state:='revoked';
  else member_state:=member.role; readable:=true; mutable:=member.role='owner'; end if;
  if readable then
    select * into active from decision._active_ppl_policy();
    select r.format_status into format_status
      from decision.initial_format_rulings r
      join app.members m on m.user_id=r.approved_by
     where m.active and m.role='owner'
     group by r.format_status,r.ruling_sha256,r.ruling_ref
    having count(distinct r.approved_by)=2
     order by max(r.approved_at) desc,max(r.id) desc limit 1;
  end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'contract_version','ppl-offer-api-v1',
    'feature_status',case when active.id is null then 'policy_inactive' else 'active' end,
    'member_state',member_state,'can_read',readable,'can_mutate',mutable,
    'can_approve_policy',mutable,
    'active_formula_version_id',case when readable then active.formula_version_id else null end,
    'active_risk_policy_id',case when readable then active.risk_policy_id else null end,
    'active_policy_activation_id',case when readable then active.id else null end,
    'initial_format_status',coalesce(format_status,'owner_ruling_required')),
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function decision._ppl_page_context(
  p_request jsonb,p_surface text,p_filters jsonb
) returns jsonb language plpgsql volatile security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare after_value text; decoded jsonb; snapshot_value timestamptz;
begin
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error('PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  perform app.ppl_integer(p_request,'limit','',false,1,50);
  after_value:=app.ppl_nullable_text(p_request,'after','',null,4096);
  if after_value is null then
    snapshot_value:=app.ppl_reference_created_at();
    return jsonb_build_object('snapshot_at',to_char(snapshot_value at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),'last_created_at',null,'last_id',null);
  end if;
  decoded:=decision._ppl_cursor_decode(after_value,p_surface,p_filters);
  return jsonb_build_object('snapshot_at',decoded->>'snapshot_at',
    'last_created_at',decoded->>'last_created_at','last_id',(decoded->>'last_id')::bigint);
end $$;

create function decision._ppl_utc(p_value timestamptz) returns text
language sql immutable strict set search_path=pg_catalog,pg_temp as $$
  select to_char(p_value at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
$$;
create function decision._ppl_decimal(p_value numeric) returns text
language sql immutable set search_path=pg_catalog,pg_temp as $$
  select case when p_value is null then null
    when position('.' in p_value::text)=0 then p_value::text
    else coalesce(nullif(rtrim(rtrim(p_value::text,'0'),'.'),'-0'),'0') end
$$;
```

Each paged function below repeats the same literal page accumulator. This is
intentional: a static branch is auditable and no dynamic SQL/projection exists.

```sql
create function biz.get_ppl_scenario_requirements(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer;
        active decision.policy_pair_activation_events%rowtype;
        choice_revision bigint;
        offer_revision bigint; items jsonb; next_cursor text; n integer;
        boundary_at timestamptz; boundary_id bigint; label text;
        scenario_mode_value text; counterfactual_method_value text;
        scenario_input_scale_value integer;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','choice_set_revision_id','offer_revision_id','limit','after'],'');
  choice_revision:=app.ppl_int64(p_request,'choice_set_revision_id','',false);
  offer_revision:=app.ppl_int64(p_request,'offer_revision_id','',false);
  if not exists(
    select 1 from biz.ppl_offer_revisions o
    join biz.ppl_offer_options x on x.id=o.option_id
    join biz.ppl_choice_set_revisions c
      on c.id=choice_revision and c.choice_set_id=x.choice_set_id
     where o.id=offer_revision) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','제안과 선택 개정의 범위가 일치하지 않습니다.',
      '/offer_revision_id');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_scenario_requirements',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  select * into active from decision.approved_policy_activation_as_of(snap);
  if active.id is null then
    return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
      'feature_status','policy_inactive','formula_version_id',null,'formula_label',null,
      'scenario_mode',null,'counterfactual_method',null,
      'scenario_input_scale',null,'snapshot_at',page->>'snapshot_at','items','[]'::jsonb,
      'next_cursor',null),'warnings','[]'::jsonb);
  end if;
  select version_label,scenario_mode,counterfactual_method,scenario_input_scale
    into label,scenario_mode_value,counterfactual_method_value,
         scenario_input_scale_value
    from decision.formula_versions where id=active.formula_version_id;
  with candidates as (
    select coalesce(t.created_at,r.created_at) sort_at,
      coalesce(t.id,r.id) sort_id,
      jsonb_build_object('target_id',case when scenario_mode_value='target_lines' then t.id else null end,
        'slot_id',case when scenario_mode_value='target_lines' then t.slot_id else null end,
        'rule_id',r.id,'commission_model',r.commission_model,'formula_kind',r.formula_kind,
        'metric_code',r.metric_code,'unit_code',r.unit_code,'scale',r.scale,
        'rounding_mode',r.rounding_mode,'rounding_point',r.rounding_point,
        'input_allowed',true,'blocked_reason_code',null) item
    from decision.formula_commission_rules r
    left join biz.ppl_choice_set_targets t on scenario_mode_value='target_lines'
      and t.choice_set_revision_id=choice_revision
    left join biz.broadcast_slots s on s.id=t.slot_id
    where r.formula_version_id=active.formula_version_id
      and ((scenario_mode_value='direct_campaign_contribution'
             and r.formula_kind='direct_campaign_contribution') or
           (scenario_mode_value='target_lines' and
             r.commission_model=coalesce(s.commission_model,t.commission_model_assumption)))
      and coalesce(t.created_at,r.created_at)<=snap
      and (last_at is null or (coalesce(t.created_at,r.created_at),coalesce(t.id,r.id))<(last_at,last_id))
    order by sort_at desc,sort_id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_scenario_requirements',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'feature_status','active','formula_version_id',active.formula_version_id,
    'formula_label',label,'scenario_mode',scenario_mode_value,
    'counterfactual_method',counterfactual_method_value,
    'scenario_input_scale',scenario_input_scale_value,
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
```

```sql
create function biz.list_ppl_choice_set_cards(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; items jsonb; next_cursor text; n integer;
        boundary_at timestamptz; boundary_id bigint; statuses text[];
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array['schema_version','statuses','limit','after'],'');
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  if p_request->'statuses'<>'null'::jsonb then
    if jsonb_typeof(p_request->'statuses')<>'array' then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','상태 필터가 올바르지 않습니다.','/statuses');
    end if;
    if jsonb_array_length(p_request->'statuses')>10 or exists(
         select 1 from jsonb_array_elements(p_request->'statuses') item
          where jsonb_typeof(item)<>'string') then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','상태 필터가 올바르지 않습니다.','/statuses');
    end if;
    select coalesce(array_agg(value order by ordinality),'{}'::text[]) into statuses
      from jsonb_array_elements_text(p_request->'statuses')
           with ordinality item(value,ordinality);
    if statuses is distinct from (
         select coalesce(array_agg(distinct value order by value),'{}'::text[])
           from unnest(statuses) value) or
       exists(select 1 from unnest(statuses) value where value not in
         ('opened','revised','evaluating','negotiating','awaiting_info','declined',
          'booked','expired','cancelled','reopened')) then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','상태 필터가 올바르지 않습니다.','/statuses');
    end if;
  end if;
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'list_ppl_choice_set_cards',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  with heads as (
    select r.* from biz.ppl_choice_set_revisions r
    where r.created_at<=snap and not exists(
      select 1 from biz.ppl_choice_set_revisions s
       where s.supersedes_id=r.id and s.created_at<=snap)
  ), candidates as (
    select h.created_at sort_at,h.id sort_id,
      jsonb_build_object(
        'choice_set_id',c.id,'choice_set_revision_id',h.id,
        'choice_set_key',c.choice_set_key,'title',h.title,'vendor_id',c.vendor_id,
        'vendor_revision_id',v.id,'vendor_name_ko',v.name_ko,
        'product_id',c.product_id,'product_name_ko',p.name_ko,
        'objective',h.objective,'lifecycle_status',ev.event_type,
        'option_count',(select count(*) from biz.ppl_offer_options o
                         where o.choice_set_id=c.id and o.created_at<=snap),
        'latest_batch_id',batch.id,
        'latest_manual_policy_action',batch.manual_policy_action,
        'latest_owner_action',od.owner_action,
        'decision_deadline',case when h.decision_deadline is null then null
          else decision._ppl_utc(h.decision_deadline) end,
        'created_at',decision._ppl_utc(h.created_at)) item
    from heads h join biz.ppl_choice_sets c on c.id=h.choice_set_id
    join biz.products p on p.id=c.product_id
    join lateral (select r.* from biz.vendor_revisions r
      where r.vendor_id=c.vendor_id and r.created_at<=snap and not exists(
        select 1 from biz.vendor_revisions s where s.supersedes_id=r.id
          and s.created_at<=snap) order by r.created_at desc,r.id desc limit 1) v on true
    join lateral (select e.* from biz.ppl_choice_set_events e
      where e.choice_set_id=c.id and e.created_at<=snap
      order by e.created_at desc,e.id desc limit 1) ev on true
    left join lateral (select b.id,(select case
        when count(distinct x.manual_policy_action)=1
          then max(x.manual_policy_action)
        else 'NEEDS_INFO' end
      from decision.offer_evaluations x
      where x.evaluation_batch_id=b.id) manual_policy_action
      from decision.evaluation_batches b where b.choice_set_id=c.id and b.created_at<=snap
      order by b.created_at desc,b.id desc limit 1) batch on true
    left join lateral (select d.owner_action from biz.ppl_owner_decisions d
      where d.evaluation_batch_id=batch.id and d.created_at<=snap
      order by d.created_at desc,d.id desc limit 1) od on true
    where (statuses is null or ev.event_type=any(statuses))
      and (last_at is null or (h.created_at,h.id)<(last_at,last_id))
    order by h.created_at desc,h.id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'list_ppl_choice_set_cards',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
```

```sql
create function biz.get_ppl_offer_comparison(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; batch_id bigint; batch decision.evaluation_batches%rowtype;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; owner_decision jsonb; stale_value boolean;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','evaluation_batch_id','limit','after'],'');
  batch_id:=app.ppl_int64(p_request,'evaluation_batch_id','',false);
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_offer_comparison',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  select * into batch from decision.evaluation_batches where id=batch_id;
  if not found then
    perform app.raise_ppl_error(
      'PPL_NOT_FOUND','평가 묶음을 찾을 수 없습니다.','/evaluation_batch_id');
  end if;
  stale_value:=not exists(
      select 1 from decision.choice_revision_as_of(batch.choice_set_id,snap) h
       where h.id=batch.choice_set_revision_id)
    or not exists(select 1 from decision.approved_policy_activation_as_of(snap) a
                  where a.id=batch.policy_activation_id
                    and a.formula_version_id=batch.formula_version_id
                    and a.risk_policy_id=batch.risk_policy_id)
    or exists(select 1 from decision.offer_evaluations e
              where e.evaluation_batch_id=batch_id and (
                not exists(
                  select 1 from decision.offer_revision_as_of(e.option_id,snap) h
                  join biz.ppl_offer_options o on o.id=h.option_id
                   where h.id=e.offer_revision_id
                     and o.choice_set_id=batch.choice_set_id) or
                not (
                  (e.scenario_set_id is not null and exists(
                    select 1 from decision.manual_scenario_sets s
                     where s.id=e.scenario_set_id
                       and s.offer_revision_id=e.offer_revision_id
                       and s.formula_version_id=batch.formula_version_id)) or
                  (e.scenario_set_id is null and
                   e.manual_policy_action='NEEDS_INFO' and
                   e.missing_fields @> '[{"code":"missing_scenario"}]'::jsonb)
                )));
  select jsonb_build_object('owner_decision_id',d.id,'owner_action',d.owner_action,
    'reason',d.reason,'created_at',decision._ppl_utc(d.created_at),
    'booking',case when k.id is null then null else jsonb_build_object(
      'booking_id',k.id,'booking_mode',k.booking_mode,
      'created_at',decision._ppl_utc(k.booked_at)) end)
    into owner_decision from biz.ppl_owner_decisions d
    left join biz.ppl_bookings k on k.owner_decision_id=d.id
  where d.evaluation_batch_id=batch_id and d.created_at<=snap
   order by d.created_at desc,d.id desc limit 1;
  with candidates as (
    select e.created_at sort_at,e.id sort_id,
           decision._ppl_offer_item(e.id) item
    from decision.offer_evaluations e
    where e.evaluation_batch_id=batch_id and e.created_at<=snap
      and (last_at is null or (e.created_at,e.id)<(last_at,last_id))
    order by e.created_at desc,e.id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_offer_comparison',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'evaluation_batch_id',batch.id,'choice_set_id',batch.choice_set_id,
    'choice_set_revision_id',batch.choice_set_revision_id,
    'formula_version_id',batch.formula_version_id,'risk_policy_id',batch.risk_policy_id,
    'policy_activation_id',batch.policy_activation_id,
    'decision_cutoff_at',decision._ppl_utc(batch.decision_cutoff_at),
    'snapshot_sha256',batch.snapshot_sha256,
    'snapshot_hash_contract',batch.snapshot_hash_contract,
    'evidence_mode',batch.evidence_mode,'stale',stale_value,
    'owner_decision',owner_decision,'snapshot_at',page->>'snapshot_at',
    'items',items,'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
```

```sql
create function biz.get_ppl_offer_evidence(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; batch_id bigint; section_value text;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','evaluation_batch_id','section','limit','after'],'');
  batch_id:=app.ppl_int64(p_request,'evaluation_batch_id','',false);
  if jsonb_typeof(p_request->'section')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','증거 섹션이 올바르지 않습니다.','/section');
  end if;
  section_value:=p_request->>'section';
  if section_value not in ('input_bindings','constraints','scenarios','ledger') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','증거 섹션이 올바르지 않습니다.','/section');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_offer_evidence',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  if not exists(select 1 from decision.evaluation_batches where id=batch_id) then
    perform app.raise_ppl_error('PPL_NOT_FOUND','평가 묶음을 찾을 수 없습니다.','/evaluation_batch_id');
  end if;
  with candidates as (
    select e.created_at sort_at,e.id sort_id,jsonb_build_object(
      'id',e.id,'kind',e.kind,'revision_id',e.revision_id,'scope_id',e.scope_id,
      'code',e.code,'value_text',e.value_text,'source_ref',e.source_ref,
      'confirmed_by_member',e.confirmed_by_member,
      'confirmed_at',case when e.confirmed_at is null then null
                          else decision._ppl_utc(e.confirmed_at) end,
      'content_sha256',e.content_sha256,'chain_hash',e.chain_hash,
      'created_at',decision._ppl_utc(e.created_at)) item
    from decision.evaluation_evidence_items e
    where e.evaluation_batch_id=batch_id and e.section=section_value
      and e.created_at<=snap
      and (last_at is null or (e.created_at,e.id)<(last_at,last_id))
    order by e.created_at desc,e.id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_offer_evidence',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'evaluation_batch_id',batch_id,'section',section_value,
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
```

```sql
create function biz.get_ppl_revision_history(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; entity_id bigint; entity_type text;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','entity_type','entity_id','limit','after'],'');
  entity_id:=app.ppl_int64(p_request,'entity_id','',false);
  if jsonb_typeof(p_request->'entity_type')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','이력 엔터티가 올바르지 않습니다.','/entity_type');
  end if;
  entity_type:=p_request->>'entity_type';
  if entity_type not in ('vendor','choice_set','offer','scenario','evaluation',
                         'owner_decision','booking') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','이력 엔터티가 올바르지 않습니다.','/entity_type');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_revision_history',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  with all_rows as (
    select r.id,r.created_at,r.revision_no,r.supersedes_id,
      r.revision_reason reason,case when r.active then 'active' else 'inactive' end state,
      r.source_ref,null::text snapshot_sha256,
      exists(select 1 from app.members m where m.user_id=r.created_by) created_by_member
    from biz.vendor_revisions r where entity_type='vendor' and r.vendor_id=entity_id
    union all
    select r.id,r.created_at,r.revision_no,r.supersedes_id,
      revision_event.reason,latest_event.event_type,
      r.source_ref,null,exists(select 1 from app.members m where m.user_id=r.created_by)
    from biz.ppl_choice_set_revisions r
    join lateral (
      select e.reason from biz.ppl_choice_set_events e
       where e.choice_set_revision_id=r.id
         and e.event_type in ('opened','revised','reopened')
         and e.created_at<=snap
       order by e.created_at asc,e.id asc limit 1
    ) revision_event on true
    join lateral (
      select e.event_type from biz.ppl_choice_set_events e
       where e.choice_set_revision_id=r.id and e.created_at<=snap
       order by e.created_at desc,e.id desc limit 1
    ) latest_event on true
    where entity_type='choice_set' and r.choice_set_id=entity_id
    union all
    select r.id,r.created_at,r.revision_no,r.supersedes_id,r.revision_reason,r.state,
      r.source_ref,null,exists(select 1 from app.members m where m.user_id=r.created_by)
    from biz.ppl_offer_revisions r where entity_type='offer' and r.option_id=entity_id
    union all
    select s.id,s.created_at,1::integer,null::bigint,s.confirmation_reason,'confirmed',
      null::text,null::text,exists(select 1 from app.members m where m.user_id=s.created_by)
    from decision.manual_scenario_sets s where entity_type='scenario' and s.id=entity_id
    union all
    select b.id,b.created_at,null::integer,null::bigint,'sealed evaluation',
      case when exists(
                   select 1 from decision.choice_revision_as_of(b.choice_set_id,snap) h
                    where h.id=b.choice_set_revision_id)
                 and exists(
                      select 1 from decision.approved_policy_activation_as_of(snap) a
                        where a.id=b.policy_activation_id
                          and a.formula_version_id=b.formula_version_id
                          and a.risk_policy_id=b.risk_policy_id)
                 and not exists(
                   select 1 from decision.offer_evaluations x
                    where x.evaluation_batch_id=b.id and (
                      not exists(
                        select 1 from decision.offer_revision_as_of(x.option_id,snap) h
                        join biz.ppl_offer_options o on o.id=h.option_id
                         where h.id=x.offer_revision_id
                           and o.choice_set_id=b.choice_set_id) or
                      not (
                        (x.scenario_set_id is not null and exists(
                          select 1 from decision.manual_scenario_sets s
                           where s.id=x.scenario_set_id
                             and s.offer_revision_id=x.offer_revision_id
                             and s.formula_version_id=b.formula_version_id))
                        or
                        (x.scenario_set_id is null
                         and x.manual_policy_action='NEEDS_INFO'
                         and x.missing_fields @>
                           '[{"code":"missing_scenario"}]'::jsonb))))
           then 'sealed' else 'stale' end,
      null::text,b.snapshot_sha256,
      exists(select 1 from app.members m where m.user_id=b.created_by)
    from decision.evaluation_batches b where entity_type='evaluation' and b.id=entity_id
    union all
    select d.id,d.created_at,null::integer,null::bigint,d.reason,d.owner_action,
      null::text,null::text,exists(select 1 from app.members m where m.user_id=d.created_by)
    from biz.ppl_owner_decisions d where entity_type='owner_decision' and d.id=entity_id
    union all
    select k.id,k.booked_at,null::integer,null::bigint,'booking recorded','booked',
      null::text,null::text,exists(select 1 from app.members m where m.user_id=k.booked_by)
    from biz.ppl_bookings k where entity_type='booking' and k.id=entity_id
  ), candidates as (
    select created_at sort_at,id sort_id,jsonb_build_object(
      'id',id,'revision_no',revision_no,'supersedes_id',supersedes_id,
      'reason',reason,'state',state,'source_ref',source_ref,
      'snapshot_sha256',snapshot_sha256,'created_at',decision._ppl_utc(created_at),
      'created_by_member',created_by_member) item
    from all_rows where created_at<=snap
      and (last_at is null or (created_at,id)<(last_at,last_id))
    order by created_at desc,id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_revision_history',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'entity_type',entity_type,'entity_id',entity_id,
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
      v_error_sqlstate text; v_error_message text;
      v_error_detail text; v_error_hint text;
      v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
        v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
        v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
        v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
      perform app.ppl_rethrow_or_redact(
        v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke all on function decision._active_ppl_policy(),
  decision._ppl_cursor_encode(text,jsonb,timestamptz,timestamptz,bigint),
  decision._ppl_cursor_decode(text,text,jsonb),
  decision._ppl_page_context(jsonb,text,jsonb),decision._ppl_utc(timestamptz),
  decision._ppl_decimal(numeric) from public,anon,authenticated;
revoke all on function biz.get_ppl_decision_capabilities(),
  biz.get_ppl_scenario_requirements(jsonb),biz.list_ppl_choice_set_cards(jsonb),
  biz.get_ppl_offer_comparison(jsonb),biz.get_ppl_offer_evidence(jsonb),
  biz.get_ppl_revision_history(jsonb) from public,anon,authenticated;
grant execute on function biz.get_ppl_decision_capabilities(),
  biz.get_ppl_scenario_requirements(jsonb),biz.list_ppl_choice_set_cards(jsonb),
  biz.get_ppl_offer_comparison(jsonb),biz.get_ppl_offer_evidence(jsonb),
  biz.get_ppl_revision_history(jsonb) to authenticated;
```

## Appendix B — policy operations client

Implementation order is part of the contract: copy the second (unit-test)
block first and run it RED, then copy the production block and rerun GREEN.
Do not run either owner operation while implementing Task 3A.

```python
# scripts/configure_ppl_decision_policy.py
from __future__ import annotations

import argparse
import getpass
import ipaddress
import json
import os
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


def _read(path: Path) -> dict:
    try:
        value = json.loads(
            path.read_text(encoding="utf-8"),
            parse_constant=lambda _value: (_ for _ in ()).throw(ValueError()),
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        raise SystemExit("policy input is unreadable") from None
    expected = {"mode","formula","risk","formula_version_id","risk_policy_id",
                "formula_rule_set_sha256","risk_policy_sha256",
                "expected_activation_id","approval_reason","activation_reason"}
    if not isinstance(value, dict) or set(value) != expected:
        raise SystemExit("invalid policy input keys")
    if value["mode"] not in {"create_and_approve","approve_and_activate"}:
        raise SystemExit("invalid policy mode")
    return value


def _command(body: dict, expected_head_id: int | None) -> dict:
    return {"schema_version": 1, "request_id": str(uuid.uuid4()),
            "expected_head_id": expected_head_id, "body": body}


def _validated_origin(base: str) -> str:
    if (not isinstance(base, str) or not base or base != base.strip() or
            "\\" in base or "?" in base or "#" in base or
            any(character.isspace() or
                unicodedata.category(character) in {"Cc", "Cf"}
                for character in base)):
        raise SystemExit("invalid Supabase origin")
    try:
        parts = urllib.parse.urlsplit(base)
        port = parts.port
        hostname = parts.hostname
        username = parts.username
        password = parts.password
    except (TypeError, ValueError):
        raise SystemExit("invalid Supabase origin") from None
    if (parts.scheme not in {"http", "https"} or not parts.netloc or
            parts.netloc.endswith(":") or
            not hostname or username is not None or password is not None or
            parts.path not in {"", "/"} or parts.query or parts.fragment):
        raise SystemExit("invalid Supabase origin")
    if port is not None and not 1 <= port <= 65535:
        raise SystemExit("invalid Supabase origin")
    if parts.scheme == "http":
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            raise SystemExit("invalid Supabase origin") from None
        if not address.is_loopback:
            raise SystemExit("invalid Supabase origin")
    return f"{parts.scheme}://{parts.netloc}"


class _RedirectRejected(Exception):
    pass


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise _RedirectRejected


def _http_opener():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _RejectRedirects(),
    )


def _rpc(base: str, token: str, operation: str, command: dict) -> dict:
    origin = _validated_origin(base)
    anon_key = os.environ.get("PPL_SUPABASE_ANON_KEY")
    if not anon_key:
        raise SystemExit("PPL_SUPABASE_ANON_KEY is required")
    request = urllib.request.Request(
        origin + "/rest/v1/rpc/" + operation,
        data=json.dumps({"p_command": command}, ensure_ascii=False,
                        sort_keys=True, separators=(",", ":")).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + token, "apikey": anon_key,
                 "Content-Type": "application/json"})
    try:
        with _http_opener().open(request, timeout=30) as response:
            raw = response.read(1_048_577)
            if len(raw) > 1_048_576:
                raise SystemExit("policy RPC response is too large")
            envelope = json.loads(raw.decode("utf-8"))
    except _RedirectRejected:
        raise SystemExit("policy RPC redirect is forbidden") from None
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"policy RPC failed: HTTP {exc.code}") from None
    except (urllib.error.URLError, UnicodeDecodeError, json.JSONDecodeError):
        raise SystemExit("policy RPC returned an unreadable response") from None
    if (not isinstance(envelope, dict) or set(envelope) != {
            "schema_version","request_id","replayed","data","warnings"} or
            envelope["schema_version"] != 1 or
            envelope["request_id"] != command["request_id"] or
            not isinstance(envelope["replayed"], bool) or
            not isinstance(envelope["data"], dict) or
            not isinstance(envelope["warnings"], list) or
            any(not isinstance(warning, dict) or set(warning) != {
                    "code", "field", "message_ko"}
                for warning in envelope["warnings"]) or
            envelope["warnings"] != sorted(
                envelope["warnings"],
                key=lambda item: (
                    item["code"], item["field"] or "", item["message_ko"]
                ))):
        raise SystemExit("invalid policy RPC envelope")
    return envelope["data"]


def _sha(value, key: str) -> str:
    digest = value.get(key)
    if (not isinstance(digest, str) or len(digest) != 64 or
            any(ch not in "0123456789abcdef" for ch in digest)):
        raise SystemExit("invalid policy digest")
    return digest


def _expect_hash(value: dict, key: str, expected: str, label: str) -> None:
    if _sha(value, key) != expected:
        raise SystemExit(f"{label} digest mismatch")


def _formula_scenario_contract(value: dict) -> tuple[str, str, int]:
    if not isinstance(value, dict):
        raise SystemExit("formula must be an object")
    mode = value.get("scenario_mode")
    method = value.get("counterfactual_method")
    scale = value.get("scenario_input_scale")
    if mode not in {"target_lines", "direct_campaign_contribution"}:
        raise SystemExit("invalid formula scenario mode")
    if method not in {
            "owner_manual_without_ppl", "matched_internal",
            "pre_post_window", "other_owner_approved"}:
        raise SystemExit("invalid formula counterfactual method")
    if isinstance(scale, bool) or not isinstance(scale, int) or not 0 <= scale <= 12:
        raise SystemExit("invalid formula scenario input scale")
    return mode, method, scale


def _formula_result(value: dict, expected: tuple[str, str, int]) -> None:
    if set(value) != {
            "formula_version_id", "version_label", "scenario_mode",
            "counterfactual_method", "scenario_input_scale",
            "rule_set_sha256", "formula_rule_ids"}:
        raise SystemExit("invalid formula create result keys")
    actual = (value["scenario_mode"], value["counterfactual_method"],
              value["scenario_input_scale"])
    if actual != expected:
        raise SystemExit("formula scenario contract mismatch")


def _exact_result(value: dict, keys: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != keys:
        raise SystemExit(f"invalid {label} result keys")


def run(value: dict, base: str, token: str) -> dict:
    if value["mode"] == "create_and_approve":
        if value["formula"] is None or value["risk"] is None or any(
                value[key] is not None for key in (
                    "formula_version_id","risk_policy_id",
                    "expected_activation_id")):
            raise SystemExit("create mode fields are inconsistent")
        # Both owner packets independently pin these reviewed expected
        # digests. Validate them before any RPC, then compare both server
        # create responses before the first approval mutation.
        formula_hash = _sha(value, "formula_rule_set_sha256")
        risk_hash = _sha(value, "risk_policy_sha256")
        expected_scenario = _formula_scenario_contract(value["formula"])
        formula = _rpc(base, token, "create_ppl_formula_version",
                       _command(value["formula"], None))
        _formula_result(formula, expected_scenario)
        _expect_hash(
            formula, "rule_set_sha256", formula_hash, "formula create",
        )
        risk = _rpc(base, token, "create_ppl_risk_policy",
                    _command(value["risk"], None))
        _exact_result(risk, {
            "risk_policy_id", "version_label", "policy_sha256"
        }, "risk create")
        _expect_hash(risk, "policy_sha256", risk_hash, "risk create")
        formula_id = formula["formula_version_id"]
        risk_id = risk["risk_policy_id"]
        formula_approval = _rpc(base, token, "approve_ppl_formula_version", _command({
            "formula_version_id": formula_id, "rule_set_sha256": formula_hash,
            "approval_reason": value["approval_reason"]}, formula_id))
        _exact_result(formula_approval, {
            "formula_version_id", "formula_approval_id", "rule_set_sha256",
            "distinct_active_owner_approval_count"
        }, "formula approval")
        _expect_hash(
            formula_approval, "rule_set_sha256", formula_hash,
            "formula approval",
        )
        risk_approval = _rpc(base, token, "approve_ppl_risk_policy", _command({
            "risk_policy_id": risk_id, "policy_sha256": risk_hash,
            "approval_reason": value["approval_reason"]}, risk_id))
        _exact_result(risk_approval, {
            "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
            "distinct_active_owner_approval_count"
        }, "risk approval")
        _expect_hash(
            risk_approval, "policy_sha256", risk_hash, "risk approval",
        )
        return {"mode":"first_owner_complete","formula_version_id":formula_id,
                "risk_policy_id":risk_id}
    if value["formula"] is not None or value["risk"] is not None or any(
            value[key] is None for key in (
                "formula_version_id","risk_policy_id",
                "formula_rule_set_sha256","risk_policy_sha256")):
        raise SystemExit("activation mode fields are inconsistent")
    formula_id = value["formula_version_id"]; risk_id = value["risk_policy_id"]
    formula_hash = _sha(value, "formula_rule_set_sha256")
    risk_hash = _sha(value, "risk_policy_sha256")
    f_approval = _rpc(base, token, "approve_ppl_formula_version", _command({
        "formula_version_id":formula_id,"rule_set_sha256":formula_hash,
        "approval_reason":value["approval_reason"]},formula_id))
    _exact_result(f_approval, {
        "formula_version_id", "formula_approval_id", "rule_set_sha256",
        "distinct_active_owner_approval_count"
    }, "formula approval")
    _expect_hash(
        f_approval, "rule_set_sha256", formula_hash, "formula approval",
    )
    r_approval = _rpc(base, token, "approve_ppl_risk_policy", _command({
        "risk_policy_id":risk_id,"policy_sha256":risk_hash,
        "approval_reason":value["approval_reason"]},risk_id))
    _exact_result(r_approval, {
        "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
        "distinct_active_owner_approval_count"
    }, "risk approval")
    _expect_hash(r_approval, "policy_sha256", risk_hash, "risk approval")
    if (f_approval.get("distinct_active_owner_approval_count") != 2 or
            r_approval.get("distinct_active_owner_approval_count") != 2):
        raise SystemExit("two distinct active-owner approvals are required")
    activation = _rpc(base, token, "activate_ppl_policy_pair", _command({
        "formula_version_id":formula_id,"risk_policy_id":risk_id,
        "formula_rule_set_sha256":formula_hash,"risk_policy_sha256":risk_hash,
        "activation_reason":value["activation_reason"]},
        value["expected_activation_id"]))
    _exact_result(activation, {
        "policy_activation_id", "supersedes_activation_id",
        "formula_version_id", "risk_policy_id", "activated_at"
    }, "activation")
    return {"mode":"activated","formula_version_id":formula_id,
            "risk_policy_id":risk_id,
            "policy_activation_id":activation["policy_activation_id"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--supabase-url", required=True)
    args = parser.parse_args(argv)
    value = _read(args.input)
    token = os.environ.get("PPL_OWNER_ACCESS_TOKEN") or getpass.getpass(
        "Owner access token: ")
    if not token:
        raise SystemExit("owner access token is required")
    print(json.dumps(run(value,args.supabase_url,token),sort_keys=True,
                     separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

```python
# tests/unit/test_configure_ppl_decision_policy.py
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import threading
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/configure_ppl_decision_policy.py"
SPEC = importlib.util.spec_from_file_location("configure_policy", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(MODULE)


def value(mode="create_and_approve"):
    return {"mode":mode,"formula":{
                "scenario_mode":"target_lines",
                "counterfactual_method":"owner_manual_without_ppl",
                "scenario_input_scale":6,
            } if mode.startswith("create") else None,
            "risk":{} if mode.startswith("create") else None,
            "formula_version_id":None if mode.startswith("create") else 1,
            "risk_policy_id":None if mode.startswith("create") else 2,
            "formula_rule_set_sha256":"a"*64,
            "risk_policy_sha256":"b"*64,
            "expected_activation_id":None,"approval_reason":"synthetic approval",
            "activation_reason":"synthetic activation"}


def test_main_rejects_missing_owner_token_before_operation(
        monkeypatch, tmp_path):
    path = tmp_path / "private-policy.json"
    path.write_text(json.dumps(value()), encoding="utf-8")
    monkeypatch.delenv("PPL_OWNER_ACCESS_TOKEN", raising=False)
    monkeypatch.setattr(MODULE.getpass, "getpass", lambda _prompt: "")
    monkeypatch.setattr(
        MODULE, "run",
        lambda *_args, **_kwargs: pytest.fail("operation must not start"),
    )
    with pytest.raises(SystemExit, match="owner access token is required"):
        MODULE.main([
            "--input", str(path),
            "--supabase-url", "https://example.invalid",
        ])


def test_first_owner_sequence_and_no_secret_in_payload(monkeypatch):
    calls=[]
    replies=[{"formula_version_id":1,"version_label":"formula_synthetic",
              "scenario_mode":"target_lines",
              "counterfactual_method":"owner_manual_without_ppl",
              "scenario_input_scale":6,"rule_set_sha256":"a"*64,
              "formula_rule_ids":[10]},
             {"risk_policy_id":2,"version_label":"risk_synthetic",
              "policy_sha256":"b"*64},
             {"formula_version_id":1,"formula_approval_id":11,
              "rule_set_sha256":"a"*64,
              "distinct_active_owner_approval_count":1},
             {"risk_policy_id":2,"risk_policy_approval_id":12,
              "policy_sha256":"b"*64,
              "distinct_active_owner_approval_count":1}]
    monkeypatch.setattr(MODULE,"_rpc",lambda base,token,op,command:
                        (calls.append((op,command)) or replies.pop(0)))
    result=MODULE.run(value(),"https://example.invalid","SECRET")
    assert [c[0] for c in calls]==["create_ppl_formula_version",
        "create_ppl_risk_policy","approve_ppl_formula_version",
        "approve_ppl_risk_policy"]
    assert "SECRET" not in json.dumps(calls)
    assert result == {
        "mode": "first_owner_complete",
        "formula_version_id": 1,
        "risk_policy_id": 2,
    }
    rendered = json.dumps(result, sort_keys=True)
    assert "a" * 64 not in rendered and "b" * 64 not in rendered


def test_main_stdout_omits_body_digests_token_and_input_path(
        monkeypatch, tmp_path, capsys):
    payload = value()
    payload["approval_reason"] = "PRIVATE_BODY_MARKER"
    path = tmp_path / "private-owner-policy.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    replies = [
        {"formula_version_id":1,"version_label":"formula_synthetic",
         "scenario_mode":"target_lines",
         "counterfactual_method":"owner_manual_without_ppl",
         "scenario_input_scale":6,"rule_set_sha256":"a"*64,
         "formula_rule_ids":[10]},
        {"risk_policy_id":2,"version_label":"risk_synthetic",
         "policy_sha256":"b"*64},
        {"formula_version_id":1,"formula_approval_id":11,
         "rule_set_sha256":"a"*64,
         "distinct_active_owner_approval_count":1},
        {"risk_policy_id":2,"risk_policy_approval_id":12,
         "policy_sha256":"b"*64,
         "distinct_active_owner_approval_count":1},
    ]
    monkeypatch.setenv("PPL_OWNER_ACCESS_TOKEN", "PRIVATE_TOKEN")
    monkeypatch.setattr(
        MODULE, "_rpc", lambda *_args, **_kwargs: replies.pop(0),
    )
    assert MODULE.main([
        "--input", str(path),
        "--supabase-url", "https://example.invalid",
    ]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == {
        "mode": "first_owner_complete",
        "formula_version_id": 1,
        "risk_policy_id": 2,
    }
    assert output.err == ""
    for private in (
            "a" * 64, "b" * 64, "PRIVATE_BODY_MARKER",
            "PRIVATE_TOKEN", str(path)):
        assert private not in output.out + output.err


@pytest.mark.parametrize(("bad_side", "expected_calls"), [
    ("formula", ["create_ppl_formula_version"]),
    ("risk", ["create_ppl_formula_version", "create_ppl_risk_policy"]),
])
def test_create_response_digest_mismatch_stops_before_first_approval(
        monkeypatch, bad_side, expected_calls):
    calls = []
    replies = [
        {"formula_version_id":1,"version_label":"formula_synthetic",
         "scenario_mode":"target_lines",
         "counterfactual_method":"owner_manual_without_ppl",
         "scenario_input_scale":6,
         "rule_set_sha256":("c" if bad_side == "formula" else "a")*64,
         "formula_rule_ids":[10]},
        {"risk_policy_id":2,"version_label":"risk_synthetic",
         "policy_sha256":("c" if bad_side == "risk" else "b")*64},
    ]

    def fake_rpc(_base, _token, operation, _command):
        calls.append(operation)
        return replies.pop(0)

    monkeypatch.setattr(MODULE, "_rpc", fake_rpc)
    with pytest.raises(SystemExit, match="digest mismatch"):
        MODULE.run(value(), "https://example.invalid", "SECRET")
    assert calls == expected_calls
    assert not any(operation.startswith("approve_") for operation in calls)


@pytest.mark.parametrize("digest_key", [
    "formula_rule_set_sha256", "risk_policy_sha256",
])
def test_malformed_expected_create_digest_makes_zero_rpcs(
        monkeypatch, digest_key):
    calls = []
    bad = value()
    bad[digest_key] = "bad"
    monkeypatch.setattr(
        MODULE, "_rpc",
        lambda *_args, **_kwargs: calls.append("unexpected"),
    )
    with pytest.raises(SystemExit, match="invalid policy digest"):
        MODULE.run(bad, "https://example.invalid", "SECRET")
    assert calls == []


def test_rpc_uses_exact_named_p_command_argument(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            captured["read_size"] = size
            payload = json.dumps({
                "schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111",
                "replayed":False,"data":{"ok":True},"warnings":[],
            }).encode()
            return payload if size < 0 else payload[:size]

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["body"] = json.loads(request.data)
            captured["timeout"] = timeout
            captured["authorization"] = request.headers["Authorization"]
            captured["apikey"] = request.headers["Apikey"]
            return Response()

    monkeypatch.setattr(MODULE, "_http_opener", lambda: Opener())
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "ANON")
    command = {"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111",
               "expected_head_id":None,"body":{}}
    assert MODULE._rpc("https://example.invalid", "SECRET",
                       "create_ppl_formula_version", command) == {"ok":True}
    assert captured == {
        "url":"https://example.invalid/rest/v1/rpc/create_ppl_formula_version",
        "body":{"p_command":command},"timeout":30,
        "authorization":"Bearer SECRET","apikey":"ANON",
        "read_size":1_048_577,
    }


@pytest.mark.parametrize("origin", [
    None,
    "",
    "https:///missing-authority",
    "https://example.invalid:",
    "http://127.0.0.1:",
    "https://[::1]:",
    "http://example.invalid",
    "http://localhost:54321",
    "https://owner:secret@example.invalid",
    "https://example.invalid/project",
    "https://example.invalid?token=leak",
    "https://example.invalid?",
    "https://example.invalid#fragment",
    "https://example.invalid#",
    r"https:\example.invalid",
    "https://example.invalid:bad",
    "https://exa mple.invalid",
    "https://example\u200b.invalid",
    "https://example\u0085.invalid",
    " https://example.invalid",
    "https://example.invalid\n",
])
def test_dirty_origin_is_rejected_before_opener_construction(
        monkeypatch, origin):
    built = []
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "ANON")
    monkeypatch.setattr(
        MODULE, "_http_opener", lambda: built.append(True),
    )
    command = {
        "schema_version": 1,
        "request_id": "11111111-1111-4111-8111-111111111111",
        "expected_head_id": None,
        "body": {},
    }
    with pytest.raises(SystemExit, match="invalid Supabase origin"):
        MODULE._rpc(origin, "SECRET", "create_ppl_formula_version", command)
    assert built == []


@pytest.mark.parametrize(("origin", "expected"), [
    ("https://example.invalid/", "https://example.invalid"),
    ("http://127.0.0.1:54321/", "http://127.0.0.1:54321"),
    ("http://[::1]:54321", "http://[::1]:54321"),
])
def test_validated_origin_accepts_https_and_literal_loopback(origin, expected):
    assert MODULE._validated_origin(origin) == expected


def test_http_opener_disables_proxies_and_installs_redirect_rejection(
        monkeypatch):
    captured = []
    sentinel = object()

    def fake_build_opener(*handlers):
        captured.extend(handlers)
        return sentinel

    monkeypatch.setattr(
        MODULE.urllib.request, "build_opener", fake_build_opener,
    )
    assert MODULE._http_opener() is sentinel
    assert len(captured) == 2
    assert isinstance(captured[0], MODULE.urllib.request.ProxyHandler)
    assert captured[0].proxies == {}
    assert isinstance(captured[1], MODULE._RejectRedirects)


def test_cross_origin_redirect_sends_no_second_credentialed_request(monkeypatch):
    counts = {"source": 0, "sink": 0}
    source_headers = {}

    class Sink(BaseHTTPRequestHandler):
        def do_POST(self):
            counts["sink"] += 1
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_args):
            pass

    sink = ThreadingHTTPServer(("127.0.0.1", 0), Sink)
    sink_url = f"http://127.0.0.1:{sink.server_port}/sink"

    class Source(BaseHTTPRequestHandler):
        def do_POST(self):
            counts["source"] += 1
            source_headers["authorization"] = self.headers.get("Authorization")
            source_headers["apikey"] = self.headers.get("apikey")
            self.send_response(302)
            self.send_header("Location", sink_url)
            self.end_headers()

        def log_message(self, *_args):
            pass

    source = ThreadingHTTPServer(("127.0.0.1", 0), Source)
    threads = [
        threading.Thread(target=server.serve_forever, daemon=True)
        for server in (source, sink)
    ]
    for thread in threads:
        thread.start()
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "ANON")
    command = {
        "schema_version": 1,
        "request_id": "11111111-1111-4111-8111-111111111111",
        "expected_head_id": None,
        "body": {},
    }
    try:
        with pytest.raises(SystemExit, match="redirect is forbidden"):
            MODULE._rpc(
                f"http://127.0.0.1:{source.server_port}", "SECRET",
                "create_ppl_formula_version", command,
            )
        assert counts == {"source": 1, "sink": 0}
        assert source_headers == {
            "authorization": "Bearer SECRET", "apikey": "ANON",
        }
    finally:
        for server in (source, sink):
            server.shutdown()
            server.server_close()
        for thread in threads:
            thread.join(timeout=5)


def test_second_owner_requires_two_approvals_before_activation(monkeypatch):
    calls=[]; replies=[
        {"formula_version_id":1,"formula_approval_id":11,
         "rule_set_sha256":"a"*64,"distinct_active_owner_approval_count":2},
        {"risk_policy_id":2,"risk_policy_approval_id":12,
         "policy_sha256":"b"*64,"distinct_active_owner_approval_count":2},
        {"policy_activation_id":3,"supersedes_activation_id":None,
         "formula_version_id":1,"risk_policy_id":2,
         "activated_at":"2026-01-01T00:00:00.000000Z"}]
    monkeypatch.setattr(MODULE,"_rpc",lambda base,token,op,command:
                        (calls.append(op) or replies.pop(0)))
    result = MODULE.run(
        value("approve_and_activate"), "https://example.invalid",
        "PRIVATE_TOKEN",
    )
    assert result == {
        "mode": "activated", "formula_version_id": 1,
        "risk_policy_id": 2, "policy_activation_id": 3,
    }
    rendered = json.dumps(result, sort_keys=True)
    assert "a" * 64 not in rendered and "b" * 64 not in rendered
    assert "PRIVATE_TOKEN" not in rendered
    assert calls[-1]=="activate_ppl_policy_pair"


@pytest.mark.parametrize(("mode", "bad_side", "expected_calls"), [
    ("create_and_approve", "formula", [
        "create_ppl_formula_version", "create_ppl_risk_policy",
        "approve_ppl_formula_version",
    ]),
    ("create_and_approve", "risk", [
        "create_ppl_formula_version", "create_ppl_risk_policy",
        "approve_ppl_formula_version", "approve_ppl_risk_policy",
    ]),
    ("approve_and_activate", "formula", [
        "approve_ppl_formula_version",
    ]),
    ("approve_and_activate", "risk", [
        "approve_ppl_formula_version", "approve_ppl_risk_policy",
    ]),
])
def test_approval_digest_mismatch_stops_before_next_mutation_or_activation(
        monkeypatch, mode, bad_side, expected_calls):
    calls = []
    formula_approval_hash = "c" * 64 if bad_side == "formula" else "a" * 64
    risk_approval_hash = "c" * 64 if bad_side == "risk" else "b" * 64
    formula_approval = {
        "formula_version_id":1, "formula_approval_id":11,
        "rule_set_sha256":formula_approval_hash,
        "distinct_active_owner_approval_count":2,
    }
    risk_approval = {
        "risk_policy_id":2, "risk_policy_approval_id":12,
        "policy_sha256":risk_approval_hash,
        "distinct_active_owner_approval_count":2,
    }
    replies = (
        [{"formula_version_id":1,"version_label":"formula_synthetic",
          "scenario_mode":"target_lines",
          "counterfactual_method":"owner_manual_without_ppl",
          "scenario_input_scale":6,"rule_set_sha256":"a"*64,
          "formula_rule_ids":[10]},
         {"risk_policy_id":2,"version_label":"risk_synthetic",
          "policy_sha256":"b"*64},
         formula_approval, risk_approval]
        if mode == "create_and_approve"
        else [formula_approval, risk_approval, {
            "policy_activation_id":3,"supersedes_activation_id":None,
            "formula_version_id":1,"risk_policy_id":2,
            "activated_at":"2026-01-01T00:00:00.000000Z",
        }]
    )

    def fake_rpc(_base, _token, operation, _command):
        calls.append(operation)
        return replies.pop(0)

    monkeypatch.setattr(MODULE, "_rpc", fake_rpc)
    with pytest.raises(SystemExit, match="digest mismatch"):
        MODULE.run(value(mode), "https://example.invalid", "T")
    assert calls == expected_calls


def test_digest_mismatch_and_one_owner_fail_closed(monkeypatch):
    monkeypatch.setattr(MODULE,"_rpc",lambda *args,**kwargs:
                        {"distinct_active_owner_approval_count":1})
    with pytest.raises(SystemExit): MODULE.run(
        value("approve_and_activate"),"https://example.invalid","T")
    bad=value("approve_and_activate"); bad["formula_rule_set_sha256"]="bad"
    with pytest.raises(SystemExit): MODULE.run(bad,"https://example.invalid","T")


def test_module_has_no_database_client_or_secret_output(capsys):
    source=SCRIPT.read_text(encoding="utf-8")
    assert "psycopg" not in source and "service_role" not in source
    assert "PPL_OWNER_ACCESS_TOKEN" in source
    assert "urllib.request.urlopen" not in source
    assert "ProxyHandler({})" in source and "_RejectRedirects" in source
```
