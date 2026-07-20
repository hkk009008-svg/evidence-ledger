from __future__ import annotations

import json

import psycopg
import pytest

from test_owner_settings_api import OWNER2, OUTSIDER, _read, _save
from test_ppl_offer_api_contract import OWNER, add_member, auth, reset


OWNER_SETTINGS_TABLES = (
    "owner_settings_draft_revisions",
    "owner_settings_reviews",
)

PUBLIC_FUNCTIONS = {
    ("biz", "get_owner_settings_status", ""),
    ("biz", "get_owner_settings_draft", "p_request jsonb"),
    ("biz", "list_owner_policy_versions", "p_request jsonb"),
    ("biz", "get_owner_settings_command_result", "p_request jsonb"),
    ("biz", "save_owner_settings_field", "p_command jsonb"),
    ("biz", "review_owner_settings_draft", "p_command jsonb"),
    ("biz", "activate_owner_settings_draft", "p_command jsonb"),
    ("biz", "restore_owner_settings_version", "p_command jsonb"),
}

PRIVATE_FUNCTIONS = {
    "owner_settings_raise_error",
    "owner_settings_rethrow_or_redact",
    "owner_settings_empty_fields",
    "owner_settings_validate_fields",
    "owner_settings_fields_digest",
    "owner_settings_enforce_draft_insert",
    "owner_settings_enforce_review_insert",
    "owner_settings_current_draft",
    "owner_settings_lock_single_owner",
    "owner_settings_cursor_encode",
    "owner_settings_cursor_decode",
    "owner_settings_policy_fields",
    "owner_settings_append_draft",
}

OWNER_OPERATIONS = {
    "save_owner_settings_field",
    "review_owner_settings_draft",
    "activate_owner_settings_draft",
    "restore_owner_settings_version",
}


def _counts(db):
    reset(db)
    return {
        table: db.execute(
            f"select count(*) from decision.{table}"
        ).fetchone()[0]
        for table in OWNER_SETTINGS_TABLES
    } | {
        "receipts": db.execute(
            "select count(*) from app.command_receipts where operation=any(%s)",
            (list(OWNER_OPERATIONS),),
        ).fetchone()[0]
    }


def test_viewer_nonmember_and_revoked_cannot_read_private_draft_or_mutate(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    _save(db, "monthly_budget_krw", "value", "777777")
    reset(db)
    before = _counts(db)

    add_member(db, OWNER2, role="viewer")
    for actor in (OWNER2, OUTSIDER):
        auth(db, actor)
        status = _read(db, "get_owner_settings_status")
        assert status["member_state"] in {"viewer", "nonmember"}
        assert status["can_read"] is False
        assert status["can_mutate"] is False
        assert status["fields"] == []
        assert "777777" not in json.dumps(status, sort_keys=True)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            _read(db, "get_owner_settings_draft", {
                "schema_version": 1, "draft_revision_id": None,
            })
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            _save(db, "monthly_budget_krw", "value", "888888")
        reset(db)

    db.execute(
        "update app.members set active=false,revoked_at=transaction_timestamp(),revoked_by=%s where user_id=%s",
        (OWNER, OWNER),
    )
    auth(db, OWNER)
    status = _read(db, "get_owner_settings_status")
    assert status["member_state"] == "revoked"
    assert status["fields"] == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _read(db, "get_owner_settings_draft", {
            "schema_version": 1, "draft_revision_id": None,
        })
    reset(db)
    assert _counts(db) == before


def test_direct_table_access_and_mutation_are_denied(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    _save(db, "monthly_budget_krw", "value", "777777")
    for table in OWNER_SETTINGS_TABLES:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(f"select * from decision.{table}")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(f"delete from decision.{table}")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select decision.owner_settings_empty_fields()")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute(
            "select * from app.command_receipts where operation='save_owner_settings_field'"
        )


def test_owner_settings_function_relation_sequence_and_grant_inventory_is_closed(db):
    names = {name for _, name, _ in PUBLIC_FUNCTIONS} | PRIVATE_FUNCTIONS
    rows = db.execute(
        """select n.nspname,p.proname,pg_get_function_identity_arguments(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where p.proname=any(%s) order by 1,2,3""",
        (sorted(names),),
    ).fetchall()
    assert {name for _, name, _, _, _ in rows} == names
    assert {
        (schema, name, args)
        for schema, name, args, authenticated, _ in rows if authenticated
    } == PUBLIC_FUNCTIONS
    assert not any(anon for *_, anon in rows)
    assert not any(authenticated for _, name, _, authenticated, _ in rows
                   if name in PRIVATE_FUNCTIONS)

    relations = db.execute(
        """select c.relname,c.relrowsecurity,
                  array[
                    has_table_privilege('authenticated',c.oid,'SELECT'),
                    has_table_privilege('authenticated',c.oid,'INSERT'),
                    has_table_privilege('authenticated',c.oid,'UPDATE'),
                    has_table_privilege('authenticated',c.oid,'DELETE'),
                    has_table_privilege('authenticated',c.oid,'TRUNCATE')],
                  array[
                    has_table_privilege('anon',c.oid,'SELECT'),
                    has_table_privilege('anon',c.oid,'INSERT'),
                    has_table_privilege('anon',c.oid,'UPDATE'),
                    has_table_privilege('anon',c.oid,'DELETE'),
                    has_table_privilege('anon',c.oid,'TRUNCATE')]
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='decision' and c.relname=any(%s)
            order by c.relname""",
        (list(OWNER_SETTINGS_TABLES),),
    ).fetchall()
    assert {row[0] for row in relations} == set(OWNER_SETTINGS_TABLES)
    assert all(rls and not any(authenticated) and not any(anon)
               for _, rls, authenticated, anon in relations)
    assert db.execute(
        "select count(*) from pg_policies where schemaname='decision' and tablename=any(%s)",
        (list(OWNER_SETTINGS_TABLES),),
    ).fetchone()[0] == 0

    sequences = db.execute(
        """select c.relname,
                  has_sequence_privilege('authenticated',c.oid,'USAGE') or
                  has_sequence_privilege('authenticated',c.oid,'SELECT') or
                  has_sequence_privilege('authenticated',c.oid,'UPDATE'),
                  has_sequence_privilege('anon',c.oid,'USAGE') or
                  has_sequence_privilege('anon',c.oid,'SELECT') or
                  has_sequence_privilege('anon',c.oid,'UPDATE')
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='decision' and c.relkind='S' and c.relname=any(%s)
            order by c.relname""",
        ([name + "_id_seq" for name in OWNER_SETTINGS_TABLES],),
    ).fetchall()
    assert {row[0] for row in sequences} == {
        name + "_id_seq" for name in OWNER_SETTINGS_TABLES
    }
    assert not any(authenticated or anon for _, authenticated, anon in sequences)


def test_owner_settings_rows_are_append_only_even_for_admin(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    saved = _save(db, "monthly_budget_krw", "value", "777777")["data"]
    reset(db)
    for statement in (
        "update decision.owner_settings_draft_revisions set fields=fields where id=%s",
        "delete from decision.owner_settings_draft_revisions where id=%s",
    ):
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            db.execute(statement, (saved["draft_revision_id"],))
        assert "PPL_APPEND_ONLY" in str(exc.value)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute(
            "truncate decision.owner_settings_reviews,"
            "decision.owner_settings_draft_revisions"
        )
    assert "PPL_APPEND_ONLY" in str(exc.value)


def test_receipt_constraint_adds_only_owner_operations_and_facade_avoids_raw_operations(db):
    definition = db.execute(
        """select pg_get_constraintdef(oid)
             from pg_constraint
            where conrelid='app.command_receipts'::regclass
              and conname='receipt_operation_check'"""
    ).fetchone()[0]
    for operation in OWNER_OPERATIONS:
        assert f"'{operation}'" in definition
    previous = {
        "create_ppl_vendor", "revise_ppl_vendor", "create_ppl_choice_set",
        "revise_ppl_choice_set", "record_ppl_offer_revision",
        "record_ppl_manual_scenarios", "create_ppl_formula_version",
        "approve_ppl_formula_version", "create_ppl_risk_policy",
        "approve_ppl_risk_policy", "activate_ppl_policy_pair",
        "record_ppl_initial_format_ruling", "seal_ppl_offer_evaluation",
        "record_ppl_owner_decision", "approve_ppl_offer_import",
        "create_selling_case", "revise_selling_case", "record_hs_offer_revision",
        "record_selling_package_candidate_links",
        "record_selling_package_manual_scenarios",
        "seal_selling_package_evaluation", "record_selling_package_owner_decision",
    }
    for operation in previous:
        assert f"'{operation}'" in definition

    public_definitions = "\n".join(row[0] for row in db.execute(
        """select pg_get_functiondef(p.oid)
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='biz' and p.proname=any(%s)""",
        ([name for _, name, _ in PUBLIC_FUNCTIONS],),
    ).fetchall())
    for raw_call in (
        "biz.create_ppl_formula_version(",
        "biz.approve_ppl_formula_version(",
        "biz.create_ppl_risk_policy(",
        "biz.approve_ppl_risk_policy(",
        "biz.activate_ppl_policy_pair(",
        "biz.record_ppl_initial_format_ruling(",
    ):
        assert raw_call not in public_definitions


def test_status_redaction_has_no_second_owner_or_private_value_keys(db):
    auth(db, OUTSIDER)
    status = _read(db, "get_owner_settings_status")
    assert set(status) == {
        "contract_id", "member_state", "can_read", "can_mutate",
        "active_formula_version_id", "active_risk_policy_id",
        "active_policy_activation_id", "active_format_status",
        "draft_revision_id", "draft_revision", "draft_state",
        "review_digest", "activation_ready", "fields",
    }
    forbidden = {
        "second_owner_count", "matching_status", "owner_count",
        "private_value", "command_body", "payload_sha256",
    }
    assert forbidden.isdisjoint(status)
    assert status["fields"] == []
