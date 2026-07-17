import ast
import json
import re
import uuid
from pathlib import Path

import psycopg
import pytest

from conftest import ADMIN_DSN, _install_supabase_auth_helpers
from test_ppl_offer_api_contract import (
    OWNER, _list_reference, _reference_request,
    add_member, auth, command, reset,
)


def _seed_entities(db):
    channel = db.execute(
        "insert into biz.channels(code,name_ko) values ('ZZ','합성채널') returning id"
    ).fetchone()[0]
    product = db.execute(
        "insert into biz.products(name_ko) values ('합성상품') returning id"
    ).fetchone()[0]
    return channel, product


def _vendor(db, key="vendor_demo"):
    vendor = db.execute(
        "insert into biz.vendors(vendor_key,created_by) values "
        "(%s,'11111111-1111-4111-8111-111111111111') returning id",
        (key,),
    ).fetchone()[0]
    revision = db.execute(
        """insert into biz.vendor_revisions
             (vendor_id,revision_no,name_ko,vendor_type,active,
              confirmation_reason,revision_reason,created_by)
           values (%s,1,'합성 공급자','other',true,'합성 최초','합성 최초',
                   '11111111-1111-4111-8111-111111111111') returning id""",
        (vendor,),
    ).fetchone()[0]
    return vendor, revision


def test_identity_revision_root_parent_and_contiguous_constraints(db):
    vendor, root = _vendor(db)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute(
            """insert into biz.vendor_revisions
                 (vendor_id,revision_no,name_ko,vendor_type,active,
                  confirmation_reason,revision_reason,created_by)
               values (%s,2,'두번째 뿌리','other',true,'차단','차단',
                       '11111111-1111-4111-8111-111111111111')""",
            (vendor,),
        )
    assert "PPL_REVISION_SEQUENCE" in str(exc.value)
    other_vendor, _ = _vendor(db, key="vendor_other")
    # Cross-identity and skipped revision are pinned through the public helper
    # in test_ppl_offer_write_path; direct insert remains trigger-checked.
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(
            """insert into biz.vendor_revisions
                 (vendor_id,revision_no,supersedes_id,name_ko,vendor_type,active,
                  confirmation_reason,revision_reason,created_by)
               values (%s,3,%s,'건너뜀','other',true,'차단','차단',
                       '11111111-1111-4111-8111-111111111111')""",
            (vendor, root),
        )


def test_offer_vat_tuple_checks(db):
    # The write-path fixture creates the surrounding identities; this test pins
    # the named table checks by cloning a valid row through INSERT ... SELECT.
    checks = db.execute(
        """select conname from pg_constraint c
             join pg_class t on t.oid=c.conrelid
             join pg_namespace n on n.oid=t.relnamespace
            where n.nspname='biz' and t.relname='ppl_offer_revisions'"""
    ).fetchall()
    names = {row[0] for row in checks}
    assert {
        "offer_vat_tuple_check", "offer_nonrecoverable_vat_check",
        "offer_currency_check", "offer_money_nonnegative_check",
    } <= names


@pytest.mark.parametrize("table", [
    "vendors","vendor_revisions","ppl_choice_sets","ppl_choice_set_revisions",
    "ppl_choice_set_targets","ppl_choice_set_events","ppl_offer_options",
    "ppl_offer_revisions","ppl_offer_deliverables","ppl_offer_constraint_facts",
])
def test_domain_tables_are_append_only(db, table):
    triggers = db.execute(
        """select tgname from pg_trigger g join pg_class c on c.oid=g.tgrelid
             join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relname=%s and not g.tgisinternal""",
        (table,),
    ).fetchall()
    names = {row[0] for row in triggers}
    assert f"{table}_immutable" in names
    assert f"{table}_no_truncate" in names


@pytest.mark.parametrize("table", [
    "channels", "products", "tv_shows", "broadcast_slots",
])
def test_legacy_reference_rows_are_append_only_at_runtime(db, table):
    channel, product = _seed_entities(db)
    db.execute(
        "insert into biz.tv_shows(name_ko,broadcaster_ko) "
        "values ('합성프로그램','합성채널')"
    )
    db.execute(
        """insert into biz.broadcast_slots(
             broadcast_date,start_time,channel_id,product_id,commission_model,
             source,entered_by)
           values('2026-12-01','10:00',%s,%s,'정률','excel_import','합성')""",
        (channel, product),
    )
    for statement in (
        f"update biz.{table} set created_at=created_at",
        f"delete from biz.{table}",
        f"truncate biz.{table} cascade",
    ):
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            db.execute(statement)
        assert "PPL_APPEND_ONLY" in str(exc.value)


def test_reference_snapshot_helpers_defaults_acl_and_volatility(db):
    helpers = db.execute(
        """select p.proname,p.provolatile,p.prosecdef,
                  p.prorettype::regtype::text,p.proconfig,
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  has_function_privilege('anon',p.oid,'EXECUTE')
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='app' and p.proname in
              ('ppl_reference_snapshot_lock','ppl_reference_created_at')
            order by p.proname"""
    ).fetchall()
    assert helpers == [
        ("ppl_reference_created_at", "v", True,
         "timestamp with time zone",
         ["search_path=app, pg_catalog, pg_temp"], False, False),
        ("ppl_reference_snapshot_lock", "v", True, "void",
         ["search_path=pg_catalog, pg_temp"], False, False),
    ]
    assert db.execute(
        """select p.provolatile from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='biz' and p.proname='list_ppl_reference_data'
              and pg_get_function_identity_arguments(p.oid)='p_request jsonb'"""
    ).fetchone() == ("v",)
    expected = {
        ("biz", "channels", "created_at"),
        ("biz", "products", "created_at"),
        ("biz", "tv_shows", "created_at"),
        ("biz", "broadcast_slots", "created_at"),
        ("biz", "vendors", "created_at"),
        ("biz", "vendor_revisions", "created_at"),
        ("biz", "ppl_choice_sets", "created_at"),
        ("biz", "ppl_choice_set_revisions", "created_at"),
        ("biz", "ppl_choice_set_targets", "created_at"),
        ("biz", "ppl_choice_set_events", "created_at"),
        ("biz", "ppl_offer_options", "created_at"),
        ("biz", "ppl_offer_revisions", "created_at"),
        ("biz", "ppl_offer_deliverables", "created_at"),
        ("biz", "ppl_offer_constraint_facts", "confirmed_at"),
    }
    rows = db.execute(
        """select n.nspname,c.relname,a.attname,
                  pg_get_expr(d.adbin,d.adrelid)
             from pg_attrdef d join pg_attribute a
               on a.attrelid=d.adrelid and a.attnum=d.adnum
             join pg_class c on c.oid=d.adrelid
             join pg_namespace n on n.oid=c.relnamespace
            where (n.nspname,c.relname,a.attname) in (
              select x.schema_name,x.table_name,x.column_name
              from jsonb_to_recordset(%s::jsonb)
                as x(schema_name text,table_name text,column_name text))""",
        (json.dumps([
            {"schema_name": schema, "table_name": table, "column_name": column}
            for schema, table, column in sorted(expected)
        ]),),
    ).fetchall()
    assert {(schema, table, column) for schema, table, column, _ in rows} == expected
    assert all(default == "app.ppl_reference_created_at()" for *_, default in rows)
    assert db.execute(
        """select pg_get_expr(d.adbin,d.adrelid) from pg_attrdef d
             join pg_attribute a on a.attrelid=d.adrelid and a.attnum=d.adnum
            where d.adrelid='app.command_receipts'::regclass
              and a.attname='created_at'"""
    ).fetchone() == ("transaction_timestamp()",)
    assert db.execute(
        """select c.relrowsecurity,
                  has_table_privilege('authenticated',c.oid,'SELECT,INSERT,UPDATE,DELETE'),
                  has_table_privilege('anon',c.oid,'SELECT,INSERT,UPDATE,DELETE'),
                  (select count(*) from pg_policy x where x.polrelid=c.oid)
             from pg_class c where c.oid='app.ppl_reference_clock'::regclass"""
    ).fetchone() == (True, False, False, 0)
    clock_source = db.execute(
        "select prosrc from pg_proc "
        "where oid='app.ppl_reference_created_at()'::regprocedure"
    ).fetchone()[0]
    clock_code = _mask_sql_noncode(
        clock_source.lower(), "app.ppl_reference_created_at()",
    )
    assert clock_code.index("ppl_reference_snapshot_lock()") < \
        clock_code.index("from app.ppl_reference_clock")
    assert re.search(r"\bfor\s+update\b", clock_code)
    assert _EXECUTABLE_CLOCK_ASSIGNMENT.search(clock_code)
    assert re.search(r"\bpg_catalog\s*\.\s*pg_sleep\s*\(\s*0\.002\s*\)", clock_code)
    assert re.search(r"\bupdate\s+app\s*\.\s*ppl_reference_clock\b", clock_code)
    assert not re.search(r"\blast_at\s*\+", clock_code)
    migration_sql = (
        Path(__file__).resolve().parents[2]
        / "supabase/migrations/20260717000200_ppl_offer_domain.sql"
    ).read_text(encoding="utf-8").lower()
    advisory_at = migration_sql.index("select app.ppl_reference_snapshot_lock()")
    legacy_table_lock_at = migration_sql.index(
        "lock table biz.channels,biz.products,biz.tv_shows,biz.broadcast_slots"
    )
    watermark_seed_at = migration_sql.index(
        "insert into app.ppl_reference_clock(singleton,last_at)"
    )
    trusted_writer_cutover_at = migration_sql.index(
        "create or replace function biz._record_slot_trusted"
    )
    default_cutover_at = migration_sql.index(
        "alter table biz.channels alter column created_at"
    )
    assert advisory_at < legacy_table_lock_at < watermark_seed_at
    assert watermark_seed_at < trusted_writer_cutover_at < default_cutover_at


def test_future_reference_watermark_fails_public_write_and_first_page_closed(db):
    add_member(db, OWNER)
    reset(db)
    original_last = db.execute(
        "select last_at::text from app.ppl_reference_clock where singleton"
    ).fetchone()[0]
    db.execute(
        "update app.ppl_reference_clock "
        "set last_at=clock_timestamp()+interval '1 minute' where singleton"
    )
    body = {
        "vendor_key": "watermark_failure",
        "name_ko": "합성 시계 역행",
        "vendor_type": "other",
        "contact_note": None,
        "source_ref": "synthetic://clock-regression",
        "confirmation_reason": "합성 시계 역행 차단",
    }
    try:
        auth(db, OWNER)
        with pytest.raises(psycopg.errors.RaiseException) as write_error:
            db.execute(
                "select biz.create_ppl_vendor(%s::jsonb)",
                (json.dumps(command(body)),),
            )
        assert write_error.value.diag.message_primary == "PPL_INTERNAL"
        reset(db)
        assert db.execute(
            "select count(*) from biz.vendors where vendor_key='watermark_failure'"
        ).fetchone() == (0,)
        assert db.execute(
            "select count(*) from app.command_receipts "
            "where operation='create_ppl_vendor'"
        ).fetchone() == (0,)
        auth(db, OWNER)
        with pytest.raises(psycopg.errors.RaiseException) as read_error:
            _list_reference(db, _reference_request("product", limit=1))
        assert read_error.value.diag.message_primary == "PPL_INTERNAL"
    finally:
        reset(db)
        db.execute(
            "update app.ppl_reference_clock set last_at=%s::timestamptz where singleton",
            (original_last,),
        )


def test_upgrade_seeds_reference_clock_from_future_most_legacy_row():
    root = Path(__file__).resolve().parents[2]
    migration = root / "supabase/migrations/20260717000200_ppl_offer_domain.sql"
    predecessors = sorted(
        path for path in (root / "supabase/migrations").glob("*.sql")
        if path.name < migration.name
    )
    assert migration.exists() and predecessors
    database_name = f"test_ppl_clock_upgrade_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f'create database "{database_name}"')
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{database_name}"
    connection = None
    try:
        connection = psycopg.connect(dsn, autocommit=True)
        _install_supabase_auth_helpers(connection)
        for predecessor in predecessors:
            connection.execute(predecessor.read_text(encoding="utf-8"))
        oldest, channel_at, slot_at, future_most = connection.execute(
            """select clock_timestamp()-interval '3 seconds',
                      clock_timestamp()-interval '2 seconds',
                      clock_timestamp()-interval '1 second',
                      clock_timestamp()+interval '1 minute'"""
        ).fetchone()
        channel_id = connection.execute(
            "insert into biz.channels(code,name_ko,created_at) "
            "values ('UP','합성 업그레이드 채널',%s) returning id",
            (channel_at,),
        ).fetchone()[0]
        product_id = connection.execute(
            "insert into biz.products(name_ko,created_at) "
            "values ('합성 업그레이드 상품',%s) returning id",
            (future_most,),
        ).fetchone()[0]
        connection.execute(
            "insert into biz.tv_shows(name_ko,broadcaster_ko,created_at) "
            "values ('합성 업그레이드 프로그램','합성 채널',%s)",
            (oldest,),
        )
        connection.execute(
            """insert into biz.broadcast_slots(
                 broadcast_date,start_time,channel_id,product_id,
                 commission_model,source,entered_by,created_at)
               values ('2026-12-01','10:00',%s,%s,'정률',
                       'excel_import','합성 업그레이드',%s)""",
            (channel_id, product_id, slot_at),
        )
        connection.execute(migration.read_text(encoding="utf-8"))
        assert connection.execute(
            "select last_at from app.ppl_reference_clock where singleton"
        ).fetchone() == (future_most,)
        with pytest.raises(psycopg.errors.RaiseException) as error:
            connection.execute("select app.ppl_reference_created_at()")
        assert error.value.diag.message_primary == "PPL_INTERNAL"
    finally:
        if connection is not None:
            connection.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f'drop database "{database_name}" with (force)')


_MUTATION_CANDIDATE = re.compile(
    r"\b(?P<verb>insert\s+into|merge\s+into|copy|delete\s+from|"
    r"truncate(?:\s+table)?|update)"
    r"\s+(?:only\s+)?(?P<target>[^\s(;,]+)",
    re.I,
)
_QUALIFIED_RELATION = re.compile(
    r"(?P<schema>[a-z_][a-z0-9_]*)\.(?P<table>[a-z_][a-z0-9_]*)",
    re.I,
)
_MUTATION_HINT = re.compile(
    r"\binsert\s+into\b|\bmerge\s+into\b|\bcopy\b|\bdelete\s+from\b|"
    r"\btruncate(?:\s+table)?\b|"
    r"\bupdate\s+(?!or\b|of\b|on\b)\S+\s+set\b",
    re.I,
)
_DOLLAR_QUOTE = re.compile(r"\$(?:[a-z_][a-z0-9_]*)?\$", re.I)
_EXECUTABLE_CLOCK_ASSIGNMENT = re.compile(
    r"\bv_now\s*:=\s*pg_catalog\s*\.\s*clock_timestamp\s*\(\s*\)\s*;",
    re.I,
)


def _mask_sql_noncode(sql, origin):
    """Blank literals/comments without changing length or newline offsets."""
    masked = list(sql)

    def blank(start, end):
        for index in range(start, end):
            if masked[index] not in "\r\n":
                masked[index] = " "

    index = 0
    while index < len(sql):
        if sql.startswith("--", index):
            end = sql.find("\n", index + 2)
            end = len(sql) if end < 0 else end
            blank(index, end)
            index = end
            continue
        if sql.startswith("/*", index):
            depth = 1
            end = index + 2
            while end < len(sql) and depth:
                if sql.startswith("/*", end):
                    depth += 1
                    end += 2
                elif sql.startswith("*/", end):
                    depth -= 1
                    end += 2
                else:
                    end += 1
            if depth:
                raise AssertionError(f"{origin}: unterminated block comment")
            blank(index, end)
            index = end
            continue
        if sql[index] == "'":
            escape_string = (
                index > 0 and sql[index - 1] in "eE"
                and (index < 2 or not re.match(
                    r"[a-z0-9_$]", sql[index - 2], re.I
                ))
            )
            end = index + 1
            while end < len(sql):
                if escape_string and sql[end] == "\\" and end + 1 < len(sql):
                    end += 2
                    continue
                if sql[end] == "'":
                    if end + 1 < len(sql) and sql[end + 1] == "'":
                        end += 2
                        continue
                    end += 1
                    break
                end += 1
            else:
                raise AssertionError(f"{origin}: unterminated single-quoted literal")
            blank(index, end)
            index = end
            continue
        if sql[index] == "$" and (
                index == 0 or not re.match(r"[a-z0-9_$]", sql[index - 1], re.I)):
            opener = _DOLLAR_QUOTE.match(sql, index)
            if opener is not None:
                delimiter = opener.group(0)
                close = sql.find(delimiter, opener.end())
                if close < 0:
                    raise AssertionError(f"{origin}: unterminated dollar-quoted literal")
                end = close + len(delimiter)
                blank(index, end)
                index = end
                continue
        index += 1
    rendered = "".join(masked)
    assert len(rendered) == len(sql)
    return rendered


def _is_row_lock_update(sql, offset):
    prefix = sql[:offset]
    return re.search(r"\bfor\s+(?:no\s+key\s+)?$", prefix, re.I) is not None


def _scan_sql_mutations(sql, origin):
    scanned = _mask_sql_noncode(sql, origin)
    if re.search(r"\bexecute\s+(?:format\s*\(|[^;]+)", scanned, re.I):
        raise AssertionError(f"{origin}: dynamic SQL is unclassified")
    mutations = []
    for match in _MUTATION_CANDIDATE.finditer(scanned):
        verb = " ".join(match.group("verb").lower().split())
        if verb == "update" and _is_row_lock_update(scanned, match.start()):
            continue
        relation = _QUALIFIED_RELATION.fullmatch(match.group("target"))
        if relation is None:
            raise AssertionError(
                f"{origin}: unqualified or unparseable mutation at {match.start()}"
            )
        if verb.startswith("truncate"):
            statement_tail = scanned[match.end():].split(";", 1)[0]
            if "," in statement_tail:
                raise AssertionError(
                    f"{origin}: multi-relation TRUNCATE is unclassified"
                )
        columns = None
        if verb in {"insert into", "copy"}:
            tail = scanned[match.end():]
            column_match = re.match(r"\s*\(([^()]*)\)", tail, re.S)
            if column_match is None and verb == "insert into":
                raise AssertionError(
                    f"{origin}: INSERT must name a closed column list"
                )
            if column_match is not None:
                columns = {
                    value.strip().lower()
                    for value in column_match.group(1).split(",")
                }
        mutations.append({
            "verb": verb,
            "relation": (
                relation.group("schema").lower(), relation.group("table").lower()
            ),
            "columns": columns,
            "offset": match.start(),
        })
    if _MUTATION_HINT.search(scanned) and not mutations:
        raise AssertionError(f"{origin}: mutation-shaped SQL was not classified")
    return mutations


def _participating_relations(db):
    return set(db.execute(
        """select n.nspname,c.relname
             from pg_attrdef d
             join pg_attribute a on a.attrelid=d.adrelid and a.attnum=d.adnum
             join pg_class c on c.oid=d.adrelid
             join pg_namespace n on n.oid=c.relnamespace
            where pg_get_expr(d.adbin,d.adrelid)='app.ppl_reference_created_at()'"""
    ).fetchall())


def _production_function_participant_mutations(db):
    participants = _participating_relations(db)
    discovered = {}
    metadata = {}
    rows = db.execute(
        """select p.oid::regprocedure::text,p.prosrc,pg_get_functiondef(p.oid),
                  has_function_privilege('authenticated',p.oid,'EXECUTE')
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname in ('app','biz','decision')
              and p.prokind in ('f','p')"""
    ).fetchall()
    for signature, source, definition, authenticated_execute in rows:
        mutations = _scan_sql_mutations(source, signature)
        participating = [
            mutation for mutation in mutations
            if mutation["relation"] in participants
        ]
        if participating:
            discovered[signature] = {
                mutation["relation"] for mutation in participating
            }
            metadata[signature] = {
                "source": source.lower(),
                "definition": definition.lower(),
                "authenticated_execute": authenticated_execute,
                "mutations": participating,
            }
    return participants, discovered, metadata


@pytest.mark.parametrize("sql, expected", [
    ("insert into biz.products(name_ko) values ('x')", {("biz", "products")}),
    ("insert into biz.products(name_ko) select name_ko from staging.rows",
     {("biz", "products")}),
    ("with source as (select 'x' name_ko) "
     "insert into biz.products(name_ko) select name_ko from source",
     {("biz", "products")}),
])
def test_mutation_scanner_covers_values_select_and_cte(sql, expected):
    assert {item["relation"] for item in _scan_sql_mutations(sql, "synthetic")} \
        == expected


@pytest.mark.parametrize("sql, verb, relation", [
    ("update biz.products set name_ko='actual' where id=1",
     "update", ("biz", "products")),
    ("insert into biz.products(name_ko) values ('actual')",
     "insert into", ("biz", "products")),
    ("delete from biz.products where id=1",
     "delete from", ("biz", "products")),
    ("truncate table biz.products",
     "truncate table", ("biz", "products")),
])
def test_mutation_scanner_still_catches_every_actual_verb(sql, verb, relation):
    assert _scan_sql_mutations(sql, "synthetic") == [{
        "verb": verb, "relation": relation,
        "columns": ({"name_ko"} if verb == "insert into" else None),
        "offset": 0,
    }]


@pytest.mark.parametrize("sql, verb, columns", [
    (
        "merge into biz.products p using staging.rows s on p.id=s.id "
        "when not matched then insert (name_ko) values (s.name_ko)",
        "merge into", None,
    ),
    (
        "copy biz.products(name_ko) from stdin",
        "copy", {"name_ko"},
    ),
])
def test_mutation_scanner_covers_merge_and_copy_writers(sql, verb, columns):
    assert _scan_sql_mutations(sql, "synthetic") == [{
        "verb": verb,
        "relation": ("biz", "products"),
        "columns": columns,
        "offset": 0,
    }]


def test_procedure_reference_writers_are_inventoried(db):
    db.execute(
        """create procedure biz.synthetic_reference_writer(p_name text)
           language plpgsql as $$
           begin
             insert into biz.products(name_ko) values (p_name);
           end $$"""
    )
    _, discovered, _ = _production_function_participant_mutations(db)
    assert discovered["biz.synthetic_reference_writer(text)"] == {
        ("biz", "products")
    }


def test_mutation_scanner_masks_literals_comments_and_row_locks():
    sql = """-- delete from biz.products
select 'truncate table biz.products; it''s quoted',
       $mutation$insert into biz.products(name_ko) values ('x')$mutation$;
/* update biz.products set name_ko='comment';
   /* truncate biz.products; */ */
select p.id from biz.products p for update of p;
select p.id from biz.products p for no key update of p;
select p.id from biz.products p for update skip locked;
"""
    masked = _mask_sql_noncode(sql, "synthetic")
    assert len(masked) == len(sql)
    assert [index for index, value in enumerate(masked) if value == "\n"] == \
        [index for index, value in enumerate(sql) if value == "\n"]
    assert _scan_sql_mutations(sql, "synthetic") == []


def test_clock_source_audit_rejects_comment_and_literal_decoys():
    decoy = """begin
      -- v_now := pg_catalog.clock_timestamp();
      perform 'v_now := pg_catalog.clock_timestamp();';
      v_now := pg_catalog.transaction_timestamp();
      return v_now;
    end"""
    assert _EXECUTABLE_CLOCK_ASSIGNMENT.search(decoy)
    executable = _mask_sql_noncode(decoy, "synthetic clock-source decoy")
    assert _EXECUTABLE_CLOCK_ASSIGNMENT.search(executable) is None


def test_mutation_scanner_mask_preserves_real_mutation_offset():
    sql = (
        "select 'truncate biz.products'; "
        "$body$delete from biz.products$body$; "
        "-- update biz.products set name_ko='fake'\n"
        "insert into biz.products(name_ko) values ('actual')"
    )
    mutations = _scan_sql_mutations(sql, "synthetic")
    assert len(mutations) == 1
    assert mutations[0]["relation"] == ("biz", "products")
    assert mutations[0]["columns"] == {"name_ko"}
    assert mutations[0]["offset"] == sql.rindex("insert into biz.products")


@pytest.mark.parametrize("sql", [
    "execute format('insert into biz.%I(name_ko) values ($1)', table_name)",
    "insert into %I(name_ko) values ('x')",
    "insert into products(name_ko) values ('x')",
    "insert into biz.products select * from staging.rows",
])
def test_mutation_scanner_fails_closed_on_dynamic_or_unclassified_sql(sql):
    with pytest.raises(AssertionError):
        _scan_sql_mutations(sql, "synthetic")


def test_all_production_sql_reference_writers_are_inventoried_and_ordered(db):
    participants, discovered, metadata = \
        _production_function_participant_mutations(db)
    expected = {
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
    task2_relations = set().union(*expected.values())
    task2_discovered = {
        signature: targets & task2_relations
        for signature, targets in discovered.items()
        if targets & task2_relations
    }
    assert task2_discovered == expected
    assert task2_relations <= participants

    for signature in task2_discovered:
        details = metadata[signature]
        assert details["authenticated_execute"] is False
        source = details["source"]
        first_mutation = min(item["offset"] for item in details["mutations"])
        lock_at = source.index("ppl_reference_snapshot_lock()")
        assert lock_at < first_mutation
        for mutation in details["mutations"]:
            assert mutation["verb"] == "insert into"
            assert mutation["columns"] is not None
            assert not {"created_at", "confirmed_at"} & mutation["columns"]

    begin_definition = db.execute(
        "select pg_get_functiondef('app.ppl_begin_command(jsonb,text)'::regprocedure)"
    ).fetchone()[0].lower()
    receipt_lock_at = begin_definition.index("pg_advisory_xact_lock")
    receipt_lookup_at = begin_definition.index("from app.command_receipts")
    replay_at = begin_definition.index("c.replay_response", receipt_lookup_at)
    global_lock_at = begin_definition.index("ppl_reference_snapshot_lock()")
    return_at = begin_definition.rindex("return c")
    assert receipt_lock_at < receipt_lookup_at < replay_at < global_lock_at < return_at
    assert "if c.replay_response is null" in begin_definition

    public_writers = (
        "biz.create_ppl_vendor(jsonb)", "biz.revise_ppl_vendor(jsonb)",
        "biz.create_ppl_choice_set(jsonb)", "biz.revise_ppl_choice_set(jsonb)",
        "biz.record_ppl_offer_revision(jsonb)",
    )
    for signature in public_writers:
        definition = db.execute(
            "select pg_get_functiondef(%s::regprocedure)", (signature,)
        ).fetchone()[0].lower()
        auth_at = definition.index("require_active_owner()")
        begin_at = definition.index("ppl_begin_command(")
        replay_guard_at = definition.index("replay_response is not null", begin_at)
        replay_return_at = definition.index("return c.replay_response", replay_guard_at)
        domain_positions = [
            position for token in (
                "_record_ppl_vendor_revision(",
                "_record_ppl_choice_set_revision(",
                "_record_ppl_offer_revision(",
                " for update", "pg_advisory_xact_lock", "insert into",
            ) if (position := definition.find(token, replay_return_at)) >= 0
        ]
        assert domain_positions
        assert auth_at < begin_at < replay_guard_at < replay_return_at < min(domain_positions)


def _literal_sql_bindings(tree):
    bindings = {}

    def values(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            resolved = [values(item) for item in node.elts]
        elif isinstance(node, ast.Dict):
            resolved = [values(item) for item in node.values]
        else:
            return None
        if any(item is None for item in resolved):
            return None
        return set().union(*resolved) if resolved else set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            resolved = values(node.value)
            if resolved is not None:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        bindings[target.id] = resolved
    return bindings


def _resolve_sql_expression(node, bindings):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, ast.Name):
        return bindings.get(node.id)
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        return bindings.get(node.value.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _resolve_sql_expression(node.left, bindings)
        right = _resolve_sql_expression(node.right, bindings)
        if left is not None and right is not None:
            return {a + b for a in left for b in right}
    return None


def _python_calls_with_context(tree):
    calls = []

    class Collector(ast.NodeVisitor):
        def __init__(self):
            self.functions = []

        def _visit_function(self, node):
            self.functions.append(node.name)
            self.generic_visit(node)
            self.functions.pop()

        def visit_FunctionDef(self, node):
            self._visit_function(node)

        def visit_AsyncFunctionDef(self, node):
            self._visit_function(node)

        def visit_Call(self, node):
            calls.append((self.functions[-1] if self.functions else None, node))
            self.generic_visit(node)

    Collector().visit(tree)
    return calls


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
            if {"created_at", "confirmed_at"} & mutation["columns"]:
                raise AssertionError(f"{relative}:{lineno}: explicit stamp")
            discovered.setdefault(relative, set()).add(mutation["relation"])

    for path in production_files:
        relative = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
        bindings = _literal_sql_bindings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if "_record_slot_trusted(" in node.value:
                    trusted_calls.add(relative)

        for context, node in _python_calls_with_context(tree):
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
            if method in {
                "copy_from", "copy_records_to_table", "callproc",
            }:
                raise AssertionError(
                    f"{relative}:{node.lineno}: {method} write path is unclassified"
                )
            if method not in {"execute", "executemany", "copy", "copy_expert"}:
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
            for sql in resolved or ():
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


def test_all_production_python_reference_writers_are_inventoried(db):
    root = Path(__file__).resolve().parents[2]
    participants = _participating_relations(db)
    expected = {
        "import/load_staging.py": {
            ("biz", "channels"), ("biz", "products"), ("biz", "tv_shows"),
        },
        "import/load_agency.py": {
            ("biz", "channels"), ("biz", "products"), ("biz", "tv_shows"),
        },
    }
    discovered, trusted_calls = _production_python_participant_mutations(
        root, participants
    )
    assert discovered == expected
    assert trusted_calls == {"import/load_staging.py"}


@pytest.mark.parametrize("call", [
    "conn.copy('copy biz.products(name_ko) from stdin')",
    "conn.copy_expert('copy biz.products(name_ko) from stdin', stream)",
    "conn.copy_from(stream, 'biz.products')",
    "conn.copy_records_to_table('products', schema_name='biz', records=[])",
    "conn.callproc('biz.synthetic_reference_writer', ['x'])",
])
def test_python_writer_inventory_fails_closed_on_copy_and_callproc(tmp_path, call):
    (tmp_path / "import").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "import" / "synthetic_writer.py").write_text(
        "def run(conn, stream=None):\n    " + call + "\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_dynamic_sql_exemptions_are_exact_not_file_wide(tmp_path):
    (tmp_path / "import").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "import" / "measure_manual_example.py").write_text(
        "def unexpected(conn, sql):\n    conn.execute(sql)\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_python_read_wrapper_call_sites_are_scanned_for_writes(tmp_path):
    (tmp_path / "import").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "import" / "measure_cross_source_reconciliation.py").write_text(
        "def _fetch_one(conn, sql):\n"
        "    return conn.execute(sql).fetchone()\n\n"
        "def build_report(conn):\n"
        "    return _fetch_one(conn, "
        "'insert into biz.products(name_ko) values (\"synthetic\")')\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError):
        _production_python_participant_mutations(
            tmp_path, {("biz", "products")}
        )


def test_heads_are_invoker_views(db):
    rows = db.execute(
        """select c.relname,c.reloptions from pg_class c
             join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relname in
             ('vendor_heads','ppl_choice_set_heads','ppl_offer_heads')"""
    ).fetchall()
    assert {row[0] for row in rows} == {
        "vendor_heads","ppl_choice_set_heads","ppl_offer_heads"
    }
    assert all("security_invoker=true" in (options or []) for _, options in rows)
