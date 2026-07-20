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
    "biz.selling_cases",
    "biz.selling_case_revisions",
    "biz.hs_offers",
    "biz.hs_offer_revisions",
    "biz.selling_package_link_sets",
    "biz.selling_package_candidate_links",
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
