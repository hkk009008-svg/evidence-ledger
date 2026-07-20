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
        "biz.record_ppl_owner_decision(jsonb)",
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
