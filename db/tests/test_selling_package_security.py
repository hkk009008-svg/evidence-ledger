import json

import psycopg
import pytest


OWNER = "11111111-1111-4111-8111-111111111111"
PACKAGE_TABLES = (
    "selling_cases",
    "selling_case_revisions",
    "hs_offers",
    "hs_offer_revisions",
    "selling_package_link_sets",
    "selling_package_candidate_links",
)
PACKAGE_VIEWS = (
    "selling_case_heads",
    "hs_offer_heads",
    "selling_package_link_set_heads",
)
EVALUATION_TABLES = (
    "selling_package_scenario_sets",
    "selling_package_scenario_baselines",
    "selling_package_scenario_values",
    "selling_package_evaluation_batches",
    "selling_package_evaluations",
    "selling_package_evaluation_evidence",
)
PUBLIC_FUNCTIONS = {
    ("biz", "create_selling_case", "p_command jsonb"),
    ("biz", "revise_selling_case", "p_command jsonb"),
    ("biz", "record_hs_offer_revision", "p_command jsonb"),
    ("biz", "record_selling_package_candidate_links", "p_command jsonb"),
    ("biz", "record_selling_package_manual_scenarios", "p_command jsonb"),
    ("biz", "seal_selling_package_evaluation", "p_command jsonb"),
    ("biz", "record_selling_package_owner_decision", "p_command jsonb"),
    ("biz", "get_selling_package_capabilities", ""),
    ("biz", "get_selling_package_command_result", "p_request jsonb"),
    ("biz", "list_selling_products", "p_request jsonb"),
    ("biz", "list_selling_case_cards", "p_request jsonb"),
    ("biz", "list_hs_offer_cards", "p_request jsonb"),
    ("biz", "get_selling_package_scenario_requirements", "p_request jsonb"),
    ("biz", "get_selling_package_recommendation", "p_request jsonb"),
    ("biz", "get_selling_package_evidence", "p_request jsonb"),
    ("biz", "get_selling_package_revision_history", "p_request jsonb"),
}
PRIVATE_FUNCTIONS = {
    "sp_raise_error",
    "sp_rethrow_or_redact",
    "validate_selling_case_body",
    "validate_hs_offer_body",
    "validate_selling_package_links_body",
    "enforce_selling_case_revision_chain",
    "enforce_hs_offer_revision_chain",
    "enforce_selling_package_link_set_chain",
    "_record_selling_case_revision",
    "_record_hs_offer_revision",
    "_record_selling_package_candidate_links",
    "validate_selling_package_scenarios_body",
    "validate_selling_package_owner_decision_body",
    "enforce_selling_package_scenario_set_chain",
    "_record_selling_package_manual_scenarios",
    "_seal_selling_package_evaluation",
    "_record_selling_package_owner_decision",
}


def _add_owner(db):
    db.execute(
        "insert into app.members(user_id,role,active,created_by) "
        "values (%s,'owner',true,%s)",
        (OWNER, OWNER),
    )


def _auth(db):
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (OWNER,))
    db.execute(
        "select set_config('request.jwt.claims',%s,false)",
        (json.dumps({"sub": OWNER, "email": "owner@example.test"}),),
    )


def _reset(db):
    db.execute("reset role")
    db.execute("select set_config('request.jwt.claim.sub','',false)")
    db.execute("select set_config('request.jwt.claims','',false)")


def _relation_counts(db):
    _reset(db)
    result = {
        name: db.execute(f"select count(*) from biz.{name}").fetchone()[0]
        for name in PACKAGE_TABLES
    }
    result["receipts"] = db.execute(
        """select count(*) from app.command_receipts
            where operation in (
              'create_selling_case','revise_selling_case',
              'record_hs_offer_revision',
              'record_selling_package_candidate_links')"""
    ).fetchone()[0]
    result["evidence"] = db.execute(
        "select count(*) from trust.evidence"
    ).fetchone()[0]
    return result


def test_direct_table_writes_and_private_schema_reads_are_denied(db):
    _add_owner(db)
    before = _relation_counts(db)
    _auth(db)
    for table in PACKAGE_TABLES:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(f"select * from biz.{table}")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(f"delete from biz.{table}")
    for view in PACKAGE_VIEWS:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(f"select * from biz.{view}")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select * from app.command_receipts")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select app.validate_selling_case_body('{}'::jsonb,false)")
    assert _relation_counts(db) == before


def test_selling_package_function_relation_policy_and_sequence_acl_is_closed(db):
    names = {name for _, name, _ in PUBLIC_FUNCTIONS} | PRIVATE_FUNCTIONS
    rows = db.execute(
        """select n.nspname,p.proname,
                  pg_get_function_identity_arguments(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p
             join pg_namespace n on n.oid=p.pronamespace
            where p.proname=any(%s)
            order by 1,2,3""",
        (sorted(names),),
    ).fetchall()
    assert {name for _, name, _, _, _ in rows} == names
    assert {
        (schema, name, arguments)
        for schema, name, arguments, authenticated, _ in rows
        if authenticated
    } == PUBLIC_FUNCTIONS
    assert not any(anon for _, _, _, _, anon in rows)
    assert not any(
        authenticated
        for _, name, _, authenticated, _ in rows
        if name in PRIVATE_FUNCTIONS
    )

    relations = db.execute(
        """select c.relname,c.relkind,c.relrowsecurity,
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
            where n.nspname='biz' and c.relname=any(%s)
            order by c.relname""",
        (list(PACKAGE_TABLES + PACKAGE_VIEWS),),
    ).fetchall()
    assert {name for name, _, _, _, _ in relations} == set(
        PACKAGE_TABLES + PACKAGE_VIEWS
    )
    no_privileges = [False, False, False, False, False, False, False]
    for name, kind, rls, authenticated, anon in relations:
        assert authenticated == no_privileges
        assert anon == no_privileges
        if name in PACKAGE_TABLES:
            assert kind == "r"
            assert rls is True
        else:
            assert kind == "v"

    policies = db.execute(
        """select schemaname,tablename,policyname,roles::text,cmd,qual,with_check
             from pg_policies
            where schemaname='biz' and tablename=any(%s)
            order by tablename,policyname""",
        (list(PACKAGE_TABLES),),
    ).fetchall()
    assert policies == []

    sequences = db.execute(
        """select c.relname,
                  has_sequence_privilege('authenticated',c.oid,'USAGE') or
                  has_sequence_privilege('authenticated',c.oid,'SELECT') or
                  has_sequence_privilege('authenticated',c.oid,'UPDATE'),
                  has_sequence_privilege('anon',c.oid,'USAGE') or
                  has_sequence_privilege('anon',c.oid,'SELECT') or
                  has_sequence_privilege('anon',c.oid,'UPDATE')
             from pg_class c
             join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relkind='S'
              and c.relname=any(%s)
            order by c.relname""",
        ([name + "_id_seq" for name in PACKAGE_TABLES],),
    ).fetchall()
    assert {name for name, _, _ in sequences} == {
        name + "_id_seq" for name in PACKAGE_TABLES
    }
    assert not any(authenticated or anon for _, authenticated, anon in sequences)

    view_options = db.execute(
        """select c.relname,coalesce(c.reloptions,'{}'::text[])
             from pg_class c
             join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relname=any(%s)
            order by c.relname""",
        (list(PACKAGE_VIEWS),),
    ).fetchall()
    assert {name for name, _ in view_options} == set(PACKAGE_VIEWS)
    assert all("security_invoker=true" in options for _, options in view_options)

    private_relations = db.execute(
        """select c.relname,c.relrowsecurity,
                  has_table_privilege('authenticated',c.oid,'SELECT'),
                  has_table_privilege('anon',c.oid,'SELECT')
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='decision' and c.relname=any(%s)
            order by c.relname""",
        (list(EVALUATION_TABLES),),
    ).fetchall()
    assert {name for name, _, _, _ in private_relations} == set(
        EVALUATION_TABLES
    )
    assert all(rls and not authenticated and not anon
               for _, rls, authenticated, anon in private_relations)

    owner_relation = db.execute(
        """select c.relrowsecurity,
                  has_table_privilege('authenticated',c.oid,'SELECT'),
                  has_table_privilege('authenticated',c.oid,'INSERT'),
                  has_table_privilege('anon',c.oid,'SELECT')
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz'
              and c.relname='selling_package_owner_decisions'"""
    ).fetchone()
    assert owner_relation == (True, True, False, False)


def test_selling_package_reads_avoid_mutable_metric_views_and_close_grants(db):
    definitions = db.execute(
        """select p.proname,pg_get_functiondef(p.oid),p.provolatile,p.prosecdef,
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='biz' and p.proname=any(%s)
            order by p.proname""",
        (list(READ_FUNCTIONS := sorted(
            name for schema, name, _ in PUBLIC_FUNCTIONS
            if name.startswith((
                "get_selling_", "list_selling_", "list_hs_offer_",
            ))
        )),),
    ).fetchall()
    assert len(READ_FUNCTIONS) == 9
    assert [name for name, *_ in definitions] == READ_FUNCTIONS
    for name, definition, volatility, security_definer, authenticated, anon in definitions:
        assert "biz.slot_pnl" not in definition
        assert "biz.ppl_monthly" not in definition
        assert security_definer is True
        assert authenticated is True
        assert anon is False
        assert volatility in {"s", "v"}


def test_selling_package_error_boundary_preserves_invalid_cursor_code(db):
    definition = db.execute(
        """select pg_get_functiondef(p.oid)
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='app' and p.proname='sp_rethrow_or_redact'"""
    ).fetchone()[0]
    assert "PPL_INVALID_CURSOR" in definition
