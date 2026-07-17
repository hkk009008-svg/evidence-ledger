# PPL Offer Task 1 — Active Membership Boundary Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` to implement this plan task-by-task,
> `superpowers:test-driven-development` before production changes, and
> `superpowers:verification-before-completion` before any GO claim. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`d94a603fde617ea1ad700f2c94a6b5102b5ecc98e1b2af05aa6a68026e555445`.
Before editing, recompute
`shasum -a 256 docs/domain/ppl-offer-api-v1.md`; any mismatch blocks dispatch
until Task 0 deliberately updates this plan and all sibling plans.

**Status:** Fail-closed plan complete; dispatch requires independent spec GO and
executability GO. No owner formula, risk, format, provider, or real-data ruling
is required for this task.

**Goal:** Replace signup-off/permissive-authenticated access with an explicit
at-most-two active-member boundary, close all current view bypasses, and split
legacy client writes from a deliberately ungranted trusted-import path.

**Architecture:** A private `app.members` registry and fixed definer predicates
drive RLS. Every exposed write wrapper authorizes before payload inspection and
then calls a terminal-behavior trusted helper. All three current `biz` views are
security invoker. Import Python calls only the ungranted helper over its trusted
Postgres connection.

**Tech Stack:** PostgreSQL/Supabase SQL, psycopg pytest, Bash, Python 3.11+.

## Global constraints

- Production SQL/Python changes begin only after both plan reviews return GO.
- Prefix every git command with `env -u GIT_INDEX_FILE`.
- Use the root interpreter
  `/Users/hyungkoookkim/evidence-ledger/.venv/bin/python`; do not create a
  worktree venv symlink.
- Never commit real user IDs, emails, credentials, tokens, workbook values, or
  business data. Tests use the synthetic UUIDs in this plan.
- `app` stays absent from `supabase/config.toml` exposed schemas.
- Authenticated users receive no membership provisioning function and no direct
  table write.
- This task has exactly one commit boundary.
- If implementation review exposes a defect in this Task-0-owned plan literal,
  the controller reviews and amends this plan into the existing Task-0 commit
  before Task-1 staging. This plan never joins the Task-1 implementation commit.

## Migration scheduling rule

The planned migration is
`supabase/migrations/20260717000100_app_membership.sql`. Immediately before
implementation run:

```bash
find supabase/migrations -maxdepth 1 -name '*.sql' -print | sort | tail -1
```

Expected on this plan base:
`supabase/migrations/20260708000200_entry_validations.sql`. If the live tail
sorts at or after `20260717000100`, choose the first unused one-second timestamp
strictly after the live tail, rename the migration in this file, and update the
exact-path assertions before writing SQL. Never edit an applied migration.

## Files

- Create: `supabase/migrations/20260717000100_app_membership.sql`
- Create: `db/tests/test_membership_boundary.py`
- Modify: `db/tests/test_entry_write_path.py`
- Modify: `db/tests/test_rpcs.py`
- Modify: `db/tests/test_rls_grants.py`
- Modify: `db/tests/test_metric_views.py`
- Modify: `import/load_staging.py`
- Modify: `import/tests/test_load_staging.py`
- Modify: `scripts/seed_users.sh`
- Modify: `ARCHITECTURE.md`
- Modify: `OPERATIONS.md`

## Interfaces

**Produces:**

```text
app.is_active_member() returns boolean
app.is_active_owner() returns boolean
app.require_active_member() returns void
app.require_active_owner() returns void
app.raise_ppl_error(text,text,text,jsonb,text) returns void
biz._record_slot_trusted(jsonb) returns jsonb
biz._record_result_trusted(jsonb) returns jsonb
biz.record_slot(jsonb) returns jsonb
biz.record_result(jsonb) returns jsonb
```

Only `is_active_member`, `is_active_owner`, `record_slot`, and `record_result`
are executable by `authenticated`. Require/error/trusted helpers are ungranted.
`app.members.user_id` deliberately has no FK to `auth.users`: the scratch DB
fixture installs `auth.uid()`/`auth.jwt()` but no `auth.users` table, and the
member registry is still keyed by the server-authenticated UUID.

## Step 1: Write the failing membership tests

- [ ] Create `db/tests/test_membership_boundary.py` with this complete content:

```python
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
```

- [ ] Apply this exact patch to `db/tests/test_entry_write_path.py`. It supplies
  its own membership fixture and makes every authenticated success path an
  active-owner path:

```diff
@@
 AUTH_EMAIL = "owner1@example.test"
+VIEWER_SUB = "22222222-2222-4222-8222-222222222222"
+OUTSIDER_SUB = "33333333-3333-4333-8333-333333333333"
+
+
+def _add_member(db, user_id=AUTH_SUB, role="owner"):
+    db.execute(
+        "INSERT INTO app.members(user_id,role,active,created_by) "
+        "VALUES (%s,%s,true,%s)",
+        (user_id, role, AUTH_SUB),
+    )
@@
-def _become_authenticated(db):
+def _become_authenticated(db, user_id=AUTH_SUB, email=AUTH_EMAIL):
     db.execute("SET ROLE authenticated")
-    db.execute("SELECT set_config('request.jwt.claim.sub', %s, false)", (AUTH_SUB,))
+    db.execute("SELECT set_config('request.jwt.claim.sub', %s, false)", (user_id,))
     db.execute(
         "SELECT set_config('request.jwt.claims', %s, false)",
-        (json.dumps({"sub": AUTH_SUB, "email": AUTH_EMAIL}),),
+        (json.dumps({"sub": user_id, "email": email}),),
     )
@@
 def test_authenticated_can_execute_entry_rpcs(db):
+    _add_member(db)
     _seed_entities(db)
@@
 def test_entered_by_and_source_are_auth_stamped_for_authenticated_slot(db):
+    _add_member(db)
     _seed_entities(db)
@@
 def test_entered_by_and_source_are_auth_stamped_for_authenticated_result(db):
+    _add_member(db)
     _seed_entities(db)
@@
 def test_authenticated_still_cannot_execute_resolvers_or_insert_tables(db):
+    _add_member(db)
     _seed_entities(db)
@@
         db.execute(
             "INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')"
         )
+
+
+def test_active_viewer_cannot_execute_entry_rpcs(db):
+    _add_member(db, VIEWER_SUB, "viewer")
+    _seed_entities(db)
+    _become_authenticated(db, VIEWER_SUB, "viewer@example.test")
+    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
+        db.execute(
+            "SELECT biz.record_slot(%s::jsonb)",
+            (json.dumps(_slot_payload()),),
+        )
+    assert "PPL_NOT_OWNER" in str(exc.value)
+
+
+def test_authenticated_nonmember_cannot_execute_entry_rpcs(db):
+    _seed_entities(db)
+    _become_authenticated(db, OUTSIDER_SUB, "outsider@example.test")
+    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
+        db.execute(
+            "SELECT biz.record_slot(%s::jsonb)",
+            (json.dumps(_slot_payload()),),
+        )
+    assert "PPL_NOT_MEMBER" in str(exc.value)
+
+
+def test_claimless_authenticated_cannot_execute_entry_rpcs(db):
+    _seed_entities(db)
+    db.execute("SET ROLE authenticated")
+    with pytest.raises(psycopg.errors.InsufficientPrivilege) as exc:
+        db.execute(
+            "SELECT biz.record_slot(%s::jsonb)",
+            (json.dumps(_slot_payload()),),
+        )
+    assert "PPL_NOT_MEMBER" in str(exc.value)
```

The result-stamping test must seed its slot through the trusted import helper;
apply this second exact patch after the patch above:

```diff
@@
-    slot_id = db.execute(
-        "SELECT biz.record_slot(%s::jsonb)",
+    slot_id = db.execute(
+        "SELECT biz._record_slot_trusted(%s::jsonb)",
         (json.dumps(_slot_payload(source="excel_import", entered_by="importer")),),
     ).fetchone()[0]["id"]
```

- [ ] `db/tests/test_rpcs.py` is the terminal validation-behavior regression,
  not an authenticated-client ACL test. Its fixture connects as scratch-db
  superuser with no JWT/member. After Task 1 the public wrappers always reject
  that identity, while the same validation logic lives in the deliberately
  ungranted trusted helpers. Using `apply_patch`, replace all **16** exact
  occurrences of `SELECT biz.record_slot(%s::jsonb)` in this file with
  `SELECT biz._record_slot_trusted(%s::jsonb)`, and replace its one exact
  `SELECT biz.record_result(%s::jsonb)` occurrence with
  `SELECT biz._record_result_trusted(%s::jsonb)`. Do not change the
  `resolve_channel` assertion or any expected validation/warning behavior.
  Prove the classified call-site result exactly:

```bash
test "$(rg -o 'SELECT biz\._record_slot_trusted\(%s::jsonb\)' \
  db/tests/test_rpcs.py | wc -l | tr -d ' ')" = 16
test "$(rg -o 'SELECT biz\._record_result_trusted\(%s::jsonb\)' \
  db/tests/test_rpcs.py | wc -l | tr -d ' ')" = 1
test -z "$(rg -n 'SELECT biz\.record_(slot|result)\(' db/tests/test_rpcs.py)"
```

The client-boundary behavior remains pinned by
`test_membership_boundary.py`, `test_entry_write_path.py`, and
`test_rls_grants.py`; no authenticated role receives either trusted-helper
signature.

- [ ] In `db/tests/test_rls_grants.py`, first apply this exact setup patch so
  both existing authenticated-success tests use an active owner:

```diff
@@
 TABLES = [
@@
 ]
+OWNER = "11111111-1111-4111-8111-111111111111"
+
+
+def _seed_owner(db):
+    db.execute(
+        "insert into app.members(user_id,role,active,created_by) "
+        "values (%s,'owner',true,%s)",
+        (OWNER, OWNER),
+    )
@@
 def test_authenticated_can_select_but_never_write(db):
+    _seed_owner(db)
     db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
     db.execute("SET ROLE authenticated")
+    db.execute("SELECT set_config('request.jwt.claim.sub', %s, false)", (OWNER,))
@@
 def test_authenticated_can_execute_only_entry_rpcs(db):
+    _seed_owner(db)
     db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
```

Then append this exact block; its imports are already complete (`json`,
`psycopg`, `pytest`):

```python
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
```

- [ ] Append this exact block to `db/tests/test_metric_views.py`; no new import
  is required:

```python
def test_nested_metric_views_hide_rows_from_authenticated_nonmember(db):
    owner = "11111111-1111-4111-8111-111111111111"
    outsider = "33333333-3333-4333-8333-333333333333"
    db.execute(
        "insert into app.members(user_id,role,active,created_by) "
        "values (%s,'owner',true,%s)",
        (owner, owner),
    )
    slot = _seed_full(db)
    db.execute(
        "insert into biz.ppl_payments(pay_month,amount,source,entered_by) "
        "values ('2026-01-01',1000,'excel_import','합성입력자')"
    )
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (outsider,))
    assert db.execute("select count(*) from biz.latest_results").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.slot_pnl").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.ppl_monthly").fetchone()[0] == 0
    db.execute("reset role")
    assert db.execute(
        "select count(*) from biz.latest_results where slot_id=%s", (slot,)
    ).fetchone()[0] == 1
```

- [ ] Run the red tests:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_membership_boundary.py \
  db/tests/test_entry_write_path.py \
  db/tests/test_rpcs.py \
  db/tests/test_rls_grants.py \
  db/tests/test_metric_views.py -q
```

Expected before migration: collection succeeds, then failures include
`relation "app.members" does not exist`; the view-catalog assertion also fails
because `security_invoker=true` is absent, and `test_rpcs.py` fails because the
trusted helper signatures do not exist yet. A syntax/fixture error is not the
required red state.

## Step 2: Add the exact membership and ACL migration

- [ ] Create the migration with this schema/helper core. Keep names, types,
  defaults, nullability, checks, lock key, security attributes, and ACLs exact:

```sql
create schema if not exists app;
revoke all on schema app from public, anon, authenticated;
grant usage on schema app to authenticated;

create table app.members (
  user_id uuid primary key,
  role text not null constraint members_role_check check (role in ('owner','viewer')),
  active boolean not null default true,
  created_at timestamptz not null default transaction_timestamp(),
  created_by uuid not null,
  revoked_at timestamptz,
  revoked_by uuid,
  constraint members_revocation_consistency check (
    (active and revoked_at is null and revoked_by is null) or
    (not active and revoked_at is not null and revoked_by is not null)
  )
);
alter table app.members enable row level security;
revoke all on app.members from public, anon, authenticated;
create index members_active_role_idx on app.members(role, user_id) where active;

create function app.enforce_active_member_limit() returns trigger
language plpgsql
security definer
set search_path = pg_catalog, app, pg_temp
as $$
declare v_count integer;
begin
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended('app.members.active_limit', 0)
  );
  if new.active then
    select count(*) into v_count
      from app.members m
     where m.active and m.user_id <> new.user_id;
    if v_count >= 2 then
      raise exception using errcode='P0001', message='PPL_ACTIVE_MEMBER_LIMIT';
    end if;
  end if;
  return new;
end $$;
revoke execute on function app.enforce_active_member_limit() from public, anon, authenticated;
create trigger members_active_limit
before insert or update of active, role on app.members
for each row execute function app.enforce_active_member_limit();

create function app.raise_ppl_error(
  p_code text, p_message_ko text, p_path text default null,
  p_detail jsonb default null, p_sqlstate text default 'P0001'
) returns void
language plpgsql
security definer
set search_path = pg_catalog, app, pg_temp
as $$
begin
  raise exception using
    errcode = p_sqlstate,
    message = p_code,
    detail = pg_catalog.jsonb_build_object(
      'code', p_code, 'detail', p_detail,
      'message_ko', p_message_ko, 'path', p_path
    )::text,
    hint = 'ppl-offer-api-v1';
end $$;
revoke execute on function app.raise_ppl_error(text,text,text,jsonb,text)
  from public, anon, authenticated;

create function app.is_active_member() returns boolean
language sql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
  select exists (
    select 1 from app.members m
     where m.user_id = auth.uid() and m.active
  )
$$;

create function app.is_active_owner() returns boolean
language sql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
  select exists (
    select 1 from app.members m
     where m.user_id = auth.uid() and m.active and m.role='owner'
  )
$$;

create function app.require_active_member() returns void
language plpgsql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
begin
  if auth.uid() is null or not app.is_active_member() then
    perform app.raise_ppl_error(
      'PPL_NOT_MEMBER','활성 사용자만 이용할 수 있습니다.',null,null,'42501'
    );
  end if;
end $$;

create function app.require_active_owner() returns void
language plpgsql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
begin
  perform app.require_active_member();
  if not app.is_active_owner() then
    perform app.raise_ppl_error(
      'PPL_NOT_OWNER','소유자만 이 작업을 할 수 있습니다.',null,null,'42501'
    );
  end if;
end $$;

revoke execute on function app.is_active_member() from public, anon;
revoke execute on function app.is_active_owner() from public, anon;
revoke execute on function app.require_active_member() from public, anon, authenticated;
revoke execute on function app.require_active_owner() from public, anon, authenticated;
grant execute on function app.is_active_member() to authenticated;
grant execute on function app.is_active_owner() to authenticated;
```

- [ ] Continue the same migration by replacing every existing
  `read_authenticated` policy with this exact policy over the current base
  table list. `app.members` deliberately receives no SELECT policy:

```sql
do $$
declare r record;
begin
  for r in select * from (values
    ('biz','channels'),('biz','products'),('biz','tv_shows'),('biz','producers'),
    ('biz','entity_aliases'),('biz','broadcast_slots'),('biz','broadcast_results'),
    ('biz','ppl_placements'),('biz','ppl_payments'),('biz','ppl_allocations'),
    ('trust','evidence')
  ) as x(schema_name, table_name)
  loop
    execute format('drop policy if exists read_authenticated on %I.%I',
                   r.schema_name, r.table_name);
    execute format(
      'create policy read_active_member on %I.%I for select to authenticated using (app.is_active_member())',
      r.schema_name, r.table_name
    );
  end loop;
end $$;

alter view biz.latest_results set (security_invoker=true);
alter view biz.slot_pnl set (security_invoker=true);
alter view biz.ppl_monthly set (security_invoker=true);
```

## Step 3: Split trusted legacy writes from owner wrappers

- [ ] Add these complete final helper and wrapper bodies to the migration. The
  trusted helper bodies are the terminal legacy behavior with only auth/source
  derivation removed; the exposed wrappers have no declaration-time cast or
  resolver and authorize as their first executable statement:

```sql
create function biz._record_slot_trusted(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_broadcast_date       date    := (p->>'broadcast_date')::date;
  v_channel              bigint  := biz.resolve_channel(p->>'channel_code');
  v_product              bigint  := biz.resolve_product(p->>'product_name_ko');
  v_commission_model     text    := p->>'commission_model';
  v_commission_rate      numeric := (p->>'commission_rate')::numeric;
  v_commission_limit     numeric;
  v_target_amount        numeric := (p->>'target_amount')::numeric;
  v_target_qty           numeric := (p->>'target_qty')::numeric;
  v_insert_target_amount numeric;
  v_insert_target_qty    numeric;
  v_source               text    := p->>'source';
  v_entered_by           text    := p->>'entered_by';
  v_hard_warnings        text[]  := '{}';
  v_notices              text[]  := '{}';
  v_near_duplicate_count bigint;
  v_id                   bigint;
begin
  if v_channel is null then
    raise exception '미확인 채널: % (merge checklist에 추가 필요)', p->>'channel_code';
  end if;
  if v_product is null then
    raise exception '미확인 상품: % (merge checklist에 추가 필요)', p->>'product_name_ko';
  end if;

  v_commission_limit := case v_commission_model
    when '정률' then 0.48
    when '반특' then 0.45
    when '완특' then 0.25
    when '직매입' then 0.49
    when '반반특' then 0.30
    when '정액' then 0.15
    else null
  end;

  if v_commission_rate is not null and v_commission_limit is not null
     and v_commission_rate > v_commission_limit then
    v_hard_warnings := v_hard_warnings ||
      format('commission_rate > %s for %s: %s',
             v_commission_limit, v_commission_model, v_commission_rate);
  elsif v_commission_rate is not null and v_commission_rate > 1 then
    v_hard_warnings := v_hard_warnings ||
      format('commission_rate > 1: %s', v_commission_rate);
  end if;
  if v_target_amount is not null and v_target_amount <= 0 then
    v_hard_warnings := v_hard_warnings ||
      format('target_amount <= 0: %s', p->>'target_amount');
  end if;
  if v_target_qty is not null and v_target_qty <= 0 then
    v_hard_warnings := v_hard_warnings ||
      format('target_qty <= 0: %s', p->>'target_qty');
  end if;
  if v_source = 'form' and array_length(v_hard_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_hard_warnings, '; ');
  end if;

  select count(*) into v_near_duplicate_count
    from biz.broadcast_slots
   where channel_id = v_channel and broadcast_date = v_broadcast_date;
  if v_near_duplicate_count > 0 then
    v_notices := v_notices ||
      format('근접 중복: 같은 채널·같은 날짜에 기존 편성 %s건', v_near_duplicate_count);
  end if;

  v_insert_target_amount := case
    when v_source = 'excel_import' and v_target_amount < 0 then null
    else v_target_amount end;
  v_insert_target_qty := case
    when v_source = 'excel_import' and v_target_qty < 0 then null
    else v_target_qty end;

  insert into biz.broadcast_slots
    (broadcast_date, start_time, channel_id, product_id, commission_model,
     sale_price, commission_rate, vendor_fee_rate, set_cost, fixed_fee,
     target_amount, target_qty, responsible_ko, source, source_ref, entered_by)
  values
    (v_broadcast_date, (p->>'start_time')::time, v_channel, v_product,
     v_commission_model, (p->>'sale_price')::numeric, v_commission_rate,
     (p->>'vendor_fee_rate')::numeric, (p->>'set_cost')::numeric,
     (p->>'fixed_fee')::numeric, v_insert_target_amount, v_insert_target_qty,
     p->>'responsible_ko', v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id,
    'warnings', to_jsonb(v_hard_warnings || v_notices));
end $$;

create function biz._record_result_trusted(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_source     text   := p->>'source';
  v_entered_by text   := p->>'entered_by';
  v_warnings   text[] := '{}';
  v_id         bigint;
begin
  if (p->>'net_amount')::numeric > (p->>'gross_amount')::numeric then
    v_warnings := v_warnings ||
      format('net_amount(%s) > gross_amount(%s)',
             p->>'net_amount', p->>'gross_amount');
  end if;
  if v_source = 'form' and array_length(v_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_warnings, '; ');
  end if;

  insert into biz.broadcast_results
    (slot_id, stage, gross_amount, net_amount, supersedes_id, reason,
     source, source_ref, entered_by)
  values
    ((p->>'slot_id')::bigint, p->>'stage',
     (p->>'gross_amount')::numeric, (p->>'net_amount')::numeric,
     (p->>'supersedes_id')::bigint, p->>'reason',
     v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id, 'warnings', to_jsonb(v_warnings));
end $$;

create or replace function biz.record_slot(p jsonb) returns jsonb
language plpgsql security definer
set search_path = biz, trust, pg_temp
as $$
begin
  perform app.require_active_owner();
  return biz._record_slot_trusted(
    p || jsonb_build_object('source','form','entered_by',biz._entry_identity())
  );
end $$;

create or replace function biz.record_result(p jsonb) returns jsonb
language plpgsql security definer
set search_path = biz, trust, pg_temp
as $$
begin
  perform app.require_active_owner();
  return biz._record_result_trusted(
    p || jsonb_build_object('source','form','entered_by',biz._entry_identity())
  );
end $$;

revoke execute on function biz._record_slot_trusted(jsonb) from public, anon, authenticated;
revoke execute on function biz._record_result_trusted(jsonb) from public, anon, authenticated;
revoke execute on function biz.record_slot(jsonb) from public, anon;
revoke execute on function biz.record_result(jsonb) from public, anon;
grant execute on function biz.record_slot(jsonb) to authenticated;
grant execute on function biz.record_result(jsonb) to authenticated;
```

Re-diff the final helper bodies against the terminal source migrations before
commit; all validation, insert, and return statements must match the embedded
bodies above exactly.

## Step 4: Move the trusted importer to the ungranted path

- [ ] In `import/load_staging.py`, make exactly these call-site substitutions;
  payload construction remains unchanged:

```diff
-res = conn.execute("SELECT biz.record_slot(%s::jsonb)",
+res = conn.execute("SELECT biz._record_slot_trusted(%s::jsonb)",
@@
-res2 = conn.execute("SELECT biz.record_result(%s::jsonb)", (json.dumps({
+res2 = conn.execute("SELECT biz._record_result_trusted(%s::jsonb)", (json.dumps({
```

- [ ] Add this complete regression to `import/tests/test_load_staging.py`:

```python
def test_trusted_loader_uses_private_helpers_and_preserves_import_source(fresh_conn):
    row = _row("trusted-helper")
    row.gross_amount = 1000
    row.net_amount = 900
    rep = load(fresh_conn, [row], [], checklist=[], entered_by="합성가져오기")
    assert rep.rejects == []
    assert fresh_conn.execute(
        "select source,entered_by from biz.broadcast_slots"
    ).fetchone() == ("excel_import", "합성가져오기")
    assert fresh_conn.execute(
        "select source,entered_by from biz.broadcast_results"
    ).fetchone() == ("excel_import", "합성가져오기")
```

- [ ] Run the focused import test and require PASS:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  import/tests/test_load_staging.py -q
```

## Step 5: Make local user provisioning exact and secret-safe

- [ ] Replace `scripts/seed_users.sh` with this complete file. The Admin API is
  local-only; every list page must return HTTP 200 and create normally returns
  HTTP 200 or 201. Any other create status is accepted only when an immediate
  complete re-list validates the exact fixed account, covering a concurrent
  creator without accepting unknown state.
  Each curl disables ambient curl configuration and proxies, authenticated
  headers live only in a mode-0600 temporary file, listing follows every full
  page, and a create collision is resolved by re-reading server state. Responses
  live only in mode-0600 temporary files, UUIDs are canonicalized and never
  printed, and the service key/passwords are never written to stdout or stderr:

```bash
#!/usr/bin/env bash
# Provision exactly two fixed local owners. Never use against a remote project.
# Usage: scripts/seed_users.sh <password1> <password2>
set -euo pipefail
set +x
umask 077

if [[ $# -ne 2 || -z "$1" || -z "$2" ]]; then
  printf '%s\n' 'usage: scripts/seed_users.sh <password1> <password2>' >&2
  exit 64
fi

readonly API_URL='http://127.0.0.1:54321'
readonly DB_URL='postgresql://postgres:postgres@127.0.0.1:54322/postgres'
readonly EMAIL1='user1@evidence-ledger.local'
readonly EMAIL2='user2@evidence-ledger.local'
readonly PASSWORD1=$1
readonly PASSWORD2=$2

TMP_DIR=$(mktemp -d)
cleanup() {
  rm -f "$TMP_DIR/list.json" "$TMP_DIR/create.json" "$TMP_DIR/auth.headers"
  rmdir "$TMP_DIR"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

SERVICE_KEY=$(
  supabase status --output json |
    python3 -c 'import json,sys; value=json.load(sys.stdin).get("SERVICE_ROLE_KEY"); sys.stdout.write(value if isinstance(value,str) else "")'
)
if [[ -z "$SERVICE_KEY" ]]; then
  printf '%s\n' 'local Supabase service role key unavailable' >&2
  exit 1
fi
readonly AUTH_HEADERS="$TMP_DIR/auth.headers"
printf 'apikey: %s\nAuthorization: Bearer %s\n' \
  "$SERVICE_KEY" "$SERVICE_KEY" >"$AUTH_HEADERS"

parse_list_page() {
  local email=$1
  local response_file=$2
  python3 - "$email" "$response_file" <<'PY'
import json
import sys
import uuid

email, path = sys.argv[1:]
with open(path, encoding="utf-8") as handle:
    payload = json.load(handle)
users = payload.get("users")
if not isinstance(users, list):
    raise SystemExit("invalid local Admin API list response")
matches = [user for user in users if user.get("email") == email]
if len(matches) > 1:
    raise SystemExit("duplicate fixed local email in Admin API response")
canonical = ""
if matches:
    raw = matches[0].get("id")
    try:
        canonical = str(uuid.UUID(raw))
    except (AttributeError, TypeError, ValueError):
        raise SystemExit("invalid local Admin API user UUID")
    if raw != canonical:
        raise SystemExit("noncanonical local Admin API user UUID")
sys.stdout.write(f"{len(users)}\t{canonical}")
PY
}

parse_created_uuid() {
  local email=$1
  local response_file=$2
  python3 - "$email" "$response_file" <<'PY'
import json
import sys
import uuid

email, path = sys.argv[1:]
with open(path, encoding="utf-8") as handle:
    payload = json.load(handle)
if payload.get("email") != email:
    raise SystemExit("local Admin API create response email mismatch")
raw = payload.get("id")
try:
    canonical = str(uuid.UUID(raw))
except (AttributeError, TypeError, ValueError):
    raise SystemExit("invalid local Admin API create UUID")
if raw != canonical:
    raise SystemExit("noncanonical local Admin API create UUID")
sys.stdout.write(canonical)
PY
}

lookup_uuid() {
  local email=$1
  local page=1
  local status page_result page_count page_uuid
  local found_uuid=''

  while :; do
    if ! status=$(curl --disable --noproxy '*' --silent --show-error \
      --output "$TMP_DIR/list.json" --write-out '%{http_code}' \
      --request GET "$API_URL/auth/v1/admin/users?page=$page&per_page=1000" \
      --header "@$AUTH_HEADERS"); then
      printf '%s\n' 'local Admin API user list request failed' >&2
      return 1
    fi
    if [[ "$status" != '200' ]]; then
      printf '%s\n' 'local Admin API user list failed' >&2
      return 1
    fi

    if ! page_result=$(parse_list_page "$email" "$TMP_DIR/list.json"); then
      return 1
    fi
    page_count=${page_result%%$'\t'*}
    page_uuid=${page_result#*$'\t'}
    if [[ -n "$page_uuid" ]]; then
      if [[ -n "$found_uuid" ]]; then
        printf '%s\n' 'duplicate fixed local email across Admin API pages' >&2
        return 1
      fi
      found_uuid=$page_uuid
    fi
    if [[ $page_count -lt 1000 ]]; then
      break
    fi
    page=$((page + 1))
  done
  if [[ -n "$found_uuid" ]]; then
    printf '%s' "$found_uuid"
    return 0
  fi
  return 3
}

lookup_or_create_uuid() {
  local email=$1
  local password=$2
  local status uuid_value lookup_status

  if uuid_value=$(lookup_uuid "$email"); then
    printf '%s' "$uuid_value"
    return 0
  else
    lookup_status=$?
    if [[ $lookup_status -ne 3 ]]; then
      exit "$lookup_status"
    fi
  fi

  if ! status=$(
    printf '%s\0%s\0' "$email" "$password" |
      python3 -c 'import json,sys; email,password=sys.stdin.buffer.read().split(b"\0")[:2]; sys.stdout.write(json.dumps({"email":email.decode(),"password":password.decode(),"email_confirm":True},ensure_ascii=False))' |
      curl --disable --noproxy '*' --silent --show-error \
        --output "$TMP_DIR/create.json" --write-out '%{http_code}' \
        --request POST "$API_URL/auth/v1/admin/users" \
        --header "@$AUTH_HEADERS" \
        --header 'Content-Type: application/json' \
        --data-binary @-
  ); then
    status=''
  fi
  if [[ "$status" != '200' && "$status" != '201' ]]; then
    if uuid_value=$(lookup_uuid "$email"); then
      printf '%s' "$uuid_value"
      return 0
    fi
    printf '%s\n' 'local Admin API user create failed' >&2
    exit 1
  fi
  parse_created_uuid "$email" "$TMP_DIR/create.json"
}

USER1_UUID=$(lookup_or_create_uuid "$EMAIL1" "$PASSWORD1")
USER2_UUID=$(lookup_or_create_uuid "$EMAIL2" "$PASSWORD2")
if [[ "$USER1_UUID" == "$USER2_UUID" ]]; then
  printf '%s\n' 'fixed local emails resolved to the same UUID' >&2
  exit 1
fi

psql "$DB_URL" --no-psqlrc --quiet --set=ON_ERROR_STOP=1 \
  --set=VERBOSITY=terse \
  --set=user1_uuid="$USER1_UUID" --set=user2_uuid="$USER2_UUID" \
  >/dev/null <<'SQL'
begin;
select pg_advisory_xact_lock(hashtextextended('app.members.active_limit',0));
select set_config('app.seed_user1_uuid', :'user1_uuid', true);
select set_config('app.seed_user2_uuid', :'user2_uuid', true);
insert into app.members(user_id,role,active,created_by)
values (:'user1_uuid'::uuid,'owner',true,:'user1_uuid'::uuid),
       (:'user2_uuid'::uuid,'owner',true,:'user1_uuid'::uuid)
on conflict (user_id) do update
set role='owner', active=true, revoked_at=null, revoked_by=null;
do $members$
begin
  if (select count(*) from app.members where active) <> 2 then
    raise exception using errcode='P0001', message='PPL_ACTIVE_MEMBER_COUNT';
  end if;
  if (select count(*) from app.members
       where active and role='owner'
         and user_id in (
           current_setting('app.seed_user1_uuid')::uuid,
           current_setting('app.seed_user2_uuid')::uuid
         )) <> 2 then
    raise exception using errcode='P0001', message='PPL_LOCAL_OWNER_MISMATCH';
  end if;
end
$members$;
commit;
SQL

printf '%s\n' 'local owners ready: 2'
```

- [ ] Document in `OPERATIONS.md` that production member UUIDs are supplied and
provisioned out of band by an owner; no production identifier is committed.

## Step 6: Green verification and documentation

- [ ] Run all affected suites:

```bash
scripts/db_test.sh
scripts/import_test.sh
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

Expected: DB and import suites report zero failures; smoke ends `OK`; diff check
has no output and exit 0.

- [ ] Run structural scans:

```bash
rg -n "using \(true\)|security_invoker|grant execute|_record_(slot|result)_trusted|auth\.uid" \
  supabase/migrations db/tests import/load_staging.py
rg -n "app" supabase/config.toml
```

Review the effective final migration definitions, not historical text. Confirm
all exposed `biz` views catalog-test invoker security; no authenticated helper/
membership-table privilege exists; no null-UID trusted branch remains in the
terminal functions; `app` is not exposed.

- [ ] Update `ARCHITECTURE.md` and `OPERATIONS.md` with command-backed facts only
and bump the architecture verification stamp.
- [ ] Obtain independent auth/RLS spec review and executability/code-quality
review. Any NITS/FAIL is fixed before commit; the parent Task-0 checkbox remains
the durable review gate.

## Step 7: Single commit boundary

- [ ] Inspect exact scope:

```bash
env -u GIT_INDEX_FILE git diff -- \
  supabase/migrations/20260717000100_app_membership.sql \
  db/tests/test_membership_boundary.py db/tests/test_entry_write_path.py \
  db/tests/test_rpcs.py db/tests/test_rls_grants.py db/tests/test_metric_views.py \
  import/load_staging.py import/tests/test_load_staging.py \
  scripts/seed_users.sh ARCHITECTURE.md OPERATIONS.md
```

- [ ] Stage only those explicit paths and create exactly one commit:

```bash
env -u GIT_INDEX_FILE git add \
  supabase/migrations/20260717000100_app_membership.sql \
  db/tests/test_membership_boundary.py db/tests/test_entry_write_path.py \
  db/tests/test_rpcs.py db/tests/test_rls_grants.py db/tests/test_metric_views.py \
  import/load_staging.py import/tests/test_load_staging.py \
  scripts/seed_users.sh ARCHITECTURE.md OPERATIONS.md
env -u GIT_INDEX_FILE git commit -m "feat(auth): enforce active owner membership boundary"
```

Stop after the local commit. Do not push, merge, start Task 2, access real data,
or activate any policy.
