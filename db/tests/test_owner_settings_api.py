from __future__ import annotations

import json

import psycopg
import pytest

from test_ppl_offer_api_contract import OWNER, auth, add_member, command, reset


FIELD_CODES = (
    "linear_rate_regular",
    "linear_rate_half_special",
    "linear_rate_full_special",
    "linear_rate_direct_purchase",
    "linear_rate_half_split",
    "choice_set_budget_krw",
    "monthly_budget_krw",
    "downside_limit_krw",
    "experimental_budget_krw",
    "risk_reserve_krw",
)
RATE_CODES = FIELD_CODES[:5]
KRW_CODES = FIELD_CODES[5:]
OWNER2 = "22222222-2222-4222-8222-222222222222"
OUTSIDER = "33333333-3333-4333-8333-333333333333"

COMPLETE_VALUES = {
    "linear_rate_regular": "0.110001",
    "linear_rate_half_special": "0.120002",
    "linear_rate_full_special": "0.130003",
    "linear_rate_direct_purchase": "0.140004",
    "linear_rate_half_split": "0.150005",
    "choice_set_budget_krw": "1000000",
    "monthly_budget_krw": "2000000",
    "downside_limit_krw": "300000",
    "experimental_budget_krw": "400000",
    "risk_reserve_krw": "500000",
}

STATUS_KEYS = {
    "contract_id", "member_state", "can_read", "can_mutate",
    "active_formula_version_id", "active_risk_policy_id",
    "active_policy_activation_id", "active_format_status",
    "draft_revision_id", "draft_revision", "draft_state", "review_digest",
    "activation_ready", "fields",
}


def _read(db, name: str, request: dict | None = None) -> dict:
    if request is None:
        response = db.execute(f"select biz.{name}()").fetchone()[0]
    else:
        response = db.execute(
            f"select biz.{name}(%s::jsonb)", (json.dumps(request),)
        ).fetchone()[0]
    assert set(response) == {"schema_version", "data", "warnings"}
    assert response["schema_version"] == 1
    assert response["warnings"] == []
    return response["data"]


def _rpc(db, name: str, payload: dict) -> dict:
    response = db.execute(
        f"select biz.{name}(%s::jsonb)", (json.dumps(payload),)
    ).fetchone()[0]
    assert set(response) == {
        "schema_version", "request_id", "replayed", "data", "warnings",
    }
    assert response["schema_version"] == 1
    assert response["request_id"] == payload["request_id"]
    assert response["warnings"] == []
    return response


def _status(db) -> dict:
    value = _read(db, "get_owner_settings_status")
    assert set(value) == STATUS_KEYS
    return value


def _save(db, code: str, state: str, value: str | None, *, head=None,
          request_id: str | None = None) -> dict:
    if head is None:
        head = _status(db)["draft_revision_id"]
    payload = command(
        {"field_code": code, "state": state, "value": value},
        head=head, request_id=request_id,
    )
    return _rpc(db, "save_owner_settings_field", payload)


def _complete_draft(db) -> dict:
    result = None
    for code in FIELD_CODES:
        result = _save(db, code, "value", COMPLETE_VALUES[code])
    assert result is not None
    status = _status(db)
    assert status["draft_state"] == "complete"
    assert status["activation_ready"] is False
    return status


def _review(db, status: dict | None = None, **changes) -> dict:
    status = status or _status(db)
    body = {
        "draft_revision_id": status["draft_revision_id"],
        "fields_sha256": _read(db, "get_owner_settings_draft", {
            "schema_version": 1,
            "draft_revision_id": status["draft_revision_id"],
        })["fields_sha256"],
        "review_reason": "합성 설정 검토",
    }
    body.update(changes)
    return _rpc(db, "review_owner_settings_draft", command(
        body, head=status["draft_revision_id"]
    ))


def _activate(db, review: dict, status: dict | None = None, *, head=None,
              **changes) -> dict:
    status = status or _status(db)
    body = {
        "draft_revision_id": status["draft_revision_id"],
        "review_id": review["data"]["review_id"],
        "review_digest": review["data"]["review_digest"],
        "activation_reason": "합성 단일 소유자 활성화",
    }
    body.update(changes)
    if head is None:
        head = status["active_policy_activation_id"]
    return _rpc(db, "activate_owner_settings_draft", command(body, head=head))


def _seed_reviewed(db) -> tuple[dict, dict]:
    status = _complete_draft(db)
    review = _review(db, status)
    ready = _status(db)
    assert ready["activation_ready"] is True
    return ready, review


def test_new_owner_starts_with_ten_unanswered_fields(db):
    add_member(db, OWNER)
    auth(db, OWNER)

    status = _status(db)
    assert status == {
        "contract_id": "owner-settings-api-v1",
        "member_state": "owner",
        "can_read": True,
        "can_mutate": True,
        "active_formula_version_id": None,
        "active_risk_policy_id": None,
        "active_policy_activation_id": None,
        "active_format_status": "owner_ruling_required",
        "draft_revision_id": None,
        "draft_revision": 0,
        "draft_state": "incomplete",
        "review_digest": None,
        "activation_ready": False,
        "fields": [
            {"code": code, "state": "unanswered", "value": None,
             "required_for_activation": True}
            for code in FIELD_CODES
        ],
    }


def test_save_unknown_persists_no_value_and_remains_incomplete(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    first = _save(db, "linear_rate_regular", "value", "0.1")["data"]
    reset(db)
    old_fields, old_hash = db.execute(
        "select fields,fields_sha256 from decision.owner_settings_draft_revisions where id=%s",
        (first["draft_revision_id"],),
    ).fetchone()
    auth(db, OWNER)

    saved = _save(db, "monthly_budget_krw", "unknown", None)["data"]
    draft = _read(db, "get_owner_settings_draft", {
        "schema_version": 1, "draft_revision_id": saved["draft_revision_id"],
    })
    selected = next(x for x in draft["fields"] if x["code"] == "monthly_budget_krw")
    assert selected == {
        "code": "monthly_budget_krw", "state": "unknown", "value": None,
        "required_for_activation": True,
    }
    assert draft["draft_state"] == "incomplete"
    reset(db)
    assert db.execute(
        "select fields,fields_sha256 from decision.owner_settings_draft_revisions where id=%s",
        (first["draft_revision_id"],),
    ).fetchone() == (old_fields, old_hash)


def test_save_value_creates_append_only_draft_revision(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    first = _save(db, "linear_rate_regular", "value", "0.1")["data"]
    second = _save(db, "linear_rate_regular", "value", "0.2")["data"]
    assert second["supersedes_draft_revision_id"] == first["draft_revision_id"]
    assert second["draft_revision"] == first["draft_revision"] + 1
    reset(db)
    rows = db.execute(
        "select id,supersedes_id,fields from decision.owner_settings_draft_revisions order by id"
    ).fetchall()
    assert len(rows) == 2
    old_item = next(x for x in rows[0][2] if x["code"] == "linear_rate_regular")
    new_item = next(x for x in rows[1][2] if x["code"] == "linear_rate_regular")
    assert old_item["value"] == "0.1"
    assert new_item["value"] == "0.2"


@pytest.mark.parametrize("code,value", [
    ("linear_rate_regular", "-0"),
    ("linear_rate_regular", "1e-2"),
    ("linear_rate_regular", "0.1234567"),
    ("linear_rate_regular", "1000000000000000000"),
    ("linear_rate_regular", "1234567890123456789012345.123456"),
    ("monthly_budget_krw", "-0"),
    ("monthly_budget_krw", "01"),
    ("monthly_budget_krw", "1000000000000000000"),
])
def test_save_rejects_noncanonical_private_values_without_persistence(db, code, value):
    add_member(db, OWNER)
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _save(db, code, "value", value)
    assert exc.value.diag.message_primary == "PPL_INVALID_TYPE"
    reset(db)
    assert db.execute(
        "select count(*) from decision.owner_settings_draft_revisions"
    ).fetchone()[0] == 0
    assert db.execute(
        "select count(*) from app.command_receipts where operation='save_owner_settings_field'"
    ).fetchone()[0] == 0


def test_review_rejects_any_unanswered_or_unknown_field(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    _save(db, "monthly_budget_krw", "unknown", None)
    status = _status(db)

    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _review(db, status)
    assert exc.value.diag.message_primary == "PPL_MISSING_INFO"
    assert json.loads(exc.value.diag.message_detail)["message_ko"] == \
        "설정 필요: 모든 필수 값을 입력해야 합니다."
    reset(db)
    assert db.execute(
        "select count(*) from decision.owner_settings_reviews"
    ).fetchone()[0] == 0


def test_activation_materializes_exact_formula_risk_manual_only_and_single_owner_quorum(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    status, review = _seed_reviewed(db)
    activated = _activate(db, review, status)["data"]
    assert set(activated) == {
        "formula_version_id", "risk_policy_id", "formula_approval_id",
        "risk_policy_approval_id", "initial_format_ruling_id",
        "policy_activation_id", "supersedes_activation_id",
        "approval_quorum", "format_status", "activated_at",
    }
    assert activated["supersedes_activation_id"] is None
    assert activated["approval_quorum"] == "single_owner_v1"
    assert activated["format_status"] == "manual_only"

    reset(db)
    formula = db.execute(
        """select target_metric_code,scenario_input_net_of_returns,
                  package_allocation_mode,timing_basis,scenario_mode,
                  counterfactual_method,scenario_input_scale,rule_set_sha256
             from decision.formula_versions where id=%s""",
        (activated["formula_version_id"],),
    ).fetchone()
    assert formula[:7] == (
        "incremental_campaign_contribution_krw", True,
        "campaign_level_action_no_target_break_even",
        "target_slot_with_booked_at_budget_commitment", "target_lines",
        "owner_manual_without_ppl", 6,
    )
    rules = db.execute(
        """select commission_model,formula_kind,metric_code,unit_code,rate::text,
                  scale,rounding_mode,rounding_point,final_money_scale,
                  threshold_basis,break_even_unit_rounding
             from decision.formula_commission_rules where formula_version_id=%s
            order by rule_key""", (activated["formula_version_id"],),
    ).fetchall()
    assert len(rules) == 5
    assert {row[0] for row in rules} == {"정률", "반특", "완특", "직매입", "반반특"}
    assert all(row[1:4] == ("linear_rate", "incremental_settled_sales", "krw")
               and row[5:] == (6, "half_up", "final_only", 0,
                               "post_round", "not_applicable")
               for row in rules)

    risk = db.execute(
        """select choice_set_budget_amount::text,monthly_budget_amount::text,
                  downside_limit_amount::text,experimental_budget_amount::text,
                  risk_reserve_amount::text,manual_buy_allowed,
                  pilot_booking_allowed,business_timezone,monthly_budget_basis,
                  action_truth_table
             from decision.risk_policies where id=%s""",
        (activated["risk_policy_id"],),
    ).fetchone()
    assert risk[:9] == (
        "1000000", "2000000", "300000", "400000", "500000",
        True, True, "Asia/Seoul", "booked_at_calendar_month",
    )
    assert risk[9] == [
        {"precedence": 1, "condition_code": "needs_info_required",
         "comparison": "is_true", "threshold_source": None, "action": "NEEDS_INFO"},
        {"precedence": 2, "condition_code": "hard_skip_required",
         "comparison": "is_true", "threshold_source": None, "action": "SKIP"},
        {"precedence": 3, "condition_code": "buy_eligible",
         "comparison": "is_true", "threshold_source": None, "action": "BUY"},
        {"precedence": 4, "condition_code": "test_eligible",
         "comparison": "is_true", "threshold_source": None, "action": "TEST"},
        {"precedence": 5, "condition_code": "negotiate_eligible",
         "comparison": "is_true", "threshold_source": None, "action": "NEGOTIATE"},
        {"precedence": 6, "condition_code": "always",
         "comparison": "is_true", "threshold_source": None, "action": "SKIP"},
    ]
    assert db.execute(
        "select count(*) from decision.formula_approvals where formula_version_id=%s and approved_by=%s",
        (activated["formula_version_id"], OWNER),
    ).fetchone()[0] == 1
    assert db.execute(
        "select count(*) from decision.risk_policy_approvals where risk_policy_id=%s and approved_by=%s",
        (activated["risk_policy_id"], OWNER),
    ).fetchone()[0] == 1
    ruling_row = db.execute(
        "select format_status,approved_by,approval_quorum from decision.initial_format_rulings where id=%s",
        (activated["initial_format_ruling_id"],),
    ).fetchone()
    assert (ruling_row[0], str(ruling_row[1]), ruling_row[2]) == \
        ("manual_only", OWNER, "single_owner_v1")
    activation_row = db.execute(
        "select approval_quorum,activated_by from decision.policy_pair_activation_events where id=%s",
        (activated["policy_activation_id"],),
    ).fetchone()
    assert (activation_row[0], str(activation_row[1])) == \
        ("single_owner_v1", OWNER)


def test_activation_rejects_zero_or_multiple_current_owners(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    status, review = _seed_reviewed(db)
    reset(db)
    before = db.execute(
        "select count(*) from decision.policy_pair_activation_events"
    ).fetchone()[0]
    db.execute(
        "update app.members set active=false,revoked_at=transaction_timestamp(),revoked_by=%s where user_id=%s",
        (OWNER, OWNER),
    )
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _activate(db, review, status)
    reset(db)
    assert db.execute(
        "select count(*) from decision.policy_pair_activation_events"
    ).fetchone()[0] == before

    db.execute(
        "update app.members set active=true,revoked_at=null,revoked_by=null where user_id=%s",
        (OWNER,),
    )
    add_member(db, OWNER2)
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        _activate(db, review, status)
    assert exc.value.diag.message_primary == "PPL_NOT_OWNER"
    reset(db)
    assert db.execute(
        "select count(*) from decision.policy_pair_activation_events"
    ).fetchone()[0] == before


def test_activation_rejects_stale_draft_review_or_active_head(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    status, review = _seed_reviewed(db)
    stale_body = {
        "draft_revision_id": status["draft_revision_id"],
        "review_id": review["data"]["review_id"],
        "review_digest": review["data"]["review_digest"],
        "activation_reason": "합성 오래된 활성화",
    }
    _save(db, "risk_reserve_krw", "value", "500001")
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "activate_owner_settings_draft", command(stale_body, head=None))
    assert exc.value.diag.message_primary == "PPL_STALE_HEAD"

    current = _complete_draft(db)
    current_review = _review(db, current)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _activate(db, current_review, current,
                  review_digest="f" * 64)
    assert exc.value.diag.message_primary == "PPL_DIGEST_MISMATCH"

    activated = _activate(db, current_review, current)["data"]
    next_status, next_review = _seed_reviewed(db)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _activate(db, next_review, next_status,
                  head=activated["policy_activation_id"] + 999)
    assert exc.value.diag.message_primary == "PPL_STALE_HEAD"
    reset(db)
    assert db.execute(
        "select count(*) from decision.policy_pair_activation_events"
    ).fetchone()[0] == 1


def test_restore_copies_history_to_new_draft_without_changing_active_policy(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    status, review = _seed_reviewed(db)
    activated = _activate(db, review, status)["data"]
    before = _status(db)
    restored = _rpc(db, "restore_owner_settings_version", command({
        "policy_activation_id": activated["policy_activation_id"],
        "restore_reason": "합성 정책 복원",
    }, head=before["draft_revision_id"]))["data"]
    assert set(restored) == {
        "draft_revision_id", "supersedes_draft_revision_id",
        "base_activation_id", "draft_revision", "fields_sha256", "draft_state",
    }
    assert restored["base_activation_id"] == activated["policy_activation_id"]
    assert restored["draft_state"] == "complete"
    after = _status(db)
    assert after["active_policy_activation_id"] == activated["policy_activation_id"]
    assert after["draft_revision_id"] == restored["draft_revision_id"]
    assert after["activation_ready"] is False
    draft = _read(db, "get_owner_settings_draft", {
        "schema_version": 1, "draft_revision_id": restored["draft_revision_id"],
    })
    assert {item["code"]: item["value"] for item in draft["fields"]} == COMPLETE_VALUES


def test_command_replay_is_actor_scoped_and_body_is_not_recoverable(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    request_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    payload = command({
        "field_code": "monthly_budget_krw", "state": "value",
        "value": "987654321",
    }, request_id=request_id, head=None)
    first = _rpc(db, "save_owner_settings_field", payload)
    replay = _rpc(db, "save_owner_settings_field", payload)
    assert replay == {**first, "replayed": True}
    recovered = _read(db, "get_owner_settings_command_result", {
        "schema_version": 1, "operation": "save_owner_settings_field",
        "request_id": request_id,
    })
    assert recovered == {
        "state": "applied", "response": {**first, "replayed": True},
    }
    assert "987654321" not in json.dumps(recovered, sort_keys=True)

    reset(db)
    db.execute(
        "update app.members set active=false,revoked_at=transaction_timestamp(),revoked_by=%s where user_id=%s",
        (OWNER, OWNER),
    )
    add_member(db, OWNER2)
    auth(db, OWNER2)
    cross_actor = _read(db, "get_owner_settings_command_result", {
        "schema_version": 1, "operation": "save_owner_settings_field",
        "request_id": request_id,
    })
    assert cross_actor == {"state": "confirmed_absent", "response": None}
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _read(db, "get_owner_settings_command_result", {
            "schema_version": 1, "operation": "create_ppl_formula_version",
            "request_id": request_id,
        })
    assert exc.value.diag.message_primary == "PPL_INVALID_ENUM"


def test_policy_history_is_value_free_and_cursor_is_actor_bound(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    status, review = _seed_reviewed(db)
    _activate(db, review, status)
    next_status, next_review = _seed_reviewed(db)
    changed = _save(db, "risk_reserve_krw", "value", "500001")["data"]
    changed_status = _status(db)
    changed_review = _review(db, changed_status)
    _activate(db, changed_review, changed_status)
    page = _read(db, "list_owner_policy_versions", {
        "schema_version": 1, "limit": 1, "after": None,
    })
    assert set(page) == {"snapshot_at", "items", "next_cursor"}
    assert len(page["items"]) == 1
    assert set(page["items"][0]) == {
        "policy_activation_id", "formula_version_id", "risk_policy_id",
        "activated_by", "activated_at", "approval_quorum", "format_status",
        "changed_field_codes",
    }
    rendered = json.dumps(page, sort_keys=True)
    assert not any(value in rendered for value in COMPLETE_VALUES.values())
    assert page["items"][0]["changed_field_codes"] == ["risk_reserve_krw"]
    assert page["next_cursor"] is not None

    reset(db)
    db.execute(
        "update app.members set active=false,revoked_at=transaction_timestamp(),revoked_by=%s where user_id=%s",
        (OWNER, OWNER),
    )
    add_member(db, OWNER2)
    auth(db, OWNER2)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _read(db, "list_owner_policy_versions", {
            "schema_version": 1, "limit": 1,
            "after": page["next_cursor"],
        })
    assert exc.value.diag.message_primary == "PPL_INVALID_CURSOR"
