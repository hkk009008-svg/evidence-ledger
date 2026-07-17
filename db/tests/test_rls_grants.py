import json

import psycopg
import pytest

TABLES = [
    "biz.channels", "biz.products", "biz.tv_shows", "biz.producers", "biz.entity_aliases",
    "biz.broadcast_slots", "biz.broadcast_results",
    "biz.ppl_placements", "biz.ppl_payments", "biz.ppl_allocations",
    "biz.vendors",
    "biz.vendor_revisions",
    "biz.ppl_choice_sets",
    "biz.ppl_choice_set_revisions",
    "biz.ppl_choice_set_targets",
    "biz.ppl_choice_set_events",
    "biz.ppl_offer_options",
    "biz.ppl_offer_revisions",
    "biz.ppl_offer_deliverables",
    "biz.ppl_offer_constraint_facts",
    "app.command_receipts",
    "app.ppl_reference_clock",
    "trust.evidence",
]
OWNER = "11111111-1111-4111-8111-111111111111"


def _seed_owner(db):
    db.execute(
        "insert into app.members(user_id,role,active,created_by) "
        "values (%s,'owner',true,%s)",
        (OWNER, OWNER),
    )


def test_rls_enabled_everywhere(db):
    for t in TABLES:
        schema, name = t.split(".")
        enabled = db.execute(
            """SELECT relrowsecurity FROM pg_class c
               JOIN pg_namespace n ON n.oid = c.relnamespace
               WHERE n.nspname=%s AND c.relname=%s""",
            (schema, name),
        ).fetchone()[0]
        assert enabled, f"RLS disabled on {t}"


def test_authenticated_can_select_but_never_write(db):
    _seed_owner(db)
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("SET ROLE authenticated")
    db.execute("SELECT set_config('request.jwt.claim.sub', %s, false)", (OWNER,))
    try:
        rows = db.execute("SELECT code FROM biz.channels").fetchall()
        assert rows == [("GS",)]
        assert db.execute("SELECT count(*) FROM biz.slot_pnl").fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    finally:
        db.execute("RESET ROLE")


def test_authenticated_can_execute_only_entry_rpcs(db):
    _seed_owner(db)
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('테스트상품A')")
    db.execute("SET ROLE authenticated")
    db.execute(
        "SELECT set_config('request.jwt.claim.sub', '11111111-1111-4111-8111-111111111111', false)"
    )
    db.execute(
        "SELECT set_config('request.jwt.claims', %s, false)",
        (json.dumps({
            "sub": "11111111-1111-4111-8111-111111111111",
            "email": "owner1@example.test",
        }),),
    )
    try:
        slot = db.execute(
            "SELECT biz.record_slot(%s::jsonb)",
            (json.dumps({
                "broadcast_date": "2026-08-05",
                "channel_code": "NS",
                "product_name_ko": "테스트상품A",
                "source": "form",
                "entered_by": "위조된입력자",
            }),),
        ).fetchone()[0]
        assert slot["id"]
        result = db.execute(
            "SELECT biz.record_result(%s::jsonb)",
            (json.dumps({
                "slot_id": slot["id"],
                "stage": "provisional",
                "gross_amount": 100,
                "net_amount": 90,
                "source": "form",
                "entered_by": "위조된입력자",
            }),),
        ).fetchone()[0]
        assert result["id"]

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT biz.resolve_channel('NS')")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT biz.resolve_product('테스트상품A')")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    finally:
        db.execute("RESET ROLE")
        db.execute("SELECT set_config('request.jwt.claim.sub', '', false)")
        db.execute("SELECT set_config('request.jwt.claims', '', false)")


def test_anon_sees_nothing(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("SET ROLE anon")
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT * FROM biz.channels")
    finally:
        db.execute("RESET ROLE")


def test_membership_function_and_table_acl_is_closed(db):
    function_acl = {
        (schema, name, arguments): allowed
        for schema, name, arguments, allowed in db.execute(
            """select n.nspname,
                      p.proname,
                      pg_get_function_identity_arguments(p.oid),
                      has_function_privilege(
                        'authenticated', p.oid, 'EXECUTE'
                      )
                 from pg_proc p
                 join pg_namespace n on n.oid=p.pronamespace
                where (n.nspname='app' and p.proname in
                         ('is_active_member','is_active_owner',
                          'require_active_member','require_active_owner',
                          'raise_ppl_error','enforce_active_member_limit'))
                   or (n.nspname='biz' and p.proname in
                         ('record_slot','record_result',
                          '_record_slot_trusted','_record_result_trusted'))
                order by 1,2,3"""
        ).fetchall()
    }
    assert {
        key for key, allowed in function_acl.items() if allowed
    } == {
        ("app", "is_active_member", ""),
        ("app", "is_active_owner", ""),
        ("biz", "record_result", "p jsonb"),
        ("biz", "record_slot", "p jsonb"),
    }
    assert function_acl[("biz", "_record_slot_trusted", "p jsonb")] is False
    assert function_acl[("biz", "_record_result_trusted", "p jsonb")] is False
    assert db.execute(
        "select has_table_privilege('authenticated','app.members','SELECT')"
    ).fetchone()[0] is False
    assert db.execute(
        "select has_table_privilege('authenticated','app.members','INSERT')"
    ).fetchone()[0] is False


def test_member_owner_viewer_claimless_and_anon_acl_behavior(db):
    owner = "11111111-1111-4111-8111-111111111111"
    viewer = "22222222-2222-4222-8222-222222222222"
    db.execute(
        "insert into app.members(user_id,role,active,created_by) values "
        "(%s,'owner',true,%s),(%s,'viewer',true,%s)",
        (owner, owner, viewer, owner),
    )
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (owner,))
    assert db.execute("select app.is_active_member()").fetchone()[0] is True
    assert db.execute("select app.is_active_owner()").fetchone()[0] is True
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (viewer,))
    assert db.execute("select app.is_active_member()").fetchone()[0] is True
    assert db.execute("select app.is_active_owner()").fetchone()[0] is False
    db.execute("select set_config('request.jwt.claim.sub','',false)")
    assert db.execute("select app.is_active_member()").fetchone()[0] is False
    assert db.execute("select app.is_active_owner()").fetchone()[0] is False
    db.execute("reset role")
    db.execute("set role anon")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select app.is_active_member()")


def test_ppl_offer_task2_function_and_receipt_acl_is_closed(db):
    task2_names = (
        "ppl_rethrow_or_redact", "ppl_reference_snapshot_lock",
        "ppl_reference_created_at", "ppl_assert_no_forbidden_fields", "ppl_assert_keys",
        "ppl_required_text", "ppl_nullable_text", "ppl_int64",
        "ppl_decimal", "ppl_boolean", "ppl_integer", "ppl_timestamp",
        "ppl_date", "ppl_begin_command", "ppl_finish_command",
        "validate_ppl_vendor_body", "validate_ppl_choice_body",
        "validate_ppl_offer_body", "_record_ppl_vendor_revision",
        "_record_ppl_choice_set_revision", "_record_ppl_offer_revision",
        "create_ppl_vendor", "revise_ppl_vendor", "create_ppl_choice_set",
        "revise_ppl_choice_set", "record_ppl_offer_revision",
        "get_ppl_command_result", "list_ppl_reference_data",
    )
    rows = db.execute(
        """select n.nspname,p.proname,
                  pg_get_function_identity_arguments(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p
             join pg_namespace n on n.oid=p.pronamespace
            where p.proname=any(%s)
            order by 1,2,3""",
        (list(task2_names),),
    ).fetchall()
    assert {name for _, name, _, _, _ in rows} == set(task2_names)
    helper = db.execute(
        """select pg_get_function_identity_arguments(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE'),
                  pg_get_functiondef(p.oid)
             from pg_proc p
            where p.oid=to_regprocedure(
              'app.ppl_rethrow_or_redact(text,text,text,text,text,text)')"""
    ).fetchone()
    assert helper[:3] == (
        "p_sqlstate text, p_message text, p_detail_text text, p_hint text, "
        "p_schema_name text, p_constraint_name text",
        False, False,
    )
    helper_definition = helper[3].lower()
    assert "raise log using" in helper_definition
    assert "ppl_offer_public_error_redacted" in helper_definition
    assert "if not v_valid or v_code='ppl_internal' then" in helper_definition
    authenticated_allowed = {
        (schema, name, arguments)
        for schema, name, arguments, authenticated, _ in rows
        if authenticated
    }
    assert authenticated_allowed == {
        ("biz", "create_ppl_vendor", "p_command jsonb"),
        ("biz", "revise_ppl_vendor", "p_command jsonb"),
        ("biz", "create_ppl_choice_set", "p_command jsonb"),
        ("biz", "revise_ppl_choice_set", "p_command jsonb"),
        ("biz", "record_ppl_offer_revision", "p_command jsonb"),
        ("biz", "get_ppl_command_result", "p_request jsonb"),
        ("biz", "list_ppl_reference_data", "p_request jsonb"),
    }
    assert not any(anon for _, _, _, _, anon in rows)
    app_authenticated = db.execute(
        """select p.proname,pg_get_function_identity_arguments(p.oid)
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='app'
              and has_function_privilege('authenticated',p.oid,'EXECUTE')
            order by 1,2"""
    ).fetchall()
    assert app_authenticated == [
        ("is_active_member", ""),
        ("is_active_owner", ""),
    ]
    for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"):
        assert db.execute(
            "select has_table_privilege('authenticated',"
            "'app.command_receipts',%s)",
            (privilege,),
        ).fetchone()[0] is False
