import concurrent.futures
import json

import psycopg
import pytest

OWNER = "11111111-1111-4111-8111-111111111111"
VIEWER = "22222222-2222-4222-8222-222222222222"
OUTSIDER = "33333333-3333-4333-8333-333333333333"
THIRD_A = "44444444-4444-4444-8444-444444444444"
THIRD_B = "55555555-5555-4555-8555-555555555555"


def _member(db, user_id, role="owner", active=True):
    db.execute(
        """insert into app.members
             (user_id, role, active, created_by, revoked_at, revoked_by)
           values (%s, %s, %s, %s,
                   case when %s then null else transaction_timestamp() end,
                   case when %s then null else %s::uuid end)""",
        (user_id, role, active, OWNER, active, active, OWNER),
    )


def _auth(db, user_id, email="synthetic@example.test"):
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub', %s, false)", (user_id,))
    db.execute(
        "select set_config('request.jwt.claims', %s, false)",
        (json.dumps({"sub": user_id, "email": email}),),
    )


def _reset(db):
    db.execute("reset role")
    db.execute("select set_config('request.jwt.claim.sub', '', false)")
    db.execute("select set_config('request.jwt.claims', '', false)")


def _seed_visible(db):
    db.execute("insert into biz.channels(code,name_ko) values ('ZZ','합성채널')")
    db.execute("insert into biz.products(name_ko) values ('합성상품')")


def _slot_payload():
    return {
        "broadcast_date": "2026-12-01",
        "channel_code": "ZZ",
        "product_name_ko": "합성상품",
        "commission_model": "정률",
        "commission_rate": 0.1,
        "source": "excel_import",
        "entered_by": "spoof",
    }


def test_active_owner_reads_and_mutates(db):
    _member(db, OWNER)
    _seed_visible(db)
    _auth(db, OWNER, "owner@example.test")
    assert db.execute("select code from biz.channels").fetchall() == [("ZZ",)]
    result = db.execute(
        "select biz.record_slot(%s::jsonb)", (json.dumps(_slot_payload()),)
    ).fetchone()[0]
    assert result["id"] > 0
    _reset(db)
    assert db.execute(
        "select source, entered_by from biz.broadcast_slots where id=%s",
        (result["id"],),
    ).fetchone() == ("form", "owner@example.test")


def test_active_viewer_reads_but_cannot_mutate(db):
    _member(db, VIEWER, role="viewer")
    _seed_visible(db)
    _auth(db, VIEWER)
    assert db.execute("select code from biz.channels").fetchall() == [("ZZ",)]
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        db.execute("select biz.record_slot(%s::jsonb)", (json.dumps(_slot_payload()),))
    assert "PPL_NOT_OWNER" in str(exc.value)
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        db.execute("select biz.record_result('{}'::jsonb)")
    assert "PPL_NOT_OWNER" in str(exc.value)


def test_authenticated_nonmember_sees_zero_base_and_view_rows(db):
    _seed_visible(db)
    _auth(db, OUTSIDER)
    for relation in (
        "biz.channels", "biz.products", "biz.tv_shows", "biz.producers",
        "biz.entity_aliases", "biz.broadcast_slots", "biz.broadcast_results",
        "biz.ppl_placements", "biz.ppl_payments", "biz.ppl_allocations",
        "trust.evidence", "biz.latest_results", "biz.slot_pnl", "biz.ppl_monthly",
    ):
        assert db.execute(f"select count(*) from {relation}").fetchone()[0] == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        db.execute("select biz.record_slot(%s::jsonb)", (json.dumps(_slot_payload()),))
    assert "PPL_NOT_MEMBER" in str(exc.value)
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        db.execute("select biz.record_result('{}'::jsonb)")
    assert "PPL_NOT_MEMBER" in str(exc.value)


def test_claimless_authenticated_is_not_trusted_import(db):
    _seed_visible(db)
    db.execute("set role authenticated")
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        db.execute("select biz.record_slot(%s::jsonb)", (json.dumps(_slot_payload()),))
    assert "PPL_NOT_MEMBER" in str(exc.value)
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
        db.execute("select biz.record_result('{}'::jsonb)")
    assert "PPL_NOT_MEMBER" in str(exc.value)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select biz._record_slot_trusted(%s::jsonb)", (json.dumps(_slot_payload()),))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select biz._record_result_trusted('{}'::jsonb)")


def test_anon_has_no_read_or_execute(db):
    _seed_visible(db)
    db.execute("set role anon")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select * from biz.channels")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select biz.record_slot('{}'::jsonb)")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select biz.record_result('{}'::jsonb)")


def test_direct_writes_and_membership_provisioning_are_denied(db):
    _member(db, OWNER)
    _auth(db, OWNER)
    for sql in (
        "insert into biz.channels(code,name_ko) values ('XX','차단')",
        "insert into app.members(user_id,role,active,created_by) values "
        "('33333333-3333-4333-8333-333333333333','owner',true,"
        "'11111111-1111-4111-8111-111111111111')",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(sql)


def test_third_active_member_is_rejected(db):
    _member(db, OWNER)
    _member(db, VIEWER, role="viewer")
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _member(db, THIRD_A)
    assert "PPL_ACTIVE_MEMBER_LIMIT" in str(exc.value)


def test_concurrent_activation_serializes(db):
    _member(db, OWNER)
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def insert(user_id):
        try:
            with psycopg.connect(dsn, autocommit=True) as conn:
                _member(conn, user_id)
            return "ok"
        except psycopg.Error as exc:
            return exc.diag.message_primary

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(insert, (THIRD_A, THIRD_B)))
    assert results.count("ok") == 1
    assert sum("PPL_ACTIVE_MEMBER_LIMIT" in result for result in results) == 1
    assert db.execute("select count(*) from app.members where active").fetchone()[0] == 2


def test_every_exposed_biz_view_is_security_invoker(db):
    rows = db.execute(
        """select c.relname, coalesce(c.reloptions, '{}'::text[])
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relkind='v' order by c.relname"""
    ).fetchall()
    # Later tasks add more biz views. This Task-1 boundary pins the complete
    # current baseline as a required subset and checks every present biz view.
    assert {"latest_results", "ppl_monthly", "slot_pnl"} <= {
        name for name, _ in rows
    }
    assert all("security_invoker=true" in options for _, options in rows)
