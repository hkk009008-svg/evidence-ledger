# PPL Offer Task 2 — Revisioned Domain and Write Path Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` to implement this plan,
> `superpowers:test-driven-development` before production changes, and
> `superpowers:verification-before-completion` before any GO claim. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`d94a603fde617ea1ad700f2c94a6b5102b5ecc98e1b2af05aa6a68026e555445`.
Recompute the hash before work; mismatch blocks dispatch.

**Status:** Fail-closed plan complete; dispatch requires Task 1 GO plus
independent Task-2 spec GO and executability GO. This task returns no calculated
action and activates no formula, risk policy, import lane, or product-client
behavior.

**Goal:** Add stable vendor/choice-set/option identities, immutable complete
revisions, bounded reference reads, private actor-scoped command receipts, and
owner-only idempotent write RPCs while keeping current P&L arithmetic restricted
to positively classified internal sources.

**Architecture:** Three ordered migrations separate domain DDL, contract write
paths, and the source-classification view recreation. Every public wrapper
authorizes before inspecting JSON, shares one receipt boundary, maps expected
failures to the frozen wire, and invokes an ungranted domain helper. Client
table writes remain impossible.

**Tech Stack:** PostgreSQL/Supabase, pgcrypto, psycopg pytest.

## Dependencies and scheduling

Task 1's membership migration and both reviews must be GO. Immediately before
implementation inspect the migration tail. Planned names are:

```text
20260717000200_ppl_offer_domain.sql
20260717000300_ppl_offer_write_path.sql
20260717000400_internal_ppl_source_guard.sql
```

If any name is occupied or the live tail sorts at/after the first, allocate the
first three unused one-second timestamps strictly after the tail, preserve this
order, and update all exact path/test assertions before editing. Applied files
are never changed.

## Files

- Create: `supabase/migrations/20260717000200_ppl_offer_domain.sql`
- Create: `supabase/migrations/20260717000300_ppl_offer_write_path.sql`
- Create: `supabase/migrations/20260717000400_internal_ppl_source_guard.sql`
- Create: `db/tests/test_ppl_offer_domain.py`
- Create: `db/tests/test_ppl_offer_write_path.py`
- Create: `db/tests/test_ppl_offer_api_contract.py`
- Modify: `db/tests/test_metric_views.py`
- Modify: `db/tests/test_rls_grants.py`
- Modify: `import/run_import.py`
- Modify: `import/tests/test_import_end_to_end.py`
- Modify: `ARCHITECTURE.md`
- Modify: `OPERATIONS.md`
- Modify: `docs/MANUAL.md`
- Modify: `docs/superpowers/plans/2026-07-17-ppl-offer-task2-domain.md`
- Modify: `docs/superpowers/plans/2026-07-17-ppl-offer-task3-engine.md`

## Interfaces

**Consumes:** Task-1 `app.require_active_member()`,
`app.require_active_owner()`, `app.is_active_member()`, and
`app.raise_ppl_error(...)`.

Migration 002 also produces two private, ungranted, VOLATILE SECURITY DEFINER
snapshot primitives consumed by Task 3:

```text
app.ppl_reference_snapshot_lock() returns void
app.ppl_reference_created_at() returns timestamptz
```

Both signatures remain denied to `authenticated` and `anon`. Every
participating production insert omits its timestamp so the default acquires the
single fixed transaction advisory lock. A trusted administrator may still
insert an explicit timestamp in a synthetic fixture, but doing so is an
explicit bypass of the stateless-pagination serialization guarantee and is not
a supported online repair, public, or loader capability. Any future production
break-glass procedure must be separately owner-approved, quiesce readers,
discard outstanding cursors, and preserve the watermark invariant.
`app.command_receipts.created_at` is explicitly
non-paged audit metadata and keeps its ordinary server transaction timestamp;
it is not a participant in the reference watermark.

All command writers use one universal lock order. After the active-owner check,
`app.ppl_begin_command` may take only its receipt/idempotency advisory lock and
return a replay. Every non-replay path then takes
`app.ppl_reference_snapshot_lock()` before validation that can lock domain
state, before any domain row lock, and before any other domain/policy/month
advisory lock. The three private revision writers repeat the same reference
lock as their first stateful action, so a future trusted loader cannot invert
the order. The lock is transaction-scoped and reentrant in the public-wrapper
path. Migration 002 also replaces legacy `biz._record_slot_trusted(jsonb)` so
the global lock precedes its channel/product resolution and insert. Both
`run_import.py` lanes explicitly acquire the same global lock immediately after
opening their transaction and before their lane/root advisory lock, evidence
write, or domain work; timestamp defaults then reacquire it reentrantly.

This is a deliberate M1 tradeoff: the one fixed transaction advisory lock
serializes all participating writes and remains held until the enclosing
RPC/import transaction ends. Every issued stamp also updates one private
singleton watermark row, so first-page reads are writes and repeated stamps
create ordinary PostgreSQL update bloat. The bounded wait fails closed rather
than inventing a future timestamp if the wall clock stalls/regresses. Those
costs are acceptable for this two-user system and its bounded imports. Revisit
the snapshot design before any high-throughput ingestion lane; do not shorten,
shard, or replace the lock/watermark as an unreviewed optimization.

Migration 002 initializes that singleton while holding the same global lock.
Because pre-upgrade writers do not yet know that advisory key, the migration
also takes `SHARE ROW EXCLUSIVE` locks on all four legacy participating tables
before reading their maxima and holds those table locks through the trusted-
writer replacement, default cutover, and migration commit. Thus no old writer
can land between the maximum scan and the cutover.
Its initial `last_at` is the greatest existing `created_at` across the four
legacy participating tables (`channels`, `products`, `tv_shows`, and
`broadcast_slots`), using `-infinity` only when all four are empty. An upgrade
with a future-most legacy row therefore preserves the barrier and makes the
bounded real-clock helper fail closed until wall time advances; it never resets
or rewinds the watermark.

**Produces:** the exact Task-2 RPCs from the API contract:

```text
biz.create_ppl_vendor(p_command jsonb) returns jsonb
biz.revise_ppl_vendor(p_command jsonb) returns jsonb
biz.create_ppl_choice_set(p_command jsonb) returns jsonb
biz.revise_ppl_choice_set(p_command jsonb) returns jsonb
biz.record_ppl_offer_revision(p_command jsonb) returns jsonb
biz.list_ppl_reference_data(p_request jsonb) returns jsonb
biz.get_ppl_command_result(p_request jsonb) returns jsonb
```

`get_ppl_command_result` belongs here, not Task 3. `app.command_receipts` has no
client SELECT policy or table grant.

## Step 1: Create complete red fixtures and tests

- [ ] Create `db/tests/test_ppl_offer_api_contract.py` with these shared
  constants/helpers and golden tests:

```python
import base64
import concurrent.futures
import hashlib
import json
import re
import threading
import time
import uuid
from pathlib import Path

import psycopg
import pytest

OWNER = "11111111-1111-4111-8111-111111111111"
VIEWER = "22222222-2222-4222-8222-222222222222"
OUTSIDER = "33333333-3333-4333-8333-333333333333"


def add_member(db, user_id, role="owner"):
    db.execute(
        "insert into app.members(user_id,role,active,created_by) values (%s,%s,true,%s)",
        (user_id, role, OWNER),
    )


def auth(db, user_id, email="synthetic@example.test"):
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (user_id,))
    db.execute(
        "select set_config('request.jwt.claims',%s,false)",
        (json.dumps({"sub": user_id, "email": email}),),
    )


def reset(db):
    db.execute("reset role")
    db.execute("select set_config('request.jwt.claim.sub','',false)")
    db.execute("select set_config('request.jwt.claims','',false)")


def command(body, *, request_id=None, head=None):
    return {
        "schema_version": 1,
        "request_id": request_id or str(uuid.uuid4()),
        "expected_head_id": head,
        "body": body,
    }


def create_vendor(db, key="vendor_demo", request_id=None):
    payload = command({
        "vendor_key": key,
        "name_ko": "합성 공급자",
        "vendor_type": "other",
        "contact_note": None,
        "source_ref": "synthetic://vendor",
        "confirmation_reason": "합성 최초 기록",
    }, request_id=request_id)
    return payload, db.execute(
        "select biz.create_ppl_vendor(%s::jsonb)", (json.dumps(payload),)
    ).fetchone()[0]


def test_pg_jsonb_text_digest_golden(db):
    payload_a = '{"b":2,"a":1,"nested":{"y":2,"x":1}}'
    payload_b = '{ "nested" : {"x":1,"y":2}, "a":1, "b":2 }'
    text_a, digest_a = db.execute(
        "select %s::jsonb::text, encode(digest(convert_to(%s::jsonb::text,'UTF8'),'sha256'),'hex')",
        (payload_a, payload_a),
    ).fetchone()
    text_b, digest_b = db.execute(
        "select %s::jsonb::text, encode(digest(convert_to(%s::jsonb::text,'UTF8'),'sha256'),'hex')",
        (payload_b, payload_b),
    ).fetchone()
    assert text_a == text_b == '{"a": 1, "b": 2, "nested": {"x": 1, "y": 2}}'
    assert digest_a == digest_b == hashlib.sha256(text_a.encode()).hexdigest()


def test_identical_retry_replays_one_private_receipt(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    request_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    payload, first = create_vendor(db, request_id=request_id)
    second = db.execute(
        "select biz.create_ppl_vendor(%s::jsonb)", (json.dumps(payload),)
    ).fetchone()[0]
    assert first["replayed"] is False
    assert second == {**first, "replayed": True}
    reset(db)
    assert db.execute("select count(*) from biz.vendors").fetchone()[0] == 1
    assert db.execute("select count(*) from app.command_receipts").fetchone()[0] == 1


def test_changed_retry_conflicts_and_failure_has_no_receipt(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    request_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
    payload, _ = create_vendor(db, request_id=request_id)
    payload["body"]["name_ko"] = "다른 합성명"
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute("select biz.create_ppl_vendor(%s::jsonb)", (json.dumps(payload),))
    assert "PPL_IDEMPOTENCY_CONFLICT" in str(exc.value)
    bad = command({"vendor_key": "bad", "extra": True})
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute("select biz.create_ppl_vendor(%s::jsonb)", (json.dumps(bad),))
    assert "PPL_UNKNOWN_FIELD" in str(exc.value)
    reset(db)
    assert db.execute(
        "select count(*) from app.command_receipts where request_id=%s",
        (bad["request_id"],),
    ).fetchone()[0] == 0


def test_command_result_is_actor_scoped_and_same_lock(db):
    add_member(db, OWNER)
    add_member(db, VIEWER, role="viewer")
    auth(db, OWNER)
    request_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
    _, created = create_vendor(db, request_id=request_id)
    found = db.execute(
        "select biz.get_ppl_command_result(%s::jsonb)",
        (json.dumps({"schema_version":1,"operation":"create_ppl_vendor","request_id":request_id}),),
    ).fetchone()[0]
    assert found["data"]["state"] == "applied"
    assert found["data"]["response"] == {**created, "replayed": True}
    reset(db)
    auth(db, VIEWER)
    absent = db.execute(
        "select biz.get_ppl_command_result(%s::jsonb)",
        (json.dumps({"schema_version":1,"operation":"create_ppl_vendor","request_id":request_id}),),
    ).fetchone()[0]
    assert absent["data"] == {"state":"confirmed_absent","response":None}
```

- [ ] In the same `db/tests/test_ppl_offer_api_contract.py` file, append these
  complete cursor/reference/read-ACL tests. The imports above intentionally
  include the concurrency and canonical-base64 helpers used below:

```python
def _reference_request(kind, *, query=None, channel_id=None, limit=50, after=None):
    return {
        "schema_version": 1,
        "kind": kind,
        "filters": {"query": query, "channel_id": channel_id},
        "limit": limit,
        "after": after,
    }


def _list_reference(db, request):
    return db.execute(
        "select biz.list_ppl_reference_data(%s::jsonb)",
        (json.dumps(request),),
    ).fetchone()[0]


def _decode_cursor(cursor):
    prefix, encoded, digest_hex = cursor.split(".")
    assert prefix == "ppl1"
    raw = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    assert hashlib.sha256(raw).hexdigest() == digest_hex
    return json.loads(raw)


def _encode_cursor(db, body):
    canonical = db.execute(
        "select %s::jsonb::text", (json.dumps(body),)
    ).fetchone()[0]
    raw = canonical.encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    return f"ppl1.{encoded}.{hashlib.sha256(raw).hexdigest()}"


def _raw_cursor(raw):
    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    return f"ppl1.{encoded}.{hashlib.sha256(raw).hexdigest()}"


def _noncanonical_base64url_alias(encoded):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    remainder = len(encoded) % 4
    assert remainder in (2, 3), "fixture must have unused base64 pad bits"
    unused_bits = 4 if remainder == 2 else 2
    index = alphabet.index(encoded[-1])
    assert index & ((1 << unused_bits) - 1) == 0
    alias = encoded[:-1] + alphabet[index | 1]
    assert alias != encoded
    assert base64.urlsafe_b64decode(alias + "=" * (-len(alias) % 4)) == \
        base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    return alias


def test_reference_empty_page_and_terminal_null_cursor(db):
    add_member(db, OWNER)
    auth(db, OWNER)
    empty = _list_reference(db, _reference_request("product", limit=1))
    assert empty["data"]["items"] == []
    assert empty["data"]["snapshot_at"].endswith("Z")
    assert empty["data"]["next_cursor"] is None
    reset(db)
    db.execute("insert into biz.products(name_ko) values ('합성 단일 상품')")
    auth(db, OWNER)
    terminal = _list_reference(db, _reference_request("product", limit=1))
    assert len(terminal["data"]["items"]) == 1
    assert terminal["data"]["next_cursor"] is None


def test_reference_tie_order_is_id_desc_without_duplicates(db):
    add_member(db, OWNER)
    created_at = "2026-01-02T03:04:05Z"
    ids = [
        db.execute(
            "insert into biz.products(name_ko,created_at) values (%s,%s) returning id",
            (f"합성 상품 {index}", created_at),
        ).fetchone()[0]
        for index in range(3)
    ]
    auth(db, OWNER)
    first = _list_reference(db, _reference_request("product", limit=2))
    assert [item["id"] for item in first["data"]["items"]] == sorted(
        ids, reverse=True
    )[:2]
    second = _list_reference(
        db,
        _reference_request(
            "product", limit=2, after=first["data"]["next_cursor"]
        ),
    )
    assert [item["id"] for item in second["data"]["items"]] == [
        min(ids)
    ]
    assert second["data"]["next_cursor"] is None


def test_reference_cursor_rejects_changed_kind_and_filter(db):
    add_member(db, OWNER)
    db.execute("insert into biz.products(name_ko) values ('합성 A'),('합성 B')")
    auth(db, OWNER)
    cursor = _list_reference(
        db, _reference_request("product", limit=1)
    )["data"]["next_cursor"]
    assert cursor is not None
    changed = [
        _reference_request("channel", limit=1, after=cursor),
        _reference_request("product", query="합성", limit=1, after=cursor),
    ]
    for request in changed:
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            _list_reference(db, request)
        assert "PPL_INVALID_CURSOR" in str(exc.value)


def test_reference_cursor_rejects_bad_base64_digest_and_future_snapshot(db):
    add_member(db, OWNER)
    db.execute("insert into biz.products(name_ko) values ('합성 A'),('합성 B')")
    auth(db, OWNER)
    cursor = _list_reference(
        db, _reference_request("product", limit=1)
    )["data"]["next_cursor"]
    prefix, encoded, digest_hex = cursor.split(".")
    invalid = [
        f"{prefix}.***.{digest_hex}",
        f"{prefix}.{encoded}.{'0' * 64}",
    ]
    body = _decode_cursor(cursor)
    body["snapshot_at"] = "2999-01-01T00:00:00Z"
    invalid.append(_encode_cursor(db, body))
    for bad_cursor in invalid:
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            _list_reference(
                db, _reference_request("product", limit=1, after=bad_cursor)
            )
        assert "PPL_INVALID_CURSOR" in str(exc.value)


def test_reference_cursor_rejects_framing_utf8_and_noncanonical_json(db):
    add_member(db, OWNER)
    db.execute("insert into biz.products(name_ko) values ('합성 A'),('합성 B')")
    auth(db, OWNER)
    cursor = _list_reference(
        db, _reference_request("product", limit=1)
    )["data"]["next_cursor"]
    prefix, encoded, digest_hex = cursor.split(".")
    body = _decode_cursor(cursor)
    noncanonical_json = json.dumps(
        body, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert noncanonical_json != db.execute(
        "select %s::jsonb::text", (json.dumps(body),)
    ).fetchone()[0].encode("utf-8")
    invalid = [
        f"ppl2.{encoded}.{digest_hex}",
        f"{prefix}.{encoded}.{digest_hex}.extra",
        f"{prefix}.***.{digest_hex}",
        f"{prefix}.A.{hashlib.sha256(b'').hexdigest()}",
        _raw_cursor(b"\xff"),
        _raw_cursor(noncanonical_json),
    ]
    for bad_cursor in invalid:
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            _list_reference(
                db, _reference_request("product", limit=1, after=bad_cursor)
            )
        assert "PPL_INVALID_CURSOR" in str(exc.value)


@pytest.mark.parametrize("mutation", ["missing", "extra", "bad_sort_id", "bad_sort_time"])
def test_reference_cursor_rejects_missing_extra_and_sort_keys(db, mutation):
    add_member(db, OWNER)
    db.execute("insert into biz.products(name_ko) values ('합성 A'),('합성 B')")
    auth(db, OWNER)
    cursor = _list_reference(
        db, _reference_request("product", limit=1)
    )["data"]["next_cursor"]
    body = _decode_cursor(cursor)
    if mutation == "missing":
        body.pop("last_id")
    elif mutation == "extra":
        body["extra"] = True
    elif mutation == "bad_sort_id":
        body["last_id"] = 1.5
    else:
        body["last_created_at"] = "2999-01-01T00:00:00Z"
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _list_reference(
            db, _reference_request(
                "product", limit=1, after=_encode_cursor(db, body)
            ),
        )
    assert "PPL_INVALID_CURSOR" in str(exc.value)


def test_reference_cursor_rejects_noncanonical_base64url_pad_bits(db):
    add_member(db, OWNER)
    db.execute("insert into biz.products(name_ko) values ('합성 A'),('합성 B')")
    auth(db, OWNER)
    cursor = _list_reference(
        db, _reference_request("product", limit=1)
    )["data"]["next_cursor"]
    body = _decode_cursor(cursor)
    canonical = None
    for last_id in range(1, 100):
        body["last_id"] = last_id
        candidate = _encode_cursor(db, body)
        if len(candidate.split(".")[1]) % 4 in (2, 3):
            canonical = candidate
            break
    assert canonical is not None
    prefix, encoded, digest_hex = canonical.split(".")
    alias = _noncanonical_base64url_alias(encoded)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _list_reference(
            db,
            _reference_request(
                "product", limit=1,
                after=f"{prefix}.{alias}.{digest_hex}",
            ),
        )
    assert "PPL_INVALID_CURSOR" in str(exc.value)


def test_all_five_reference_kinds_have_closed_projection(db):
    add_member(db, OWNER)
    channel = db.execute(
        "insert into biz.channels(code,name_ko) "
        "values ('ZZ','합성채널') returning id"
    ).fetchone()[0]
    later_matching_channel = db.execute(
        "insert into biz.channels(code,name_ko) "
        "values ('합성채널','합성다른채널') returning id"
    ).fetchone()[0]
    assert channel < later_matching_channel
    product = db.execute(
        "insert into biz.products(name_ko) values ('합성상품') returning id"
    ).fetchone()[0]
    db.execute(
        "insert into biz.tv_shows(name_ko,broadcaster_ko) "
        "values ('합성프로그램','합성채널')"
    )
    db.execute(
        """insert into biz.broadcast_slots(
             broadcast_date,start_time,channel_id,product_id,commission_model,
             source,entered_by)
           values ('2026-12-01','10:00',%s,%s,'정률',
                   'excel_import','합성입력자')""",
        (channel, product),
    )
    auth(db, OWNER)
    create_vendor(db)
    expected_keys = {
        "id", "revision_id", "key", "label_ko", "channel_id",
        "product_id", "slot_at", "commission_model",
    }
    for kind in ("product", "eligible_slot", "vendor", "channel", "tv_show"):
        response = _list_reference(db, _reference_request(kind))
        assert response["data"]["kind"] == kind
        assert response["data"]["items"]
        assert all(set(item) == expected_keys for item in response["data"]["items"])
    tv_show = _list_reference(db, _reference_request("tv_show"))["data"]["items"]
    assert len(tv_show) == 1 and tv_show[0]["channel_id"] == channel
    assert _list_reference(db, _reference_request(
        "tv_show", channel_id=later_matching_channel,
    ))["data"]["items"] == []


def test_reference_and_recovery_have_no_anon_execute(db):
    db.execute("set role anon")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _list_reference(db, _reference_request("product"))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute(
            "select biz.get_ppl_command_result(%s::jsonb)",
            (json.dumps({
                "schema_version": 1,
                "operation": "create_ppl_vendor",
                "request_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            }),),
        )


def _db_dsn(db):
    return f"postgresql://postgres:postgres@127.0.0.1:54322/{db.info.dbname}"


def _wait_for_advisory_wait(db, pid):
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


def test_first_reference_page_waits_for_preexisting_writer_whole_transaction(db):
    add_member(db, OWNER)
    writer_ready = threading.Event()
    release_writer = threading.Event()
    reader_pid_ready = threading.Event()
    state = {}

    def write_two_rows():
        with psycopg.connect(_db_dsn(db), autocommit=False) as conn:
            ids = [row[0] for row in conn.execute(
                "insert into biz.products(name_ko) values "
                "('합성 선행 쓰기 A'),('합성 선행 쓰기 B') returning id"
            ).fetchall()]
            writer_ready.set()
            assert release_writer.wait(5)
            conn.commit()
            return ids

    def read_first_page():
        with psycopg.connect(_db_dsn(db), autocommit=True) as conn:
            auth(conn, OWNER)
            state["reader_pid"] = conn.execute(
                "select pg_backend_pid()"
            ).fetchone()[0]
            reader_pid_ready.set()
            return _list_reference(
                conn, _reference_request("product", limit=50)
            )["data"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        writer = pool.submit(write_two_rows)
        assert writer_ready.wait(5)
        reader = pool.submit(read_first_page)
        assert reader_pid_ready.wait(5)
        try:
            assert _wait_for_advisory_wait(db, state["reader_pid"])
        finally:
            release_writer.set()
        written_ids = writer.result(timeout=5)
        page = reader.result(timeout=5)
    assert {item["id"] for item in page["items"]} == set(written_ids)


def test_writer_after_page_one_cannot_enter_snapshot_and_page_two_does_not_lock(db):
    add_member(db, OWNER)
    original_ids = [row[0] for row in db.execute(
        "insert into biz.products(name_ko) values "
        "('합성 원본 A'),('합성 원본 B'),('합성 원본 C') returning id"
    ).fetchall()]
    auth(db, OWNER)
    first = _list_reference(
        db, _reference_request("product", limit=1)
    )["data"]
    reset(db)
    writer_ready = threading.Event()
    release_writer = threading.Event()

    def write_after_snapshot():
        with psycopg.connect(_db_dsn(db), autocommit=False) as conn:
            ids = [row[0] for row in conn.execute(
                "insert into biz.products(name_ko) values "
                "('합성 후행 쓰기 A'),('합성 후행 쓰기 B') returning id"
            ).fetchall()]
            writer_ready.set()
            assert release_writer.wait(5)
            conn.commit()
            return ids

    def read_later_page():
        with psycopg.connect(_db_dsn(db), autocommit=True) as conn:
            auth(conn, OWNER)
            return _list_reference(conn, _reference_request(
                "product", limit=50, after=first["next_cursor"]
            ))["data"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        writer = pool.submit(write_after_snapshot)
        assert writer_ready.wait(5)
        try:
            second = pool.submit(read_later_page).result(timeout=2)
        finally:
            release_writer.set()
        later_ids = writer.result(timeout=5)
    paged_ids = [item["id"] for item in first["items"] + second["items"]]
    assert set(paged_ids) == set(original_ids)
    assert not set(paged_ids) & set(later_ids)
    assert second["snapshot_at"] == first["snapshot_at"]
    auth(db, OWNER)
    third = _list_reference(db, _reference_request(
        "product", limit=50, after=first["next_cursor"]
    ))["data"]
    reset(db)
    assert not {item["id"] for item in third["items"]} & set(later_ids)
    assert third["snapshot_at"] == first["snapshot_at"]
    assert db.execute(
        "select bool_and(created_at>%s::timestamptz) "
        "from biz.products where id=any(%s)",
        (first["snapshot_at"], later_ids),
    ).fetchone() == (True,)
```

- [ ] Create `db/tests/test_ppl_offer_domain.py` with complete direct-table
  structural cases. Use trusted admin inserts only to isolate constraints:

```python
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
```

- [ ] Create `db/tests/test_ppl_offer_write_path.py` with this complete content:

```python
import concurrent.futures
import copy
import json
import re
import threading
import time
import uuid

import psycopg
import pytest

OWNER = "11111111-1111-4111-8111-111111111111"
VIEWER = "22222222-2222-4222-8222-222222222222"
OUTSIDER = "33333333-3333-4333-8333-333333333333"
PUBLIC_TASK2_DEFINERS = (
    "create_ppl_vendor", "revise_ppl_vendor",
    "create_ppl_choice_set", "revise_ppl_choice_set",
    "record_ppl_offer_revision", "get_ppl_command_result",
    "list_ppl_reference_data",
)
TASK2_NAMED_HANDLER_DEFINERS = {
    "create_ppl_vendor", "create_ppl_choice_set",
    "revise_ppl_choice_set", "record_ppl_offer_revision",
}

DOMAIN_TABLES = (
    "vendors", "vendor_revisions", "ppl_choice_sets",
    "ppl_choice_set_revisions", "ppl_choice_set_targets",
    "ppl_choice_set_events", "ppl_offer_options", "ppl_offer_revisions",
    "ppl_offer_deliverables", "ppl_offer_constraint_facts",
)
HEAD_VIEWS = ("vendor_heads", "ppl_choice_set_heads", "ppl_offer_heads")


def _add_member(db, user_id, role="owner"):
    db.execute(
        "insert into app.members(user_id,role,active,created_by) "
        "values (%s,%s,true,%s)",
        (user_id, role, OWNER),
    )


def _auth(db, user_id, email="synthetic@example.test"):
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (user_id,))
    db.execute(
        "select set_config('request.jwt.claims',%s,false)",
        (json.dumps({"sub": user_id, "email": email}),),
    )


def _reset(db):
    db.execute("reset role")
    db.execute("select set_config('request.jwt.claim.sub','',false)")
    db.execute("select set_config('request.jwt.claims','',false)")


def _wait_for_advisory_wait(db, pid):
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


def _command(body, *, head=None, request_id=None):
    return {
        "schema_version": 1,
        "request_id": request_id or str(uuid.uuid4()),
        "expected_head_id": head,
        "body": body,
    }


def _rpc(db, operation, payload):
    return db.execute(
        f"select biz.{operation}(%s::jsonb)", (json.dumps(payload),)
    ).fetchone()[0]


def _seed_refs(db):
    _reset(db)
    channel = db.execute(
        "insert into biz.channels(code,name_ko) "
        "values ('ZZ','합성채널') returning id"
    ).fetchone()[0]
    product = db.execute(
        "insert into biz.products(name_ko) values ('합성상품') returning id"
    ).fetchone()[0]
    show = db.execute(
        "insert into biz.tv_shows(name_ko,broadcaster_ko) "
        "values ('합성프로그램','합성채널') returning id"
    ).fetchone()[0]
    slot = db.execute(
        """insert into biz.broadcast_slots(
             broadcast_date,start_time,channel_id,product_id,commission_model,
             source,entered_by)
           values ('2026-12-01','10:00',%s,%s,'정률',
                   'excel_import','합성입력자') returning id""",
        (channel, product),
    ).fetchone()[0]
    _auth(db, OWNER)
    return {
        "channel_id": channel,
        "product_id": product,
        "show_id": show,
        "slot_id": slot,
    }


def _vendor_body(key="vendor_demo"):
    return {
        "vendor_key": key,
        "name_ko": "합성 공급자",
        "vendor_type": "other",
        "contact_note": None,
        "source_ref": "synthetic://vendor",
        "confirmation_reason": "합성 최초 기록",
    }


def _create_vendor(db, key="vendor_demo"):
    return _rpc(db, "create_ppl_vendor", _command(_vendor_body(key)))["data"]


def _choice_body(refs, vendor_id, key="choice_demo", targets=None):
    if targets is None:
        targets = [{
            "client_ref": "target_a",
            "slot_id": refs["slot_id"],
            "window_label": None,
            "weight": None,
            "primary_target": True,
            "commission_model_assumption": None,
            "source_ref": "synthetic://target",
            "confirmation_reason": "합성 대상 확인",
        }]
    return {
        "choice_set_key": key,
        "vendor_id": vendor_id,
        "product_id": refs["product_id"],
        "title": "합성 제안 비교",
        "objective": "direct_sales",
        "target_window_start": "2026-12-01T00:00:00Z",
        "target_window_end": "2026-12-31T00:00:00Z",
        "decision_deadline": "2026-11-30T00:00:00Z",
        "choice_set_budget_amount": None,
        "downside_limit_amount": None,
        "experimental_allowed": False,
        "target_audience_description": None,
        "source_ref": "synthetic://choice",
        "confirmation_reason": "합성 선택 묶음 확인",
        "targets": targets,
    }


def _create_choice(db, refs, vendor_id, key="choice_demo", targets=None):
    body = _choice_body(refs, vendor_id, key, targets)
    return body, _rpc(db, "create_ppl_choice_set", _command(body))["data"]


def _revise_choice_body(create_body, choice, *, reopen=False):
    body = {
        key: copy.deepcopy(value)
        for key, value in create_body.items()
        if key not in {"choice_set_key", "vendor_id", "product_id"}
    }
    body.update({
        "choice_set_id": choice["choice_set_id"],
        "choice_set_revision_id": choice["choice_set_revision_id"],
        "reopen": reopen,
        "revision_reason": "합성 선택 묶음 개정",
    })
    return body


def _deliverable(refs, client_ref="deliverable_a", *, keep_raw=False):
    program = (
        {
            "mode": "keep_raw",
            "program_id": None,
            "raw_title": "합성 원문 프로그램",
            "reason": "정규 항목 미확정",
        }
        if keep_raw
        else {
            "mode": "canonical",
            "program_id": refs["show_id"],
            "raw_title": None,
            "reason": None,
        }
    )
    return {
        "client_ref": client_ref,
        "channel_id": refs["channel_id"],
        "program": program,
        "proposed_air_start": "2026-12-02T01:00:00Z",
        "proposed_air_end": "2026-12-02T02:00:00Z",
        "placement_mode": "studio",
        "integration_level": "mention",
        "duration_seconds": None,
        "exposure_count": None,
        "product_used_by_cast": None,
        "brand_name_spoken": None,
        "close_up_guaranteed": None,
        "category_exclusivity": None,
        "replay_included": None,
        "ott_included": None,
        "online_clip_included": None,
        "clip_usage_rights": None,
        "make_good_terms": None,
        "cancellation_terms": None,
        "guarantee_text": None,
        "notes": None,
    }


def _offer_body(refs, choice, *, key="option_a", target_id=None):
    if target_id is None:
        target_id = choice["target_ids"][0]["target_id"]
    return {
        "mode": "create",
        "choice_set_id": choice["choice_set_id"],
        "option_id": None,
        "offer_revision_id": None,
        "option_key": key,
        "quote_expiry": "2026-11-30",
        "source_quoted_amount": "1100",
        "quoted_base_amount": "1000",
        "quote_vat_basis": "included",
        "quoted_vat_amount": "100",
        "nonrecoverable_vat_amount": "0",
        "agency_fee": "0",
        "production_cost": "0",
        "other_cost": "0",
        "currency": "KRW",
        "state": "confirmed",
        "source_document_sha256": None,
        "source_ref": "synthetic://offer",
        "revision_reason": "합성 최초 제안",
        "deliverables": [_deliverable(refs)],
        "constraint_facts": [{
            "constraint_code": "inventory_available",
            "value": "pass",
            "scope_type": "target",
            "target_id": target_id,
            "deliverable_client_ref": None,
            "source_ref": "synthetic://constraint",
            "confirmation_reason": "합성 제약 확인",
        }],
    }


def _stack(db, *, vendor_key="vendor_demo", choice_key="choice_demo"):
    refs = _seed_refs(db)
    vendor = _create_vendor(db, vendor_key)
    choice_body, choice = _create_choice(
        db, refs, vendor["vendor_id"], choice_key
    )
    return refs, vendor, choice_body, choice


def _seed_domain_graph(db):
    _add_member(db, OWNER)
    _add_member(db, VIEWER, "viewer")
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    _rpc(db, "record_ppl_offer_revision", _command(_offer_body(refs, choice)))


def _assert_ppl_error(db, operation, payload, code):
    with pytest.raises(psycopg.Error) as exc:
        _rpc(db, operation, payload)
    assert code in str(exc.value)


def _minimal_envelope(operation, schema_version=1):
    if operation == "create_ppl_vendor":
        payload = _command(_vendor_body("envelope_vendor"))
    elif operation == "get_ppl_command_result":
        payload = {
            "schema_version": 1,
            "operation": "create_ppl_vendor",
            "request_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        }
    else:
        payload = {
            "schema_version": 1,
            "kind": "channels",
            "filters": {"query": None, "channel_id": None},
            "limit": 50,
            "after": None,
        }
    payload["schema_version"] = schema_version
    return payload


@pytest.mark.parametrize("operation", [
    "create_ppl_vendor", "get_ppl_command_result", "list_ppl_reference_data",
])
@pytest.mark.parametrize("payload", [None, [], "not-an-object", 1, True])
def test_public_envelope_must_be_an_object(db, operation, payload):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    _assert_ppl_error(db, operation, payload, "PPL_INVALID_TYPE")


@pytest.mark.parametrize("operation", [
    "create_ppl_vendor", "get_ppl_command_result", "list_ppl_reference_data",
])
@pytest.mark.parametrize("schema_version", [None, True, "1", 1.0, 0, 2])
def test_schema_version_is_exact_json_integer_one(db, operation, schema_version):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    _assert_ppl_error(
        db, operation, _minimal_envelope(operation, schema_version),
        "PPL_SCHEMA_UNSUPPORTED",
    )


@pytest.mark.parametrize(
    "missing_key", ["schema_version", "request_id", "expected_head_id", "body"]
)
def test_command_envelope_requires_every_key(db, missing_key):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    payload = _command(_vendor_body("missing_envelope_key"))
    del payload[missing_key]
    _assert_ppl_error(db, "create_ppl_vendor", payload, "PPL_INVALID_TYPE")


@pytest.mark.parametrize(("operation", "missing_key"), [
    *(('get_ppl_command_result', key) for key in (
        'schema_version', 'operation', 'request_id',
    )),
    *(('list_ppl_reference_data', key) for key in (
        'schema_version', 'kind', 'filters', 'limit', 'after',
    )),
])
def test_read_envelopes_require_every_key(db, operation, missing_key):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    payload = _minimal_envelope(operation)
    del payload[missing_key]
    _assert_ppl_error(db, operation, payload, "PPL_INVALID_TYPE")


def test_owner_viewer_nonmember_and_anon_boundaries(db):
    _add_member(db, OWNER)
    _add_member(db, VIEWER, "viewer")
    _auth(db, OWNER, "owner@example.test")
    assert _create_vendor(db)["revision_no"] == 1
    _reset(db)
    _auth(db, VIEWER, "viewer@example.test")
    _assert_ppl_error(
        db, "create_ppl_vendor", _command(_vendor_body("viewer_vendor")),
        "PPL_NOT_OWNER",
    )
    _reset(db)
    _auth(db, OUTSIDER, "outsider@example.test")
    _assert_ppl_error(
        db, "create_ppl_vendor", _command(_vendor_body("outsider_vendor")),
        "PPL_NOT_MEMBER",
    )
    _reset(db)
    db.execute("set role anon")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _rpc(db, "create_ppl_vendor", _command(_vendor_body("anon_vendor")))


def test_domain_rows_are_member_readable_and_nonmember_anon_closed(db):
    _seed_domain_graph(db)
    _reset(db)
    _auth(db, VIEWER)
    for relation in DOMAIN_TABLES + HEAD_VIEWS:
        assert db.execute(
            f"select count(*) from biz.{relation}"
        ).fetchone()[0] > 0
    _reset(db)
    _auth(db, OUTSIDER)
    for relation in DOMAIN_TABLES + HEAD_VIEWS:
        assert db.execute(
            f"select count(*) from biz.{relation}"
        ).fetchone()[0] == 0
    _reset(db)
    db.execute("set role anon")
    for relation in DOMAIN_TABLES + HEAD_VIEWS:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(f"select count(*) from biz.{relation}")


def test_owner_client_cannot_directly_mutate_domain_or_heads(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    for relation in DOMAIN_TABLES + HEAD_VIEWS:
        for privilege in ("INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            assert db.execute(
                "select has_table_privilege('authenticated',%s,%s)",
                (f"biz.{relation}", privilege),
            ).fetchone()[0] is False
    for table in DOMAIN_TABLES:
        for statement in (
            f"insert into biz.{table} default values",
            f"update biz.{table} set id=default",
            f"delete from biz.{table}",
            f"truncate biz.{table}",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.execute(statement)


def test_admin_update_delete_and_truncate_hit_append_only_fence(db):
    _seed_domain_graph(db)
    _reset(db)
    for table in DOMAIN_TABLES:
        for statement in (
            f"update biz.{table} set id=default "
            f"where id=(select min(id) from biz.{table})",
            f"delete from biz.{table} where id=(select min(id) from biz.{table})",
            f"truncate biz.{table} cascade",
        ):
            with pytest.raises(psycopg.errors.RaiseException) as exc:
                db.execute(statement)
            assert "PPL_APPEND_ONLY" in str(exc.value)


def test_duplicate_vendor_choice_and_option_keys_are_stable(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    _create_vendor(db, "duplicate_vendor")
    _assert_ppl_error(
        db, "create_ppl_vendor", _command(_vendor_body("duplicate_vendor")),
        "PPL_DUPLICATE_KEY",
    )
    refs, vendor, _, choice = _stack(
        db, vendor_key="choice_vendor", choice_key="duplicate_choice"
    )
    duplicate_choice = _choice_body(
        refs, vendor["vendor_id"], key="duplicate_choice"
    )
    _assert_ppl_error(
        db, "create_ppl_choice_set", _command(duplicate_choice),
        "PPL_DUPLICATE_KEY",
    )
    _rpc(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice, key="duplicate_option")),
    )
    _assert_ppl_error(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice, key="duplicate_option")),
        "PPL_DUPLICATE_KEY",
    )


def test_rounded_money_rejects_more_than_eighteen_integer_digits(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    body = _offer_body(refs, choice)
    body["quoted_base_amount"] = "1000000000000000000"
    _assert_ppl_error(
        db, "record_ppl_offer_revision", _command(body), "PPL_INVALID_TYPE"
    )


def test_unmapped_internal_failure_is_redacted_at_public_boundary(db):
    _add_member(db, OWNER)
    db.execute(
        """create function pg_temp.ppl_injected_internal_failure()
           returns trigger language plpgsql as $$
           begin
             raise exception 'sensitive table and constraint detail';
           end $$"""
    )
    db.execute(
        """create trigger ppl_injected_internal_failure
           before insert on biz.vendors for each row execute function
           pg_temp.ppl_injected_internal_failure()"""
    )
    _auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(_vendor_body("internal_fail")))
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    details = json.loads(exc.value.diag.message_detail)
    assert details == {
        "code": "PPL_INTERNAL",
        "detail": None,
        "message_ko": "내부 오류가 발생했습니다.",
        "path": None,
    }
    assert exc.value.diag.message_hint == "ppl-offer-api-v1"
    rendered = " ".join(
        filter(None, [
            exc.value.diag.message_primary,
            exc.value.diag.message_detail,
            exc.value.diag.message_hint,
        ])
    )
    assert "sensitive" not in rendered
    assert "vendors" not in rendered


def test_assert_failure_is_redacted_at_public_boundary(db):
    _add_member(db, OWNER)
    db.execute("set plpgsql.check_asserts=on")
    db.execute(
        """create function pg_temp.ppl_injected_assert_failure()
           returns trigger language plpgsql as $$
           begin
             assert false, 'assertion_sensitive_token';
             return new;
           end $$"""
    )
    db.execute(
        """create trigger ppl_injected_assert_failure
           before insert on biz.vendors for each row execute function
           pg_temp.ppl_injected_assert_failure()"""
    )
    _auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(_vendor_body("assert_fail")))
    assert exc.value.sqlstate == "P0001"
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    assert "assertion_sensitive_token" not in str(exc.value)


def test_unknown_named_handler_constraint_is_redacted(db):
    _add_member(db, OWNER)
    secret = "unknown_vendor_unique_constraint"
    db.execute(f"""
      create function pg_temp.ppl_unknown_vendor_constraint()
      returns trigger language plpgsql as $$ begin
        raise exception using errcode='23505',message='{secret}',
          constraint='{secret}',table='vendors';
      end $$
    """)
    db.execute("""
      create trigger ppl_unknown_vendor_constraint before insert on biz.vendors
      for each row execute function pg_temp.ppl_unknown_vendor_constraint()
    """)
    _auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(_vendor_body("unknown_unique")))
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_INTERNAL", "detail": None,
        "message_ko": "내부 오류가 발생했습니다.", "path": None,
    }
    assert secret not in str(exc.value)


@pytest.mark.parametrize("sqlstate", ["P0001", "42501"])
def test_spoofed_wire_without_private_marker_is_redacted(db, sqlstate):
    _add_member(db, OWNER)
    db.execute(
        f"""create function pg_temp.ppl_injected_spoofed_failure()
           returns trigger language plpgsql as $$
           begin
             raise exception using errcode='{sqlstate}',message='PPL_NOT_FOUND',
               detail='{{"code":"PPL_NOT_FOUND","detail":{{"secret":"spoofed_sensitive_token"}},"message_ko":"spoofed_sensitive_token","path":"/body"}}',
               hint='ppl-offer-api-v1';
           end $$"""
    )
    db.execute(
        """create trigger ppl_injected_spoofed_failure
           before insert on biz.vendors for each row execute function
           pg_temp.ppl_injected_spoofed_failure()"""
    )
    _auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(_vendor_body("spoofed_fail")))
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_INTERNAL",
        "detail": None,
        "message_ko": "내부 오류가 발생했습니다.",
        "path": None,
    }
    rendered = " ".join(filter(None, [
        str(exc.value), exc.value.diag.message_primary,
        exc.value.diag.message_detail, exc.value.diag.message_hint,
    ]))
    assert "spoofed_sensitive_token" not in rendered


@pytest.mark.parametrize(("sqlstate", "message", "details"), [
    ("P0001", "PPL_NOT_FOUND", {
        "code": "PPL_NOT_FOUND", "detail": None,
        "message_ko": "합성 오류", "path": "/body", "extra": "marked_secret",
    }),
    ("P0001", "PPL_INVALID_TYPE", {
        "code": "PPL_NOT_FOUND", "detail": None,
        "message_ko": "합성 오류", "path": "/body",
    }),
    ("P0001", "PPL_UNKNOWN_CODE", {
        "code": "PPL_UNKNOWN_CODE", "detail": None,
        "message_ko": "합성 오류", "path": "/body",
    }),
    ("42501", "PPL_NOT_FOUND", {
        "code": "PPL_NOT_FOUND", "detail": None,
        "message_ko": "합성 오류", "path": "/body",
    }),
    ("P0001", "PPL_NOT_FOUND", {
        "code": "PPL_NOT_FOUND", "detail": [],
        "message_ko": "합성 오류", "path": "/body",
    }),
    ("P0001", "PPL_NOT_FOUND", {
        "code": "PPL_NOT_FOUND", "detail": None,
        "message_ko": "합성 오류", "path": "not-a-pointer",
    }),
    ("P0001", "PPL_INTERNAL", {
        "code": "PPL_INTERNAL", "detail": {"secret": "marked_secret"},
        "message_ko": "내부 오류가 발생했습니다.", "path": "/secret",
    }),
    ("P0001", "PPL_NOT_FOUND", None),
])
def test_invalid_marked_contract_shape_is_redacted(
        db, sqlstate, message, details):
    detail_text = (
        "not-json" if details is None
        else json.dumps(details, ensure_ascii=False, sort_keys=True)
    )
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        db.execute(
            """select app.ppl_rethrow_or_redact(
                 %s,%s,%s,'ppl-offer-api-v1','app','ppl_contract_error_v1')""",
            (sqlstate, message, detail_text),
        )
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_INTERNAL", "detail": None,
        "message_ko": "내부 오류가 발생했습니다.", "path": None,
    }
    assert "marked_secret" not in str(exc.value)


def test_valid_marked_error_is_reconstructed_without_auxiliary_diagnostics(db):
    _add_member(db, OWNER)
    db.execute(
        """create function pg_temp.ppl_injected_marked_failure()
           returns trigger language plpgsql as $$
           begin
             raise exception using errcode='P0001',message='PPL_NOT_FOUND',
               detail=jsonb_build_object(
                 'code','PPL_NOT_FOUND','detail',null,
                 'message_ko','합성 항목을 찾을 수 없습니다.','path','/body')::text,
               hint='ppl-offer-api-v1',schema='app',
               constraint='ppl_contract_error_v1',
               table='auxiliary_secret_table',column='auxiliary_secret_column';
           end $$"""
    )
    db.execute(
        """create trigger ppl_injected_marked_failure
           before insert on biz.vendors for each row execute function
           pg_temp.ppl_injected_marked_failure()"""
    )
    _auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(_vendor_body("marked_fail")))
    assert exc.value.diag.message_primary == "PPL_NOT_FOUND"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_NOT_FOUND", "detail": None,
        "message_ko": "합성 항목을 찾을 수 없습니다.", "path": "/body",
    }
    rendered = " ".join(filter(None, [
        str(exc.value), exc.value.diag.message_detail,
        exc.value.diag.table_name, exc.value.diag.column_name,
    ]))
    assert "auxiliary_secret" not in rendered


def test_every_public_task2_definer_has_authenticated_redaction_and_auth_first(db):
    rows = dict(db.execute(
        """select p.proname,pg_get_functiondef(p.oid)
             from pg_proc p join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='biz' and p.proname=any(%s)""",
        (list(PUBLIC_TASK2_DEFINERS),),
    ).fetchall())
    assert set(rows) == set(PUBLIC_TASK2_DEFINERS)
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
        first = re.search(r"\bbegin\s+([^;]+);", lowered, re.S).group(1)
        assert first.strip() in {
            "perform app.require_active_owner()",
            "perform app.require_active_member()",
        }
        if name in TASK2_NAMED_HANDLER_DEFINERS:
            assert re.search(
                r"\bend;\s+exception\s+when sqlstate 'p0004' or others then",
                lowered, re.S,
            )


@pytest.mark.parametrize(
    ("nested", "path"),
    [
        ({"nested": {"actor_id": OWNER}}, "/body/extra/nested/actor_id"),
        ([{"deep": {"created_at": "2026-01-01T00:00:00Z"}}],
         "/body/extra/0/deep/created_at"),
    ],
)
def test_recursive_forbidden_leaf_precedes_unknown_parent(db, nested, path):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    body = _vendor_body()
    body["extra"] = nested
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(body))
    assert "PPL_FORBIDDEN_FIELD" in str(exc.value)
    assert path in str(exc.value)


@pytest.mark.parametrize("leaf", ["state", "reason"])
def test_nonreserved_nested_state_and_reason_are_unknown_fields(db, leaf):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    body = _vendor_body()
    body["extra"] = {leaf: "synthetic"}
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(body))
    assert "PPL_UNKNOWN_FIELD" in str(exc.value)
    assert "PPL_FORBIDDEN_FIELD" not in str(exc.value)
    assert "/body/extra" in str(exc.value)


def test_unknown_field_path_uses_json_pointer_escaping(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    body = _vendor_body()
    body["extra/~path"] = "synthetic"
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_vendor", _command(body))
    assert exc.value.diag.message_primary == "PPL_UNKNOWN_FIELD"
    assert json.loads(exc.value.diag.message_detail)["path"] == (
        "/body/extra~1~0path"
    )


def test_public_text_fields_reject_all_unicode_boundary_whitespace(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    whitespace = tuple(chr(codepoint) for codepoint in (
        0x0009, 0x000A, 0x000B, 0x000C, 0x000D, 0x0020, 0x0085,
        0x00A0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004,
        0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200A, 0x2028,
        0x2029, 0x202F, 0x205F, 0x3000,
    ))
    for boundary in whitespace:
        for field, value in (
            ("name_ko", boundary + "합성 공급자"),
            ("name_ko", "합성 공급자" + boundary),
            ("contact_note", boundary + "합성 메모"),
            ("contact_note", "합성 메모" + boundary),
        ):
            body = _vendor_body()
            body[field] = value
            with pytest.raises(psycopg.errors.RaiseException) as exc:
                _rpc(db, "create_ppl_vendor", _command(body))
            assert exc.value.diag.message_primary == "PPL_INVALID_TYPE"
            assert json.loads(exc.value.diag.message_detail)["path"] == \
                f"/body/{field}"


def test_public_timestamp_accepts_seven_and_nine_fraction_digits(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    vendor = _create_vendor(db)
    for digits in ("1234567", "123456789"):
        body = _choice_body(
            refs, vendor["vendor_id"], key=f"choice_fraction_{len(digits)}"
        )
        body["target_window_start"] = f"2026-12-01T00:00:00.{digits}Z"
        body["target_window_end"] = f"2026-12-31T00:00:00.{digits}Z"
        body["decision_deadline"] = f"2026-11-30T00:00:00.{digits}Z"
        result = _rpc(db, "create_ppl_choice_set", _command(body))["data"]
        assert result["choice_set_id"] > 0


@pytest.mark.parametrize("invalid", [
    "2026-12-01T00:00:00.123456789+00:00",
    "2026-12-01T00:00:00.Z",
    "2026-12-01T00:00:00,123Z",
    "2026-12-01T00:00:00.123456789",
])
def test_public_timestamp_rejects_offsets_and_malformed_fractions(db, invalid):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    vendor = _create_vendor(db)
    body = _choice_body(refs, vendor["vendor_id"], key="choice_bad_timestamp")
    body["target_window_start"] = invalid
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(db, "create_ppl_choice_set", _command(body))
    assert exc.value.diag.message_primary == "PPL_INVALID_TYPE"
    assert json.loads(exc.value.diag.message_detail)["path"] == \
        "/body/target_window_start"


def test_vendor_create_and_revise_stale_head_and_same_parent(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    vendor = _create_vendor(db)
    body = {
        "vendor_id": vendor["vendor_id"],
        "vendor_revision_id": vendor["vendor_revision_id"],
        "vendor_key": vendor["vendor_key"],
        "name_ko": "합성 공급자 개정",
        "vendor_type": "other",
        "contact_note": None,
        "active": True,
        "source_ref": "synthetic://vendor",
        "confirmation_reason": "합성 확인",
        "revision_reason": "합성 개정",
    }
    stale = _command(body, head=vendor["vendor_revision_id"] + 1)
    _assert_ppl_error(db, "revise_ppl_vendor", stale, "PPL_STALE_HEAD")
    first = _rpc(
        db, "revise_ppl_vendor",
        _command(body, head=vendor["vendor_revision_id"]),
    )["data"]
    assert first["revision_no"] == 2
    assert db.execute(
        """select revision_no,confirmation_reason,revision_reason
             from biz.vendor_revisions
            where vendor_id=%s
            order by revision_no""",
        (vendor["vendor_id"],),
    ).fetchall() == [
        (1, "합성 최초 기록", "합성 최초 기록"),
        (2, "합성 확인", "합성 개정"),
    ]
    _assert_ppl_error(
        db, "revise_ppl_vendor",
        _command(body, head=vendor["vendor_revision_id"]),
        "PPL_STALE_HEAD",
    )


def test_concurrent_vendor_same_parent_allows_one_revision(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    vendor = _create_vendor(db)
    _reset(db)
    body = {
        "vendor_id": vendor["vendor_id"],
        "vendor_revision_id": vendor["vendor_revision_id"],
        "vendor_key": vendor["vendor_key"],
        "name_ko": "동시 개정",
        "vendor_type": "other",
        "contact_note": None,
        "active": True,
        "source_ref": None,
        "confirmation_reason": "합성 확인",
        "revision_reason": "동시 개정",
    }
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def run_one(_):
        payload = _command(body, head=vendor["vendor_revision_id"])
        try:
            with psycopg.connect(dsn, autocommit=True) as conn:
                _auth(conn, OWNER)
                return _rpc(conn, "revise_ppl_vendor", payload)["data"]["revision_no"]
        except psycopg.Error as exc:
            return exc.diag.message_primary

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run_one, range(2)))
    assert results.count(2) == 1
    assert sum("PPL_STALE_HEAD" in str(value) for value in results) == 1


def test_cross_operation_choice_and_offer_writers_do_not_deadlock(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, create_choice_body, choice = _stack(db, choice_key="lock_order")
    created_offer = _rpc(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice, key="lock_order_offer")),
    )["data"]
    revise_choice = _command(
        _revise_choice_body(create_choice_body, choice),
        head=choice["choice_set_revision_id"],
    )
    revise_offer_body = _offer_body(refs, choice, key="lock_order_offer")
    revise_offer_body.update({
        "mode": "revise",
        "option_id": created_offer["option_id"],
        "offer_revision_id": created_offer["offer_revision_id"],
        "revision_reason": "합성 교차 작업 잠금 순서",
    })
    revise_offer = _command(
        revise_offer_body, head=created_offer["offer_revision_id"],
    )
    _reset(db)
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{db.info.dbname}"
    blocker = psycopg.connect(dsn, autocommit=False)
    blocker.execute("select app.ppl_reference_snapshot_lock()")
    pid_ready = [threading.Event(), threading.Event()]
    pids = [None, None]

    def run(index, operation, payload):
        try:
            with psycopg.connect(dsn, autocommit=True) as connection:
                connection.execute("set lock_timeout='10s'")
                connection.execute("set statement_timeout='15s'")
                _auth(connection, OWNER)
                pids[index] = connection.execute(
                    "select pg_backend_pid()"
                ).fetchone()[0]
                pid_ready[index].set()
                return ("ok", operation, _rpc(connection, operation, payload))
        except psycopg.Error as error:
            return ("error", operation, error.sqlstate, error.diag.message_primary)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(run, 0, "revise_ppl_choice_set", revise_choice),
                pool.submit(run, 1, "record_ppl_offer_revision", revise_offer),
            ]
            try:
                assert all(event.wait(5) for event in pid_ready)
                assert all(_wait_for_advisory_wait(db, pid) for pid in pids)
                with psycopg.connect(dsn, autocommit=True) as probe:
                    probe.execute("set lock_timeout='250ms'")
                    probe.execute(
                        "select 1 from biz.ppl_choice_sets where id=%s for update",
                        (choice["choice_set_id"],),
                    ).fetchone()
            finally:
                blocker.commit()
            outcomes = [future.result(timeout=17) for future in futures]
    finally:
        blocker.rollback()
        blocker.close()
    assert len(outcomes) == 2
    assert any(outcome[0] == "ok" for outcome in outcomes), outcomes
    assert not any(
        outcome[0] == "error" and outcome[2] in {"40P01", "55P03", "57014"}
        for outcome in outcomes
    ), outcomes
    assert all(
        outcome[0] == "ok" or "PPL_SCOPE_MISMATCH" in outcome[3]
        for outcome in outcomes
    ), outcomes


def test_target_weight_modes_and_exact_one(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs = _seed_refs(db)
    vendor = _create_vendor(db)

    def targets(weights):
        return [{
            "client_ref": f"target_{index}",
            "slot_id": refs["slot_id"],
            "window_label": None,
            "weight": weight,
            "primary_target": index == 0,
            "commission_model_assumption": None,
            "source_ref": None,
            "confirmation_reason": "합성 대상",
        } for index, weight in enumerate(weights)]

    _, all_null = _create_choice(
        db, refs, vendor["vendor_id"], "choice_null", targets([None, None])
    )
    assert len(all_null["target_ids"]) == 2
    _, weighted = _create_choice(
        db, refs, vendor["vendor_id"], "choice_weighted",
        targets(["0.4", "0.6"]),
    )
    assert len(weighted["target_ids"]) == 2
    for key, weights in (
        ("choice_mixed", [None, "1"]),
        ("choice_not_one", ["0.4", "0.5"]),
    ):
        _assert_ppl_error(
            db, "create_ppl_choice_set",
            _command(_choice_body(refs, vendor["vendor_id"], key, targets(weights))),
            "PPL_INVALID_TYPE",
        )


def test_target_deliverable_and_option_caps(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs = _seed_refs(db)
    vendor = _create_vendor(db)

    def target(index):
        return {
            "client_ref": f"target_{index:02d}",
            "slot_id": refs["slot_id"],
            "window_label": None,
            "weight": None,
            "primary_target": index == 0,
            "commission_model_assumption": None,
            "source_ref": None,
            "confirmation_reason": "합성 대상",
        }

    _, choice_20 = _create_choice(
        db, refs, vendor["vendor_id"], "choice_twenty",
        [target(index) for index in range(20)],
    )
    _assert_ppl_error(
        db, "create_ppl_choice_set",
        _command(_choice_body(
            refs, vendor["vendor_id"], "choice_twenty_one",
            [target(index) for index in range(21)],
        )),
        "PPL_PAYLOAD_LIMIT",
    )
    offer = _offer_body(refs, choice_20, key="option_twenty")
    offer["deliverables"] = [
        _deliverable(refs, f"deliverable_{index:02d}") for index in range(20)
    ]
    assert len(
        _rpc(db, "record_ppl_offer_revision", _command(offer))["data"][
            "deliverable_ids"
        ]
    ) == 20
    overflow = _offer_body(refs, choice_20, key="option_twenty_one")
    overflow["deliverables"] = [
        _deliverable(refs, f"overflow_{index:02d}") for index in range(21)
    ]
    _assert_ppl_error(
        db, "record_ppl_offer_revision", _command(overflow),
        "PPL_PAYLOAD_LIMIT",
    )

    _reset(db)
    for index in range(48):
        db.execute(
            """insert into biz.ppl_offer_options(
                 choice_set_id,vendor_id,option_key,created_by)
               values (%s,%s,%s,%s)""",
            (
                choice_20["choice_set_id"], vendor["vendor_id"],
                f"seed_option_{index:02d}", OWNER,
            ),
        )
    _auth(db, OWNER)
    fiftieth = _offer_body(refs, choice_20, key="option_fiftieth")
    assert _rpc(
        db, "record_ppl_offer_revision", _command(fiftieth)
    )["data"]["revision_no"] == 1
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(
            db, "record_ppl_offer_revision",
            _command(_offer_body(
                refs, choice_20, key="option_fifty_first"
            )),
        )
    assert exc.value.diag.message_primary == "PPL_PAYLOAD_LIMIT"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_PAYLOAD_LIMIT",
        "detail": {"actual": 51, "limit": 50},
        "message_ko": "허용된 항목 수를 초과했습니다.",
        "path": "/body/option_key",
    }


@pytest.mark.parametrize(
    ("basis", "source", "base", "vat", "nonrecoverable"),
    [
        ("included", "1100", "1000", "100", "0"),
        ("excluded", "1000", "1000", "100", "0"),
        ("not_applicable", "1000", "1000", "0", "0"),
        ("unknown", None, None, None, None),
    ],
)
def test_vat_modes_record_without_inference(
    db, basis, source, base, vat, nonrecoverable
):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    body = _offer_body(refs, choice)
    body.update({
        "quote_vat_basis": basis,
        "source_quoted_amount": source,
        "quoted_base_amount": base,
        "quoted_vat_amount": vat,
        "nonrecoverable_vat_amount": nonrecoverable,
    })
    assert _rpc(
        db, "record_ppl_offer_revision", _command(body)
    )["data"]["state"] == "confirmed"


@pytest.mark.parametrize(
    ("mutation", "code"),
    [
        ("negative_money", "PPL_INVALID_TYPE"),
        ("currency", "PPL_INVALID_ENUM"),
        ("vat_tuple", "PPL_INVALID_VAT"),
        ("nonrecoverable_vat", "PPL_INVALID_VAT"),
        ("air_order", "PPL_INVALID_TYPE"),
        ("duration", "PPL_INVALID_TYPE"),
        ("exposure", "PPL_INVALID_TYPE"),
        ("keep_raw_nulls", "PPL_INVALID_TYPE"),
    ],
)
def test_invalid_money_vat_currency_and_deliverable_bounds(db, mutation, code):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    body = _offer_body(refs, choice)
    if mutation == "negative_money":
        body["agency_fee"] = "-1"
    elif mutation == "currency":
        body["currency"] = "USD"
    elif mutation == "vat_tuple":
        body["source_quoted_amount"] = "1200"
    elif mutation == "nonrecoverable_vat":
        body["nonrecoverable_vat_amount"] = "101"
    elif mutation == "air_order":
        body["deliverables"][0]["proposed_air_end"] = (
            body["deliverables"][0]["proposed_air_start"]
        )
    elif mutation == "duration":
        body["deliverables"][0]["duration_seconds"] = 0
    elif mutation == "exposure":
        body["deliverables"][0]["exposure_count"] = 1001
    else:
        body["deliverables"][0]["program"] = {
            "mode": "keep_raw",
            "program_id": None,
            "raw_title": None,
            "reason": None,
        }
    _assert_ppl_error(
        db, "record_ppl_offer_revision", _command(body), code
    )


@pytest.mark.parametrize("value", ["01", "+1", "1e2", "-0", "NaN", "Infinity"])
def test_noncanonical_decimal_is_rejected_on_complete_offer(db, value):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    body = _offer_body(refs, choice)
    body.update({
        "quote_vat_basis": "unknown",
        "source_quoted_amount": value,
        "quoted_base_amount": None,
        "quoted_vat_amount": None,
        "nonrecoverable_vat_amount": None,
    })
    _assert_ppl_error(
        db, "record_ppl_offer_revision", _command(body), "PPL_INVALID_TYPE"
    )


def test_constraint_scope_rejects_other_choice_and_unknown_deliverable(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, vendor, _, choice_a = _stack(db)
    _, choice_b = _create_choice(
        db, refs, vendor["vendor_id"], "choice_other"
    )
    wrong_target = _offer_body(
        refs, choice_a, key="wrong_target",
        target_id=choice_b["target_ids"][0]["target_id"],
    )
    _assert_ppl_error(
        db, "record_ppl_offer_revision", _command(wrong_target),
        "PPL_SCOPE_MISMATCH",
    )
    wrong_deliverable = _offer_body(refs, choice_a, key="wrong_deliverable")
    wrong_deliverable["constraint_facts"][0].update({
        "scope_type": "deliverable",
        "target_id": None,
        "deliverable_client_ref": "missing_deliverable",
    })
    _assert_ppl_error(
        db, "record_ppl_offer_revision", _command(wrong_deliverable),
        "PPL_SCOPE_MISMATCH",
    )


def test_option_revision_cannot_cross_choice_identity(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, vendor, _, choice_a = _stack(db)
    _, choice_b = _create_choice(
        db, refs, vendor["vendor_id"], "choice_other"
    )
    created = _rpc(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice_a)),
    )["data"]
    revise = _offer_body(refs, choice_b, key="option_a")
    revise.update({
        "mode": "revise",
        "option_id": created["option_id"],
        "offer_revision_id": created["offer_revision_id"],
    })
    _assert_ppl_error(
        db, "record_ppl_offer_revision",
        _command(revise, head=created["offer_revision_id"]),
        "PPL_SCOPE_MISMATCH",
    )


def test_offer_revision_preserves_history_and_concurrent_head_is_single(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    first = _rpc(
        db, "record_ppl_offer_revision", _command(_offer_body(refs, choice))
    )["data"]
    body = _offer_body(refs, choice)
    body.update({
        "mode": "revise",
        "option_id": first["option_id"],
        "offer_revision_id": first["offer_revision_id"],
        "source_quoted_amount": "2200",
        "quoted_base_amount": "2000",
        "quoted_vat_amount": "200",
        "revision_reason": "합성 2차 개정",
    })
    second = _rpc(
        db, "record_ppl_offer_revision",
        _command(body, head=first["offer_revision_id"]),
    )["data"]
    assert second["revision_no"] == 2
    _reset(db)
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def run_one(index):
        concurrent = copy.deepcopy(body)
        concurrent.update({
            "offer_revision_id": second["offer_revision_id"],
            "source_quoted_amount": "3300",
            "quoted_base_amount": "3000",
            "quoted_vat_amount": "300",
            "revision_reason": f"합성 동시 개정 {index}",
        })
        try:
            with psycopg.connect(dsn, autocommit=True) as conn:
                _auth(conn, OWNER)
                return _rpc(
                    conn, "record_ppl_offer_revision",
                    _command(concurrent, head=second["offer_revision_id"]),
                )["data"]["revision_no"]
        except psycopg.Error as exc:
            return exc.diag.message_primary

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run_one, range(2)))
    assert results.count(3) == 1
    assert sum("PPL_STALE_HEAD" in str(value) for value in results) == 1
    with psycopg.connect(dsn, autocommit=True) as conn:
        rows = conn.execute(
            "select id,revision_no,supersedes_id,quoted_base_amount "
            "from biz.ppl_offer_revisions where option_id=%s order by revision_no",
            (first["option_id"],),
        ).fetchall()
        assert [row[1] for row in rows] == [1, 2, 3]
        assert rows[0][2] is None
        assert rows[1][2] == rows[0][0]
        assert rows[2][2] == rows[1][0]
        assert [row[3] for row in rows] == [1000, 2000, 3000]
        assert conn.execute(
            "select count(*) from biz.ppl_offer_heads where option_id=%s",
            (first["option_id"],),
        ).fetchone()[0] == 1


@pytest.mark.parametrize("terminal", ["expired", "cancelled"])
def test_expired_and_cancelled_require_explicit_reopen(db, terminal):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, create_body, choice = _stack(
        db, choice_key=f"choice_{terminal}"
    )
    _reset(db)
    db.execute(
        """insert into biz.ppl_choice_set_events(
             choice_set_id,choice_set_revision_id,event_type,reason,created_by)
           values (%s,%s,%s,'합성 종료',%s)""",
        (
            choice["choice_set_id"], choice["choice_set_revision_id"],
            terminal, OWNER,
        ),
    )
    _auth(db, OWNER)
    _assert_ppl_error(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice)),
        "PPL_INVALID_TRANSITION",
    )
    reopened = _rpc(
        db, "revise_ppl_choice_set",
        _command(
            _revise_choice_body(create_body, choice, reopen=True),
            head=choice["choice_set_revision_id"],
        ),
    )["data"]
    assert reopened["lifecycle_status"] == "reopened"


def test_choice_events_reject_cross_aggregate_revision_and_offer(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, vendor, _, choice_a = _stack(db, choice_key="choice_event_a")
    _, choice_b = _create_choice(
        db, refs, vendor["vendor_id"], "choice_event_b"
    )
    offer_b = _rpc(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice_b, key="option_event_b")),
    )["data"]
    _reset(db)
    with pytest.raises(psycopg.errors.RaiseException) as revision_exc:
        db.execute(
            """insert into biz.ppl_choice_set_events(
                 choice_set_id,choice_set_revision_id,event_type,reason,created_by)
               values (%s,%s,'evaluating','합성 범위 위반',%s)""",
            (
                choice_a["choice_set_id"],
                choice_b["choice_set_revision_id"], OWNER,
            ),
        )
    assert "PPL_SCOPE_MISMATCH" in str(revision_exc.value)
    with pytest.raises(psycopg.errors.RaiseException) as offer_exc:
        db.execute(
            """insert into biz.ppl_choice_set_events(
                 choice_set_id,choice_set_revision_id,event_type,
                 related_offer_revision_id,reason,created_by)
               values (%s,%s,'evaluating',%s,'합성 범위 위반',%s)""",
            (
                choice_a["choice_set_id"],
                choice_a["choice_set_revision_id"],
                offer_b["offer_revision_id"], OWNER,
            ),
        )
    assert "PPL_SCOPE_MISMATCH" in str(offer_exc.value)


def test_terminal_choice_requires_explicit_revision_reopen_and_booked_never_reopens(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, create_body, choice = _stack(db)
    _reset(db)
    db.execute(
        """insert into biz.ppl_choice_set_events(
             choice_set_id,choice_set_revision_id,event_type,reason,created_by)
           values (%s,%s,'declined','합성 종료',%s)""",
        (choice["choice_set_id"], choice["choice_set_revision_id"], OWNER),
    )
    _auth(db, OWNER)
    _assert_ppl_error(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, choice)),
        "PPL_INVALID_TRANSITION",
    )
    reopened = _rpc(
        db, "revise_ppl_choice_set",
        _command(
            _revise_choice_body(create_body, choice, reopen=True),
            head=choice["choice_set_revision_id"],
        ),
    )["data"]
    assert reopened["lifecycle_status"] == "reopened"
    assert _rpc(
        db, "record_ppl_offer_revision",
        _command(_offer_body(refs, reopened)),
    )["data"]["revision_no"] == 1
    _reset(db)
    db.execute(
        """insert into biz.ppl_choice_set_events(
             choice_set_id,choice_set_revision_id,event_type,reason,created_by)
           values (%s,%s,'booked','합성 예약',%s)""",
        (reopened["choice_set_id"], reopened["choice_set_revision_id"], OWNER),
    )
    _auth(db, OWNER)
    booked_revise = _revise_choice_body(create_body, reopened, reopen=True)
    _assert_ppl_error(
        db, "revise_ppl_choice_set",
        _command(booked_revise, head=reopened["choice_set_revision_id"]),
        "PPL_INVALID_TRANSITION",
    )


def test_keep_raw_warnings_have_closed_keys_and_required_sort(db):
    _add_member(db, OWNER)
    _auth(db, OWNER)
    refs, _, _, choice = _stack(db)
    body = _offer_body(refs, choice)
    body["deliverables"] = [
        _deliverable(refs, "z_item", keep_raw=True),
        _deliverable(refs, "a_item", keep_raw=True),
    ]
    warnings = _rpc(
        db, "record_ppl_offer_revision", _command(body)
    )["warnings"]
    assert [warning["field"] for warning in warnings] == [
        "/body/deliverables/0/program",
        "/body/deliverables/1/program",
    ]
    assert all(
        set(warning) == {"code", "field", "message_ko"}
        for warning in warnings
    )
    assert warnings == sorted(
        warnings,
        key=lambda item: (
            item["code"],
            item["field"] is not None,
            item["field"] or "",
            item["message_ko"],
        ),
    )


def test_concurrent_identical_retry_writes_once_and_replays(db):
    _add_member(db, OWNER)
    payload = _command(
        _vendor_body("concurrent_vendor"),
        request_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    )
    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def run_one(_):
        with psycopg.connect(dsn, autocommit=True) as conn:
            _auth(conn, OWNER)
            return _rpc(conn, "create_ppl_vendor", payload)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(run_one, range(2)))
    assert sorted(response["replayed"] for response in responses) == [False, True]
    assert db.execute(
        "select count(*) from biz.vendors where vendor_key='concurrent_vendor'"
    ).fetchone()[0] == 1
    assert db.execute(
        """select count(*) from app.command_receipts
            where operation='create_ppl_vendor'
              and request_id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'"""
    ).fetchone()[0] == 1
```

- [ ] Extend the existing `TABLES` tuple in `db/tests/test_rls_grants.py` with
  the 10 Task-2 domain tables plus the private receipt and reference-clock
  tables so the existing
  `test_rls_enabled_everywhere` structurally pins `relrowsecurity` for every
  new relation:

```python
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
```

- [ ] Append this complete Task-2 ACL regression to
  `db/tests/test_rls_grants.py`:

```python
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
```

- [ ] Run all four red files before migration:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_domain.py \
  db/tests/test_ppl_offer_write_path.py \
  db/tests/test_ppl_offer_api_contract.py \
  db/tests/test_rls_grants.py -q
```

Expected red output contains `relation "biz.vendors" does not exist` and
`function biz.create_ppl_vendor(jsonb) does not exist`. Test syntax/fixture
failures do not count.

## Step 2: Create literal domain DDL

- [ ] Create `20260717000200_ppl_offer_domain.sql` with these exact table
  definitions. Every FK is `ON DELETE RESTRICT`; no business table references
  `auth.users`.

```sql
create function app.ppl_reference_snapshot_lock() returns void
language plpgsql volatile security definer
set search_path=pg_catalog,pg_temp as $$
begin
  -- One repository-owned lock key serializes every participating writer with
  -- first-page snapshot creation. It is fixed, not derived from client input.
  perform pg_catalog.pg_advisory_xact_lock(170717,2);
end $$;

create table app.ppl_reference_clock (
  singleton boolean primary key default true,
  last_at timestamptz not null,
  constraint ppl_reference_clock_singleton_check check (singleton)
);
select app.ppl_reference_snapshot_lock();
lock table biz.channels,biz.products,biz.tv_shows,biz.broadcast_slots
  in share row exclusive mode;
insert into app.ppl_reference_clock(singleton,last_at)
select true,coalesce(max(stamp),'-infinity'::timestamptz)
from (
  select max(created_at) stamp from biz.channels
  union all select max(created_at) from biz.products
  union all select max(created_at) from biz.tv_shows
  union all select max(created_at) from biz.broadcast_slots
) legacy_reference_rows;
alter table app.ppl_reference_clock enable row level security;
revoke all on table app.ppl_reference_clock from public,anon,authenticated;

create function app.ppl_reference_created_at() returns timestamptz
language plpgsql volatile security definer
set search_path=app,pg_catalog,pg_temp as $$
declare
  v_last timestamptz;
  v_now timestamptz;
  v_attempt integer;
  v_updated integer;
begin
  perform app.ppl_reference_snapshot_lock();
  select c.last_at into v_last
    from app.ppl_reference_clock c
   where c.singleton
   for update;
  if not found then
    perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  end if;

  -- Observe a real wall-clock value strictly beyond the persisted watermark.
  -- Do not synthesize a timestamp from watermark arithmetic; fail closed.
  for v_attempt in 1..25 loop
    v_now:=pg_catalog.clock_timestamp();
    if v_now>v_last then
      update app.ppl_reference_clock
         set last_at=v_now
       where singleton;
      get diagnostics v_updated=row_count;
      if v_updated<>1 then
        perform app.raise_ppl_error(
          'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
      return v_now;
    end if;
    if v_attempt<25 then
      perform pg_catalog.pg_sleep(0.002);
    end if;
  end loop;

  perform app.raise_ppl_error(
    'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  return null;
end $$;

revoke execute on function app.ppl_reference_snapshot_lock(),
  app.ppl_reference_created_at() from public,anon,authenticated;

-- Replace the legacy trusted slot loader in full so its first stateful action
-- follows the repository-wide global-before-domain/advisory lock order.
create or replace function biz._record_slot_trusted(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_broadcast_date       date;
  v_channel              bigint;
  v_product              bigint;
  v_commission_model     text;
  v_commission_rate      numeric;
  v_commission_limit     numeric;
  v_target_amount        numeric;
  v_target_qty           numeric;
  v_insert_target_amount numeric;
  v_insert_target_qty    numeric;
  v_source               text;
  v_entered_by           text;
  v_hard_warnings        text[];
  v_notices              text[];
  v_near_duplicate_count bigint;
  v_id                   bigint;
begin
  perform app.ppl_reference_snapshot_lock();
  v_broadcast_date := (p->>'broadcast_date')::date;
  v_channel := biz.resolve_channel(p->>'channel_code');
  v_product := biz.resolve_product(p->>'product_name_ko');
  v_commission_model := p->>'commission_model';
  v_commission_rate := (p->>'commission_rate')::numeric;
  v_target_amount := (p->>'target_amount')::numeric;
  v_target_qty := (p->>'target_qty')::numeric;
  v_source := p->>'source';
  v_entered_by := p->>'entered_by';
  v_hard_warnings := '{}';
  v_notices := '{}';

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

alter table biz.channels alter column created_at
  set default app.ppl_reference_created_at();
alter table biz.products alter column created_at
  set default app.ppl_reference_created_at();
alter table biz.tv_shows alter column created_at
  set default app.ppl_reference_created_at();
alter table biz.broadcast_slots alter column created_at
  set default app.ppl_reference_created_at();

create table biz.vendors (
  id bigint generated always as identity primary key,
  vendor_key text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint vendors_key_check
    check (vendor_key ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint vendors_key_unique unique (vendor_key)
);

create table biz.vendor_revisions (
  id bigint generated always as identity primary key,
  vendor_id bigint not null references biz.vendors(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.vendor_revisions(id) on delete restrict,
  name_ko text not null,
  vendor_type text not null,
  contact_note text,
  active boolean not null,
  source_ref text,
  confirmation_reason text not null,
  revision_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint vendor_revision_no_check check (revision_no > 0),
  constraint vendor_name_check check (
    name_ko=btrim(name_ko) and char_length(name_ko) between 1 and 120),
  constraint vendor_type_check check
    (vendor_type in ('broadcaster','producer','agency','other')),
  constraint vendor_contact_check check
    (contact_note is null or
     (contact_note=btrim(contact_note) and char_length(contact_note) between 1 and 500)),
  constraint vendor_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint vendor_confirmation_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500),
  constraint vendor_revision_reason_check check
    (revision_reason=btrim(revision_reason) and
     char_length(revision_reason) between 1 and 500),
  constraint vendor_revision_unique unique (vendor_id,revision_no),
  constraint vendor_parent_unique unique (supersedes_id)
);
create unique index vendor_one_root_idx
  on biz.vendor_revisions(vendor_id) where supersedes_id is null;

create table biz.ppl_choice_sets (
  id bigint generated always as identity primary key,
  choice_set_key text not null,
  vendor_id bigint not null references biz.vendors(id) on delete restrict,
  product_id bigint not null references biz.products(id) on delete restrict,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint choice_set_key_check
    check (choice_set_key ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint choice_set_key_unique unique (choice_set_key),
  constraint choice_set_vendor_pair unique (id,vendor_id)
);

create table biz.ppl_choice_set_revisions (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null references biz.ppl_choice_sets(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.ppl_choice_set_revisions(id) on delete restrict,
  title text not null,
  objective text not null,
  target_window_start timestamptz not null,
  target_window_end timestamptz not null,
  decision_deadline timestamptz,
  choice_set_budget_amount numeric(18,0),
  downside_limit_amount numeric(18,0),
  experimental_allowed boolean not null,
  target_audience_description text,
  source_ref text,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint choice_revision_no_check check (revision_no > 0),
  constraint choice_title_check check
    (title=btrim(title) and char_length(title) between 1 and 120),
  constraint choice_objective_check check
    (objective in ('direct_sales','brand_awareness','hybrid')),
  constraint choice_window_check check (target_window_end > target_window_start),
  constraint choice_deadline_check check
    (decision_deadline is null or decision_deadline <= target_window_end),
  constraint choice_budget_check check
    (choice_set_budget_amount is null or choice_set_budget_amount >= 0),
  constraint choice_downside_check check
    (downside_limit_amount is null or downside_limit_amount >= 0),
  constraint choice_audience_check check
    (target_audience_description is null or
     (target_audience_description=btrim(target_audience_description) and
      char_length(target_audience_description) between 1 and 1000)),
  constraint choice_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint choice_confirmation_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500),
  constraint choice_revision_unique unique(choice_set_id,revision_no),
  constraint choice_parent_unique unique(supersedes_id)
);
create unique index choice_one_root_idx
  on biz.ppl_choice_set_revisions(choice_set_id) where supersedes_id is null;

create table biz.ppl_choice_set_targets (
  id bigint generated always as identity primary key,
  choice_set_revision_id bigint not null
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  client_ref text not null,
  slot_id bigint references biz.broadcast_slots(id) on delete restrict,
  window_label text,
  weight numeric(9,8),
  primary_target boolean not null,
  commission_model_assumption text,
  source_ref text,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint target_client_ref_check
    check (client_ref ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint target_slot_or_window_check check
    ((slot_id is not null and window_label is null and commission_model_assumption is null) or
     (slot_id is null and window_label is not null)),
  constraint target_window_label_check check
    (window_label is null or
     (window_label=btrim(window_label) and char_length(window_label) between 1 and 120)),
  constraint target_weight_check check (weight is null or (weight > 0 and weight <= 1)),
  constraint target_commission_check check
    (commission_model_assumption is null or commission_model_assumption in
      ('정률','반특','완특','직매입','반반특','정액')),
  constraint target_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint target_confirmation_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500),
  constraint target_client_ref_unique unique(choice_set_revision_id,client_ref)
);
create unique index target_one_primary_idx
  on biz.ppl_choice_set_targets(choice_set_revision_id) where primary_target;

create table biz.ppl_choice_set_events (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null references biz.ppl_choice_sets(id) on delete restrict,
  choice_set_revision_id bigint not null
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  event_type text not null,
  related_offer_revision_id bigint,
  reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint choice_event_type_check check (event_type in
    ('opened','revised','evaluating','negotiating','awaiting_info','declined',
     'booked','expired','cancelled','reopened')),
  constraint choice_event_reason_check check
    (reason=btrim(reason) and char_length(reason) between 1 and 1000)
);
create index choice_events_current_idx
  on biz.ppl_choice_set_events(choice_set_id,created_at desc,id desc);

create table biz.ppl_offer_options (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null,
  vendor_id bigint not null,
  option_key text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint option_choice_vendor_fk foreign key(choice_set_id,vendor_id)
    references biz.ppl_choice_sets(id,vendor_id) on delete restrict,
  constraint option_key_check check
    (option_key ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint option_key_unique unique(choice_set_id,option_key)
);

create table biz.ppl_offer_revisions (
  id bigint generated always as identity primary key,
  option_id bigint not null references biz.ppl_offer_options(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.ppl_offer_revisions(id) on delete restrict,
  quote_expiry date,
  source_quoted_amount numeric(18,0),
  quoted_base_amount numeric(18,0),
  quote_vat_basis text not null,
  quoted_vat_amount numeric(18,0),
  nonrecoverable_vat_amount numeric(18,0),
  agency_fee numeric(18,0),
  production_cost numeric(18,0),
  other_cost numeric(18,0),
  currency text not null,
  state text not null,
  source_document_sha256 text,
  source_ref text,
  revision_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint offer_revision_no_check check (revision_no > 0),
  constraint offer_vat_basis_check check
    (quote_vat_basis in ('included','excluded','not_applicable','unknown')),
  constraint offer_currency_check check (currency='KRW'),
  constraint offer_state_check check
    (state in ('draft','confirmed','withdrawn','expired')),
  constraint offer_money_nonnegative_check check (
    (source_quoted_amount is null or source_quoted_amount >= 0) and
    (quoted_base_amount is null or quoted_base_amount >= 0) and
    (quoted_vat_amount is null or quoted_vat_amount >= 0) and
    (nonrecoverable_vat_amount is null or nonrecoverable_vat_amount >= 0) and
    (agency_fee is null or agency_fee >= 0) and
    (production_cost is null or production_cost >= 0) and
    (other_cost is null or other_cost >= 0)),
  constraint offer_nonrecoverable_vat_check check (
    nonrecoverable_vat_amount is null or quoted_vat_amount is null or
    nonrecoverable_vat_amount <= quoted_vat_amount),
  constraint offer_vat_tuple_check check (
    quote_vat_basis='unknown' or
    (quote_vat_basis='included' and source_quoted_amount is not null and
      quoted_base_amount is not null and quoted_vat_amount is not null and
      nonrecoverable_vat_amount is not null and
      source_quoted_amount=quoted_base_amount+quoted_vat_amount) or
    (quote_vat_basis='excluded' and source_quoted_amount is not null and
      quoted_base_amount is not null and quoted_vat_amount is not null and
      nonrecoverable_vat_amount is not null and
      source_quoted_amount=quoted_base_amount) or
    (quote_vat_basis='not_applicable' and source_quoted_amount is not null and
      quoted_base_amount is not null and quoted_vat_amount=0 and
      nonrecoverable_vat_amount=0 and source_quoted_amount=quoted_base_amount)),
  constraint offer_source_hash_check check
    (source_document_sha256 is null or source_document_sha256 ~ '^[0-9a-f]{64}$'),
  constraint offer_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint offer_revision_reason_check check
    (revision_reason=btrim(revision_reason) and
     char_length(revision_reason) between 1 and 500),
  constraint offer_revision_unique unique(option_id,revision_no),
  constraint offer_parent_unique unique(supersedes_id)
);
create unique index offer_one_root_idx
  on biz.ppl_offer_revisions(option_id) where supersedes_id is null;

create table biz.ppl_offer_deliverables (
  id bigint generated always as identity primary key,
  offer_revision_id bigint not null
    references biz.ppl_offer_revisions(id) on delete restrict,
  client_ref text not null,
  channel_id bigint not null references biz.channels(id) on delete restrict,
  program_id bigint references biz.tv_shows(id) on delete restrict,
  program_resolution text not null,
  program_title_raw text,
  program_resolution_reason text,
  proposed_air_start timestamptz not null,
  proposed_air_end timestamptz not null,
  placement_mode text not null,
  integration_level text not null,
  duration_seconds integer,
  exposure_count integer,
  product_used_by_cast boolean,
  brand_name_spoken boolean,
  close_up_guaranteed boolean,
  category_exclusivity text,
  replay_included boolean,
  ott_included boolean,
  online_clip_included boolean,
  clip_usage_rights text,
  make_good_terms text,
  cancellation_terms text,
  guarantee_text text,
  notes text,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint deliverable_client_ref_check
    check (client_ref ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint deliverable_program_check check (
    (program_resolution='canonical' and program_id is not null and
      program_title_raw is null and program_resolution_reason is null) or
    (program_resolution='keep_raw' and program_id is null and
      program_title_raw is not null and program_resolution_reason is not null and
      program_title_raw=btrim(program_title_raw) and
      char_length(program_title_raw) between 1 and 120 and
      program_resolution_reason=btrim(program_resolution_reason) and
      char_length(program_resolution_reason) between 1 and 500)),
  constraint deliverable_air_check check (proposed_air_end > proposed_air_start),
  constraint deliverable_placement_check check
    (placement_mode in ('studio','prerecorded','live_remote','package','other')),
  constraint deliverable_integration_check check
    (integration_level in ('mention','close_up','demonstration','storyline','other')),
  constraint deliverable_duration_check check
    (duration_seconds is null or duration_seconds between 1 and 86400),
  constraint deliverable_exposure_check check
    (exposure_count is null or exposure_count between 1 and 1000),
  constraint deliverable_optional_text_check check (
    (category_exclusivity is null or
      (category_exclusivity=btrim(category_exclusivity) and
       char_length(category_exclusivity) between 1 and 500)) and
    (clip_usage_rights is null or
      (clip_usage_rights=btrim(clip_usage_rights) and
       char_length(clip_usage_rights) between 1 and 500)) and
    (make_good_terms is null or
      (make_good_terms=btrim(make_good_terms) and
       char_length(make_good_terms) between 1 and 500)) and
    (cancellation_terms is null or
      (cancellation_terms=btrim(cancellation_terms) and
       char_length(cancellation_terms) between 1 and 500)) and
    (guarantee_text is null or
      (guarantee_text=btrim(guarantee_text) and
       char_length(guarantee_text) between 1 and 500)) and
    (notes is null or
      (notes=btrim(notes) and char_length(notes) between 1 and 500))),
  constraint deliverable_client_ref_unique unique(offer_revision_id,client_ref)
);

create table biz.ppl_offer_constraint_facts (
  id bigint generated always as identity primary key,
  offer_revision_id bigint not null
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint_code text not null,
  value text not null,
  scope_type text not null,
  target_id bigint references biz.ppl_choice_set_targets(id) on delete restrict,
  deliverable_id bigint references biz.ppl_offer_deliverables(id) on delete restrict,
  source_ref text,
  confirmation_reason text not null,
  confirmed_by uuid not null,
  confirmed_at timestamptz not null default app.ppl_reference_created_at(),
  constraint offer_constraint_code_check check (constraint_code in
    ('inventory_available','timing_operationally_usable','regulatory_approved',
     'target_audience_fit','price_promotion_compatible','competing_promotion_clear',
     'category_exclusivity_clear','required_deliverables_complete',
     'make_good_refund_adequate','outcome_measurable')),
  constraint offer_constraint_value_check check (value in ('pass','fail','unknown')),
  constraint offer_constraint_scope_check check (
    (scope_type='offer' and target_id is null and deliverable_id is null) or
    (scope_type='target' and target_id is not null and deliverable_id is null) or
    (scope_type='deliverable' and target_id is null and deliverable_id is not null)),
  constraint offer_constraint_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint offer_constraint_reason_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500)
);
create unique index offer_constraint_scope_unique_idx
  on biz.ppl_offer_constraint_facts(
    offer_revision_id,constraint_code,scope_type,
    coalesce(target_id,deliverable_id,0)
  );

alter table biz.ppl_choice_set_events
  add constraint choice_event_offer_revision_fk
  foreign key(related_offer_revision_id)
  references biz.ppl_offer_revisions(id) on delete restrict;

create table app.command_receipts (
  actor uuid not null,
  operation text not null,
  request_id uuid not null,
  hash_contract text not null,
  payload_sha256 text not null,
  success_envelope jsonb not null,
  created_at timestamptz not null default transaction_timestamp(),
  primary key(actor,operation,request_id),
  constraint receipt_operation_check check (operation in
    ('create_ppl_vendor','revise_ppl_vendor','create_ppl_choice_set',
     'revise_ppl_choice_set','record_ppl_offer_revision',
     'record_ppl_manual_scenarios','create_ppl_formula_version',
     'approve_ppl_formula_version','create_ppl_risk_policy',
     'approve_ppl_risk_policy','activate_ppl_policy_pair',
     'record_ppl_initial_format_ruling',
     'seal_ppl_offer_evaluation','record_ppl_owner_decision',
     'approve_ppl_offer_import')),
  constraint receipt_hash_contract_check check (hash_contract='pg-jsonb-text-v1'),
  constraint receipt_payload_hash_check check (payload_sha256 ~ '^[0-9a-f]{64}$'),
  constraint receipt_envelope_check check (
    success_envelope->>'schema_version'='1' and
    success_envelope->>'request_id'=request_id::text and
    success_envelope->'replayed'='false'::jsonb and
    jsonb_typeof(success_envelope->'data')='object' and
    jsonb_typeof(success_envelope->'warnings')='array')
);
alter table app.command_receipts enable row level security;
revoke all on app.command_receipts from public, anon, authenticated;
```

## Step 3: Add exact integrity triggers, heads, RLS, and ACL

- [ ] Append this complete integrity layer to migration 002:

```sql
create function biz.ppl_block_mutation() returns trigger
language plpgsql as $$
begin
  raise exception using errcode='P0001',
    message='PPL_APPEND_ONLY: forbidden: append a new revision instead';
end $$;
revoke execute on function biz.ppl_block_mutation() from public, anon, authenticated;

create function biz.enforce_vendor_revision_chain() returns trigger
language plpgsql as $$
declare p biz.vendor_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no <> 1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.vendor_revisions where id=new.supersedes_id for key share;
    if p.vendor_id <> new.vendor_id or new.revision_no <> p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create function biz.enforce_choice_revision_chain() returns trigger
language plpgsql as $$
declare p biz.ppl_choice_set_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no <> 1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.ppl_choice_set_revisions
     where id=new.supersedes_id for key share;
    if p.choice_set_id <> new.choice_set_id or new.revision_no <> p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create function biz.enforce_offer_revision_chain() returns trigger
language plpgsql as $$
declare p biz.ppl_offer_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no <> 1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.ppl_offer_revisions
     where id=new.supersedes_id for key share;
    if p.option_id <> new.option_id or new.revision_no <> p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create trigger vendor_revision_chain before insert on biz.vendor_revisions
for each row execute function biz.enforce_vendor_revision_chain();
create trigger choice_revision_chain before insert on biz.ppl_choice_set_revisions
for each row execute function biz.enforce_choice_revision_chain();
create trigger offer_revision_chain before insert on biz.ppl_offer_revisions
for each row execute function biz.enforce_offer_revision_chain();

create function biz.enforce_target_set() returns trigger
language plpgsql as $$
declare n integer; weighted integer; total numeric(9,8);
begin
  select count(*),count(weight),coalesce(sum(weight),0)
    into n,weighted,total
    from biz.ppl_choice_set_targets
   where choice_set_revision_id=new.choice_set_revision_id;
  if n > 20 or (weighted not in (0,n)) or (weighted=n and total<>1) then
    raise exception 'PPL_INVALID_TARGET_SET';
  end if;
  return null;
end $$;
create constraint trigger target_set_valid
after insert on biz.ppl_choice_set_targets deferrable initially deferred
for each row execute function biz.enforce_target_set();

create function biz.enforce_constraint_scope_identity() returns trigger
language plpgsql
set search_path=biz,app,pg_catalog,pg_temp as $$
declare target_choice bigint; offer_choice bigint; deliverable_offer bigint;
begin
  select o.choice_set_id into offer_choice
    from biz.ppl_offer_revisions r join biz.ppl_offer_options o on o.id=r.option_id
   where r.id=new.offer_revision_id;
  if new.scope_type='target' then
    select c.choice_set_id into target_choice
      from biz.ppl_choice_set_targets t
      join biz.ppl_choice_set_revisions c on c.id=t.choice_set_revision_id
     where t.id=new.target_id;
    if target_choice is distinct from offer_choice then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','대상이 제안의 선택 묶음에 속하지 않습니다.',
        '/body/constraint_facts/target_id');
    end if;
  elsif new.scope_type='deliverable' then
    select offer_revision_id into deliverable_offer
      from biz.ppl_offer_deliverables where id=new.deliverable_id;
    if deliverable_offer is distinct from new.offer_revision_id then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','제공 항목이 제안 개정에 속하지 않습니다.',
        '/body/constraint_facts/deliverable_client_ref');
    end if;
  end if;
  return new;
end $$;
create trigger offer_constraint_scope_identity
before insert on biz.ppl_offer_constraint_facts
for each row execute function biz.enforce_constraint_scope_identity();

create function biz.enforce_choice_event_scope_identity() returns trigger
language plpgsql
set search_path=biz,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from biz.ppl_choice_set_revisions r
     where r.id=new.choice_set_revision_id
       and r.choice_set_id=new.choice_set_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','선택 개정이 선택 묶음에 속하지 않습니다.',
      '/body/choice_set_revision_id');
  end if;
  if new.related_offer_revision_id is not null and not exists(
    select 1 from biz.ppl_offer_revisions r
    join biz.ppl_offer_options o on o.id=r.option_id
     where r.id=new.related_offer_revision_id
       and o.choice_set_id=new.choice_set_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','관련 제안이 선택 묶음에 속하지 않습니다.',
      '/body/related_offer_revision_id');
  end if;
  return new;
end $$;
create trigger choice_event_scope_identity
before insert on biz.ppl_choice_set_events
for each row execute function biz.enforce_choice_event_scope_identity();

create view biz.vendor_heads with (security_invoker=true) as
select r.* from biz.vendor_revisions r
where not exists (select 1 from biz.vendor_revisions s where s.supersedes_id=r.id);
create view biz.ppl_choice_set_heads with (security_invoker=true) as
select r.* from biz.ppl_choice_set_revisions r
where not exists (select 1 from biz.ppl_choice_set_revisions s where s.supersedes_id=r.id);
create view biz.ppl_offer_heads with (security_invoker=true) as
select r.* from biz.ppl_offer_revisions r
where not exists (select 1 from biz.ppl_offer_revisions s where s.supersedes_id=r.id);

do $$
declare t text;
begin
  foreach t in array array[
    'vendors','vendor_revisions','ppl_choice_sets','ppl_choice_set_revisions',
    'ppl_choice_set_targets','ppl_choice_set_events','ppl_offer_options',
    'ppl_offer_revisions','ppl_offer_deliverables','ppl_offer_constraint_facts'
  ] loop
    execute format('alter table biz.%I enable row level security',t);
    execute format(
      'create policy read_active_member on biz.%I for select to authenticated using (app.is_active_member())',t);
    execute format('grant select on biz.%I to authenticated',t);
    execute format('revoke insert,update,delete,truncate on biz.%I from authenticated,anon,public',t);
    execute format(
      'create trigger %I before update or delete on biz.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on biz.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

do $$
declare t text;
begin
  foreach t in array array[
    'channels','products','tv_shows','broadcast_slots'
  ] loop
    execute format(
      'create trigger %I before update or delete on biz.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on biz.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

create trigger command_receipts_immutable before update or delete on app.command_receipts
for each row execute function biz.ppl_block_mutation();
create trigger command_receipts_no_truncate before truncate on app.command_receipts
for each statement execute function biz.ppl_block_mutation();
grant select on biz.vendor_heads,biz.ppl_choice_set_heads,biz.ppl_offer_heads to authenticated;
revoke all on all functions in schema app from public,anon,authenticated;
revoke all on function biz.enforce_vendor_revision_chain(),
  biz.enforce_choice_revision_chain(),biz.enforce_offer_revision_chain(),
  biz.enforce_target_set(),biz.enforce_constraint_scope_identity(),
  biz.enforce_choice_event_scope_identity()
  from public,anon,authenticated;
```

The `revoke all on all functions in schema app` line also removes Task-1
predicate grants. It keeps both reference snapshot helpers ungranted, so the
migration MUST immediately re-grant only:

```sql
grant execute on function app.is_active_member(),app.is_active_owner()
  to authenticated;
```

## Step 4: Add the complete receipt/validation boundary

- [ ] Start migration 003 with the exact helpers below. They are all definer,
  fixed-path, and ungranted. Public wrappers call `require_active_owner()`
  before any of them. The replacement error raiser adds an internal,
  non-cryptographic PostgreSQL origin discriminator
  (`SCHEMA_NAME`/`CONSTRAINT_NAME`) without changing the frozen four-field
  PostgREST wire. Under the trusted server-SQL/DDL threat boundary, the marker
  plus exact canonical envelope/state checks distinguish intended contract
  raises from ordinary internal failures; it is not a secret or authentication
  mechanism, and trusted PL/pgSQL could reproduce it. Reconstruction strips
  auxiliary diagnostics. An unmarked raw or merely wire-shaped
  `P0001`/`42501` is redacted to canonical `PPL_INTERNAL`. Every public
  sanitizer explicitly includes SQLSTATE `P0004` because PL/pgSQL `OTHERS`
  excludes assertion failures. SQLSTATE `57014` (`QUERY_CANCELED`)
  deliberately propagates so client/server cancellation semantics are not
  converted into an application error; verification must not describe
  `OTHERS` as covering cancellation.

```sql
create or replace function app.raise_ppl_error(
  p_code text, p_message_ko text, p_path text default null,
  p_detail jsonb default null, p_sqlstate text default 'P0001'
) returns void
language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
begin
  raise exception using
    errcode=p_sqlstate,
    message=p_code,
    detail=jsonb_build_object(
      'code',p_code,'detail',p_detail,
      'message_ko',p_message_ko,'path',p_path
    )::text,
    hint='ppl-offer-api-v1',
    schema='app',
    constraint='ppl_contract_error_v1';
end $$;

create function app.ppl_rethrow_or_redact(
  p_sqlstate text,p_message text,p_detail_text text,p_hint text,
  p_schema_name text,p_constraint_name text
) returns void
language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare
  v_detail jsonb;
  v_code text;
  v_valid boolean:=false;
  v_codes constant text[]:=array[
    'PPL_SCHEMA_UNSUPPORTED','PPL_NOT_MEMBER','PPL_NOT_OWNER',
    'PPL_UNKNOWN_FIELD','PPL_FORBIDDEN_FIELD','PPL_INVALID_TYPE',
    'PPL_INVALID_ENUM','PPL_DUPLICATE_KEY','PPL_DIGEST_MISMATCH',
    'PPL_SCOPE_MISMATCH','PPL_INCOMPATIBLE_ACTION','PPL_INVALID_CURSOR',
    'PPL_IDEMPOTENCY_CONFLICT','PPL_STALE_HEAD','PPL_STALE_EVALUATION',
    'PPL_POLICY_INACTIVE','PPL_INVALID_VAT','PPL_INVALID_SCENARIO',
    'PPL_MISSING_INFO','PPL_HARD_CONSTRAINT','PPL_BUDGET_EXCEEDED',
    'PPL_PAYLOAD_LIMIT','PPL_NOT_FOUND','PPL_INVALID_TRANSITION',
    'PPL_IMPORT_NOT_APPROVED','PPL_INTERNAL'
  ];
begin
  begin
    if p_sqlstate in ('P0001','42501') and
       p_hint='ppl-offer-api-v1' and
       p_schema_name='app' and
       p_constraint_name='ppl_contract_error_v1' then
      v_detail:=p_detail_text::jsonb;
      if jsonb_typeof(v_detail)='object' and
         v_detail::text=p_detail_text and
         (select count(*) from jsonb_object_keys(v_detail))=4 and
         v_detail ?& array['code','detail','message_ko','path'] and
         jsonb_typeof(v_detail->'code')='string' and
         jsonb_typeof(v_detail->'message_ko')='string' and
         char_length(v_detail->>'message_ko') between 1 and 500 and
         (v_detail->'detail'='null'::jsonb or
          jsonb_typeof(v_detail->'detail')='object') and
         (v_detail->'path'='null'::jsonb or
          (jsonb_typeof(v_detail->'path')='string' and
           (v_detail->>'path')~'^(/([^/~]|~[01])*)*$')) then
        v_code:=v_detail->>'code';
        v_valid:=v_code=any(v_codes) and p_message=v_code and
          p_sqlstate=case when v_code in ('PPL_NOT_MEMBER','PPL_NOT_OWNER')
                          then '42501' else 'P0001' end and
          (v_code<>'PPL_INTERNAL' or
           (v_detail->'detail'='null'::jsonb and
            v_detail->'path'='null'::jsonb));
      end if;
    end if;
  exception when sqlstate 'P0004' or others then
    v_valid:=false;
  end;
  if not v_valid or v_code='PPL_INTERNAL' then
    raise log using
      message='ppl_offer_public_error_redacted',
      detail=jsonb_build_object(
        'returned_sqlstate',case
          when p_sqlstate~'^[0-9A-Z]{5}$' then p_sqlstate else 'invalid' end,
        'contract_hint',p_hint='ppl-offer-api-v1',
        'private_marker',p_schema_name='app' and
          p_constraint_name='ppl_contract_error_v1',
        'detail_present',p_detail_text is not null
      )::text;
  end if;
  if v_valid then
    perform app.raise_ppl_error(
      v_code,v_detail->>'message_ko',
      case when v_detail->'path'='null'::jsonb
           then null else v_detail->>'path' end,
      case when v_detail->'detail'='null'::jsonb
           then null else v_detail->'detail' end,
      p_sqlstate);
  end if;
  perform app.raise_ppl_error(
    'PPL_INTERNAL','내부 오류가 발생했습니다.',null,null,'P0001');
end $$;

create type app.ppl_command_context as (
  actor uuid, operation text, request_id uuid, expected_head_id bigint,
  payload_sha256 text, replay_response jsonb
);

create function app.ppl_assert_no_forbidden_fields(
  p_value jsonb,p_path text default ''
) returns void language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare k text; child jsonb; child_path text; i bigint;
        forbidden constant text[]:=array[
          'actor','actor_id','user_id','owner_id','created_by','entered_by',
          'approved_by','created_at','entered_at','approved_at','revision_no',
          'payload_sha256','snapshot_sha256','chain_hash','content_sha256',
          'decision_cutoff_at','manual_policy_action','owner_action','booking_id',
          'status','replayed','source','request_hash'
        ];
begin
  if jsonb_typeof(p_value)='object' then
    for k,child in
      select key,value from jsonb_each(p_value) order by key
    loop
      child_path:=p_path||'/'||
        replace(replace(k,'~','~0'),'/','~1');
      if k=any(forbidden) and child_path<>'/body/owner_action' then
        perform app.raise_ppl_error(
          'PPL_FORBIDDEN_FIELD','서버가 관리하는 필드는 입력할 수 없습니다.',
          child_path);
      end if;
      perform app.ppl_assert_no_forbidden_fields(child,child_path);
    end loop;
  elsif jsonb_typeof(p_value)='array' then
    for child,i in
      select value,ordinality
        from jsonb_array_elements(p_value) with ordinality
    loop
      perform app.ppl_assert_no_forbidden_fields(
        child,p_path||'/'||(i-1)::text);
    end loop;
  end if;
end $$;

create function app.ppl_assert_keys(p_value jsonb,p_allowed text[],p_path text)
returns void language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare k text;
begin
  -- Reserved-leaf traversal must precede local unknown-key classification so
  -- a forbidden key buried beneath an otherwise unknown object stays
  -- PPL_FORBIDDEN_FIELD.
  perform app.ppl_assert_no_forbidden_fields(p_value,p_path);
  if jsonb_typeof(p_value) is distinct from 'object' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','객체 형식이 필요합니다.',p_path);
  end if;
  select key into k from jsonb_object_keys(p_value) key
   where not (key=any(p_allowed)) order by key limit 1;
  if k is not null then
    perform app.raise_ppl_error(
      'PPL_UNKNOWN_FIELD','허용되지 않은 필드입니다.',
      p_path||'/'||replace(replace(k,'~','~0'),'/','~1'));
  end if;
  select wanted into k from unnest(p_allowed) wanted
   where not (p_value ? wanted) order by wanted limit 1;
  if k is not null then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','필수 필드가 없습니다.',p_path||'/'||k);
  end if;
end $$;

create function app.ppl_required_text(
  p_value jsonb,p_key text,p_path text,p_pattern text,p_max integer
) returns text language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare
  v text;
  v_boundary_whitespace text[]:=array[
    pg_catalog.chr(9),pg_catalog.chr(10),pg_catalog.chr(11),
    pg_catalog.chr(12),pg_catalog.chr(13),pg_catalog.chr(32),
    pg_catalog.chr(133),pg_catalog.chr(160),pg_catalog.chr(5760),
    pg_catalog.chr(8192),pg_catalog.chr(8193),pg_catalog.chr(8194),
    pg_catalog.chr(8195),pg_catalog.chr(8196),pg_catalog.chr(8197),
    pg_catalog.chr(8198),pg_catalog.chr(8199),pg_catalog.chr(8200),
    pg_catalog.chr(8201),pg_catalog.chr(8202),pg_catalog.chr(8232),
    pg_catalog.chr(8233),pg_catalog.chr(8239),pg_catalog.chr(8287),
    pg_catalog.chr(12288)
  ];
begin
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','문자열 형식이 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=p_value->>p_key;
  if pg_catalog.left(v,1)=any(v_boundary_whitespace) or
     pg_catalog.right(v,1)=any(v_boundary_whitespace) or
     char_length(v)<1 or char_length(v)>p_max or
     (p_pattern is not null and v!~p_pattern) then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','문자열 형식이 올바르지 않습니다.',p_path||'/'||p_key);
  end if;
  return v;
end $$;

create function app.ppl_nullable_text(
  p_value jsonb,p_key text,p_path text,p_pattern text,p_max integer
) returns text language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
begin
  if p_value->p_key='null'::jsonb then return null; end if;
  return app.ppl_required_text(p_value,p_key,p_path,p_pattern,p_max);
end $$;

create function app.ppl_int64(p_value jsonb,p_key text,p_path text,p_nullable boolean)
returns bigint language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare v numeric;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'number' or (p_value->>p_key)!~'^[1-9][0-9]*$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','양의 정수 ID가 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=(p_value->>p_key)::numeric;
  if v>9223372036854775807 then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','ID 범위를 벗어났습니다.',p_path||'/'||p_key);
  end if;
  return v::bigint;
end $$;

create function app.ppl_decimal(
  p_value jsonb,p_key text,p_path text,p_nullable boolean,p_scale integer
) returns numeric language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v numeric;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정규 십진 문자열이 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^-?(0|[1-9][0-9]*)(\.[0-9]+)?$' or s='-0' or
     (position('.' in s)>0 and char_length(split_part(s,'.',2))>p_scale) or
     (p_scale=0 and char_length(ltrim(split_part(s,'.',1),'-'))>18) then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정규 십진 문자열이 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=s::numeric;
  return v;
end $$;

create function app.ppl_boolean(
  p_value jsonb,p_key text,p_path text,p_nullable boolean
) returns boolean language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'boolean' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','불리언 값이 필요합니다.',p_path||'/'||p_key);
  end if;
  return (p_value->>p_key)::boolean;
end $$;

create function app.ppl_integer(
  p_value jsonb,p_key text,p_path text,p_nullable boolean,p_min integer,p_max integer
) returns integer language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v numeric;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'number' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정수가 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^(0|[1-9][0-9]*)$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정수가 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=s::numeric;
  if v<p_min or v>p_max then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정수 범위를 벗어났습니다.',p_path||'/'||p_key);
  end if;
  return v::integer;
end $$;

create function app.ppl_timestamp(
  p_value jsonb,p_key text,p_path text,p_nullable boolean
) returns timestamptz language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v timestamptz;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','UTC 타임스탬프가 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','UTC 타임스탬프가 필요합니다.',p_path||'/'||p_key);
  end if;
  begin v:=s::timestamptz;
  exception when datetime_field_overflow or invalid_datetime_format then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','UTC 타임스탬프가 필요합니다.',p_path||'/'||p_key);
  end;
  return v;
end $$;

create function app.ppl_date(
  p_value jsonb,p_key text,p_path text,p_nullable boolean
) returns date language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v date;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','날짜가 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','날짜가 필요합니다.',p_path||'/'||p_key);
  end if;
  begin v:=s::date;
  exception when datetime_field_overflow or invalid_datetime_format then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','날짜가 필요합니다.',p_path||'/'||p_key);
  end;
  return v;
end $$;

create function app.ppl_begin_command(p_command jsonb,p_operation text)
returns app.ppl_command_context language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare c app.ppl_command_context; stored app.command_receipts%rowtype;
begin
  perform app.ppl_assert_keys(
    p_command,array['schema_version','request_id','expected_head_id','body'],'');
  if jsonb_typeof(p_command->'schema_version') is distinct from 'number' or
     p_command->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error('PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  if jsonb_typeof(p_command->'request_id')<>'string' or
     (p_command->>'request_id')!~'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','소문자 UUID가 필요합니다.','/request_id');
  end if;
  if jsonb_typeof(p_command->'body')<>'object' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','객체 형식이 필요합니다.','/body');
  end if;
  c.actor:=auth.uid(); c.operation:=p_operation;
  c.request_id:=(p_command->>'request_id')::uuid;
  c.expected_head_id:=app.ppl_int64(p_command,'expected_head_id','',true);
  c.payload_sha256:=encode(public.digest(convert_to(p_command::jsonb::text,'UTF8'),'sha256'),'hex');
  perform pg_advisory_xact_lock(hashtextextended(
    c.actor::text||':'||c.operation||':'||c.request_id::text,0));
  select * into stored from app.command_receipts
   where actor=c.actor and operation=c.operation and request_id=c.request_id;
  if found then
    if stored.payload_sha256<>c.payload_sha256 then
      perform app.raise_ppl_error(
        'PPL_IDEMPOTENCY_CONFLICT','같은 요청 ID가 다른 내용에 사용되었습니다.','/request_id');
    end if;
    c.replay_response:=jsonb_set(stored.success_envelope,'{replayed}','true'::jsonb,false);
  end if;
  if c.replay_response is null then
    perform app.ppl_reference_snapshot_lock();
  end if;
  return c;
end $$;

create function app.ppl_finish_command(c app.ppl_command_context,p_data jsonb,p_warnings jsonb)
returns jsonb language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare response jsonb; warning jsonb; sorted_warnings jsonb;
begin
  if jsonb_typeof(p_warnings)<>'array' then
    perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 경고 형식이 올바르지 않습니다.',null);
  end if;
  for warning in select value from jsonb_array_elements(p_warnings)
  loop
    perform app.ppl_assert_keys(
      warning,array['code','field','message_ko'],'/warnings');
    if jsonb_typeof(warning->'code')<>'string' or
       warning->>'code' not in (
         'PPL_WARNING_KEEP_RAW_PROGRAM','PPL_WARNING_MISSING_OPTIONAL_TERM',
         'PPL_WARNING_POLICY_INACTIVE','PPL_WARNING_STALE_DISPLAY_ONLY',
         'PPL_WARNING_UNSUPPORTED_OBJECTIVE') or
       not (
         warning->'field'='null'::jsonb or
         (jsonb_typeof(warning->'field')='string' and
          (warning->>'field')~'^(/([^/~]|~[01])*)*$')
       ) or
       jsonb_typeof(warning->'message_ko')<>'string' or
       char_length(warning->>'message_ko') not between 1 and 500 then
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 경고 형식이 올바르지 않습니다.',null);
    end if;
  end loop;
  select coalesce(
           jsonb_agg(w.value order by
             w.value->>'code',w.value->>'field' nulls first,
             w.value->>'message_ko'),
           '[]'::jsonb)
    into sorted_warnings
    from jsonb_array_elements(p_warnings) as w(value);
  response:=jsonb_build_object(
    'schema_version',1,'request_id',c.request_id::text,'replayed',false,
    'data',p_data,'warnings',sorted_warnings);
  insert into app.command_receipts
    (actor,operation,request_id,hash_contract,payload_sha256,success_envelope)
  values(c.actor,c.operation,c.request_id,'pg-jsonb-text-v1',c.payload_sha256,response);
  return response;
end $$;

revoke all on type app.ppl_command_context from public,anon,authenticated;
revoke execute on function app.ppl_rethrow_or_redact(text,text,text,text,text,text),
  app.ppl_assert_no_forbidden_fields(jsonb,text),
  app.ppl_assert_keys(jsonb,text[],text),
  app.ppl_required_text(jsonb,text,text,text,integer),
  app.ppl_nullable_text(jsonb,text,text,text,integer),
  app.ppl_int64(jsonb,text,text,boolean),
  app.ppl_decimal(jsonb,text,text,boolean,integer),
  app.ppl_boolean(jsonb,text,text,boolean),
  app.ppl_integer(jsonb,text,text,boolean,integer,integer),
  app.ppl_timestamp(jsonb,text,text,boolean),
  app.ppl_date(jsonb,text,text,boolean),
  app.ppl_begin_command(jsonb,text),
  app.ppl_finish_command(app.ppl_command_context,jsonb,jsonb)
  from public,anon,authenticated;
```

- [ ] Add the following three closed validators verbatim. They enforce the
  recursive required-key, scalar, tuple, array-cap, and local-reference rules
  from API §§5.1–5.3 before any domain insert:

```sql
create function app.validate_ppl_vendor_body(p_body jsonb,p_revise boolean)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare allowed text[];
begin
  allowed:=case when p_revise then array[
    'vendor_id','vendor_revision_id','vendor_key','name_ko','vendor_type','contact_note',
    'active','source_ref','confirmation_reason','revision_reason'
  ] else array[
    'vendor_key','name_ko','vendor_type','contact_note','source_ref','confirmation_reason'
  ] end;
  perform app.ppl_assert_keys(p_body,allowed,'/body');
  perform app.ppl_required_text(
    p_body,'vendor_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  if p_revise then
    perform app.ppl_int64(p_body,'vendor_id','/body',false);
    perform app.ppl_int64(p_body,'vendor_revision_id','/body',false);
    if jsonb_typeof(p_body->'active')<>'boolean' then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','불리언 값이 필요합니다.','/body/active');
    end if;
    perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  end if;
  perform app.ppl_required_text(p_body,'name_ko','/body',null,120);
  if jsonb_typeof(p_body->'vendor_type')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','공급자 유형은 문자열이어야 합니다.','/body/vendor_type');
  end if;
  if p_body->>'vendor_type' not in ('broadcaster','producer','agency','other') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','공급자 유형이 올바르지 않습니다.','/body/vendor_type');
  end if;
  perform app.ppl_nullable_text(p_body,'contact_note','/body',null,500);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
end $$;
revoke execute on function app.validate_ppl_vendor_body(jsonb,boolean)
  from public,anon,authenticated;

create function app.validate_ppl_choice_body(p_body jsonb,p_revise boolean)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare allowed text[]; target jsonb; path text; client_ref text;
        slot_id bigint; window_label text; weight numeric; weights integer:=0;
        total numeric:=0; primaries integer:=0; seen text[]:='{}';
        starts_at timestamptz; ends_at timestamptz; deadline timestamptz;
        i bigint;
begin
  allowed:=case when p_revise then array[
    'choice_set_id','choice_set_revision_id','title','objective',
    'target_window_start','target_window_end','decision_deadline',
    'choice_set_budget_amount','downside_limit_amount','experimental_allowed',
    'target_audience_description','source_ref','confirmation_reason','targets',
    'reopen','revision_reason'
  ] else array[
    'choice_set_key','vendor_id','product_id','title','objective',
    'target_window_start','target_window_end','decision_deadline',
    'choice_set_budget_amount','downside_limit_amount','experimental_allowed',
    'target_audience_description','source_ref','confirmation_reason','targets'
  ] end;
  perform app.ppl_assert_keys(p_body,allowed,'/body');
  if p_revise then
    perform app.ppl_int64(p_body,'choice_set_id','/body',false);
    perform app.ppl_int64(p_body,'choice_set_revision_id','/body',false);
    perform app.ppl_boolean(p_body,'reopen','/body',false);
    perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  else
    perform app.ppl_required_text(
      p_body,'choice_set_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_int64(p_body,'vendor_id','/body',false);
    perform app.ppl_int64(p_body,'product_id','/body',false);
  end if;
  perform app.ppl_required_text(p_body,'title','/body',null,120);
  if jsonb_typeof(p_body->'objective')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','목표 유형은 문자열이어야 합니다.','/body/objective');
  end if;
  if p_body->>'objective' not in ('direct_sales','brand_awareness','hybrid') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','목표 유형이 올바르지 않습니다.','/body/objective');
  end if;
  starts_at:=app.ppl_timestamp(p_body,'target_window_start','/body',false);
  ends_at:=app.ppl_timestamp(p_body,'target_window_end','/body',false);
  deadline:=app.ppl_timestamp(p_body,'decision_deadline','/body',true);
  if ends_at<=starts_at or (deadline is not null and deadline>ends_at) then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','시간 범위가 올바르지 않습니다.','/body/target_window_end');
  end if;
  weight:=app.ppl_decimal(p_body,'choice_set_budget_amount','/body',true,0);
  if weight<0 then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body/choice_set_budget_amount'); end if;
  weight:=app.ppl_decimal(p_body,'downside_limit_amount','/body',true,0);
  if weight<0 then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body/downside_limit_amount'); end if;
  perform app.ppl_boolean(p_body,'experimental_allowed','/body',false);
  perform app.ppl_nullable_text(p_body,'target_audience_description','/body',null,1000);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
  if jsonb_typeof(p_body->'targets')<>'array' or
     jsonb_array_length(p_body->'targets') not between 1 and 20 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','대상 수가 허용 범위를 벗어났습니다.','/body/targets');
  end if;
  for target,i in
    select value,ordinality from jsonb_array_elements(p_body->'targets') with ordinality
  loop
    path:='/body/targets/'||(i-1)::text;
    perform app.ppl_assert_keys(target,array[
      'client_ref','slot_id','window_label','weight','primary_target',
      'commission_model_assumption','source_ref','confirmation_reason'],path);
    client_ref:=app.ppl_required_text(
      target,'client_ref',path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if client_ref=any(seen) then perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','대상 참조가 중복되었습니다.',path||'/client_ref'); end if;
    seen:=array_append(seen,client_ref);
    slot_id:=app.ppl_int64(target,'slot_id',path,true);
    window_label:=app.ppl_nullable_text(target,'window_label',path,null,120);
    if (slot_id is null)=(window_label is null) then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','슬롯 또는 기간 중 하나만 필요합니다.',path||'/slot_id'); end if;
    weight:=app.ppl_decimal(target,'weight',path,true,8);
    if weight is not null then
      if weight<=0 or weight>1 then perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','가중치는 0보다 크고 1 이하여야 합니다.',path||'/weight'); end if;
      weights:=weights+1; total:=total+weight;
    end if;
    if app.ppl_boolean(target,'primary_target',path,false) then
      primaries:=primaries+1;
    end if;
    client_ref:=app.ppl_nullable_text(
      target,'commission_model_assumption',path,null,10);
    if (slot_id is not null and client_ref is not null) or
       (client_ref is not null and client_ref not in
         ('정률','반특','완특','직매입','반반특','정액')) then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','수수료 모델 가정이 올바르지 않습니다.',
        path||'/commission_model_assumption');
    end if;
    perform app.ppl_nullable_text(target,'source_ref',path,null,500);
    perform app.ppl_required_text(target,'confirmation_reason',path,null,500);
  end loop;
  if weights not in (0,jsonb_array_length(p_body->'targets')) or
     (weights>0 and total<>1) then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','가중치는 모두 비우거나 합계가 1이어야 합니다.',
    '/body/targets'); end if;
  if primaries>1 then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','대표 대상은 하나 이하여야 합니다.','/body/targets'); end if;
end $$;

create function app.validate_ppl_offer_body(p_body jsonb)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare item jsonb; program jsonb; path text; mode text; basis text;
        source_amount numeric; base_amount numeric; vat numeric; nonrecoverable numeric;
        starts_at timestamptz; ends_at timestamptz; ref text; scope text;
        seen_deliverables text[]:='{}'; seen_constraints text[]:='{}';
        target_id bigint; deliverable_ref text; dedupe text; i bigint;
begin
  perform app.ppl_assert_keys(p_body,array[
    'mode','choice_set_id','option_id','offer_revision_id','option_key',
    'quote_expiry','source_quoted_amount','quoted_base_amount','quote_vat_basis',
    'quoted_vat_amount','nonrecoverable_vat_amount','agency_fee','production_cost',
    'other_cost','currency','state','source_document_sha256','source_ref',
    'revision_reason','deliverables','constraint_facts'],'/body');
  mode:=p_body->>'mode';
  if jsonb_typeof(p_body->'mode')<>'string' then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','기록 모드는 문자열이어야 합니다.','/body/mode'); end if;
  if mode not in ('create','revise') then perform app.raise_ppl_error(
    'PPL_INVALID_ENUM','기록 모드가 올바르지 않습니다.','/body/mode'); end if;
  perform app.ppl_int64(p_body,'choice_set_id','/body',false);
  if mode='create' then
    if p_body->'option_id'<>'null'::jsonb or
       p_body->'offer_revision_id'<>'null'::jsonb then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','새 옵션의 ID는 null이어야 합니다.','/body/option_id'); end if;
  else
    perform app.ppl_int64(p_body,'option_id','/body',false);
    perform app.ppl_int64(p_body,'offer_revision_id','/body',false);
  end if;
  perform app.ppl_required_text(
    p_body,'option_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_date(p_body,'quote_expiry','/body',true);
  source_amount:=app.ppl_decimal(p_body,'source_quoted_amount','/body',true,0);
  base_amount:=app.ppl_decimal(p_body,'quoted_base_amount','/body',true,0);
  vat:=app.ppl_decimal(p_body,'quoted_vat_amount','/body',true,0);
  nonrecoverable:=app.ppl_decimal(
    p_body,'nonrecoverable_vat_amount','/body',true,0);
  if coalesce(source_amount,0)<0 or coalesce(base_amount,0)<0 or
     coalesce(vat,0)<0 or coalesce(nonrecoverable,0)<0 or
     coalesce(app.ppl_decimal(p_body,'agency_fee','/body',true,0),0)<0 or
     coalesce(app.ppl_decimal(p_body,'production_cost','/body',true,0),0)<0 or
     coalesce(app.ppl_decimal(p_body,'other_cost','/body',true,0),0)<0 then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body');
  end if;
  basis:=p_body->>'quote_vat_basis';
  if jsonb_typeof(p_body->'quote_vat_basis')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','VAT 기준은 문자열이어야 합니다.','/body/quote_vat_basis');
  end if;
  if basis not in ('included','excluded','not_applicable','unknown') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','VAT 기준이 올바르지 않습니다.','/body/quote_vat_basis');
  end if;
  if nonrecoverable is not null and vat is not null and nonrecoverable>vat then
    perform app.raise_ppl_error(
      'PPL_INVALID_VAT','회수 불가 VAT가 VAT보다 큽니다.','/body/nonrecoverable_vat_amount');
  end if;
  if basis='included' and (source_amount is null or base_amount is null or
      vat is null or nonrecoverable is null or source_amount<>base_amount+vat) or
     basis='excluded' and (source_amount is null or base_amount is null or
      vat is null or nonrecoverable is null or source_amount<>base_amount) or
     basis='not_applicable' and (source_amount is null or base_amount is null or
      vat is null or nonrecoverable is null or vat<>0 or nonrecoverable<>0 or
      source_amount<>base_amount) then
    perform app.raise_ppl_error(
      'PPL_INVALID_VAT','VAT 금액 구성이 올바르지 않습니다.','/body/quote_vat_basis');
  end if;
  if jsonb_typeof(p_body->'currency')<>'string' then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','통화는 문자열이어야 합니다.','/body/currency'); end if;
  if p_body->>'currency'<>'KRW' then perform app.raise_ppl_error(
    'PPL_INVALID_ENUM','통화는 KRW여야 합니다.','/body/currency'); end if;
  if jsonb_typeof(p_body->'state')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','제안 상태는 문자열이어야 합니다.','/body/state');
  end if;
  if p_body->>'state' not in ('draft','confirmed','withdrawn','expired') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','제안 상태가 올바르지 않습니다.','/body/state');
  end if;
  perform app.ppl_nullable_text(
    p_body,'source_document_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  if jsonb_typeof(p_body->'deliverables')<>'array' or
     jsonb_array_length(p_body->'deliverables') not between 1 and 20 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','제공 항목 수가 허용 범위를 벗어났습니다.','/body/deliverables');
  end if;
  for item,i in select value,ordinality
    from jsonb_array_elements(p_body->'deliverables') with ordinality
  loop
    path:='/body/deliverables/'||(i-1)::text;
    perform app.ppl_assert_keys(item,array[
      'client_ref','channel_id','program','proposed_air_start','proposed_air_end',
      'placement_mode','integration_level','duration_seconds','exposure_count',
      'product_used_by_cast','brand_name_spoken','close_up_guaranteed',
      'category_exclusivity','replay_included','ott_included','online_clip_included',
      'clip_usage_rights','make_good_terms','cancellation_terms','guarantee_text','notes'],path);
    ref:=app.ppl_required_text(item,'client_ref',path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if ref=any(seen_deliverables) then perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','제공 항목 참조가 중복되었습니다.',path||'/client_ref'); end if;
    seen_deliverables:=array_append(seen_deliverables,ref);
    perform app.ppl_int64(item,'channel_id',path,false);
    program:=item->'program';
    perform app.ppl_assert_keys(
      program,array['mode','program_id','raw_title','reason'],path||'/program');
    if jsonb_typeof(program->'mode')<>'string' then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','프로그램 모드는 문자열이어야 합니다.',path||'/program/mode'); end if;
    if program->>'mode'='canonical' then
      perform app.ppl_int64(program,'program_id',path||'/program',false);
      if program->'raw_title'<>'null'::jsonb or program->'reason'<>'null'::jsonb then
        perform app.raise_ppl_error(
          'PPL_INVALID_TYPE','정규 프로그램에는 원문 필드가 없어야 합니다.',path||'/program');
      end if;
    elsif program->>'mode'='keep_raw' then
      if program->'program_id'<>'null'::jsonb then perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','원문 유지에는 프로그램 ID가 없어야 합니다.',path||'/program/program_id'); end if;
      perform app.ppl_required_text(program,'raw_title',path||'/program',null,120);
      perform app.ppl_required_text(program,'reason',path||'/program',null,500);
    else
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','프로그램 해석 모드가 올바르지 않습니다.',path||'/program/mode');
    end if;
    starts_at:=app.ppl_timestamp(item,'proposed_air_start',path,false);
    ends_at:=app.ppl_timestamp(item,'proposed_air_end',path,false);
    if ends_at<=starts_at then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','방영 종료는 시작 뒤여야 합니다.',path||'/proposed_air_end'); end if;
    if jsonb_typeof(item->'placement_mode')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','배치 유형은 문자열이어야 합니다.',path||'/placement_mode');
    end if;
    if item->>'placement_mode' not in ('studio','prerecorded','live_remote','package','other') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','배치 유형이 올바르지 않습니다.',path||'/placement_mode'); end if;
    if jsonb_typeof(item->'integration_level')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','통합 수준은 문자열이어야 합니다.',path||'/integration_level');
    end if;
    if item->>'integration_level' not in ('mention','close_up','demonstration','storyline','other') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','통합 수준이 올바르지 않습니다.',path||'/integration_level'); end if;
    perform app.ppl_integer(item,'duration_seconds',path,true,1,86400);
    perform app.ppl_integer(item,'exposure_count',path,true,1,1000);
    perform app.ppl_boolean(item,'product_used_by_cast',path,true);
    perform app.ppl_boolean(item,'brand_name_spoken',path,true);
    perform app.ppl_boolean(item,'close_up_guaranteed',path,true);
    perform app.ppl_nullable_text(item,'category_exclusivity',path,null,500);
    perform app.ppl_boolean(item,'replay_included',path,true);
    perform app.ppl_boolean(item,'ott_included',path,true);
    perform app.ppl_boolean(item,'online_clip_included',path,true);
    perform app.ppl_nullable_text(item,'clip_usage_rights',path,null,500);
    perform app.ppl_nullable_text(item,'make_good_terms',path,null,500);
    perform app.ppl_nullable_text(item,'cancellation_terms',path,null,500);
    perform app.ppl_nullable_text(item,'guarantee_text',path,null,500);
    perform app.ppl_nullable_text(item,'notes',path,null,500);
  end loop;
  if jsonb_typeof(p_body->'constraint_facts')<>'array' or
     jsonb_array_length(p_body->'constraint_facts') not between 1 and 200 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','제약 사실 수가 허용 범위를 벗어났습니다.','/body/constraint_facts');
  end if;
  for item,i in select value,ordinality
    from jsonb_array_elements(p_body->'constraint_facts') with ordinality
  loop
    path:='/body/constraint_facts/'||(i-1)::text;
    perform app.ppl_assert_keys(item,array[
      'constraint_code','value','scope_type','target_id','deliverable_client_ref',
      'source_ref','confirmation_reason'],path);
    if jsonb_typeof(item->'constraint_code')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','제약 코드는 문자열이어야 합니다.',path||'/constraint_code');
    end if;
    if item->>'constraint_code' not in
      ('inventory_available','timing_operationally_usable','regulatory_approved',
       'target_audience_fit','price_promotion_compatible','competing_promotion_clear',
       'category_exclusivity_clear','required_deliverables_complete',
       'make_good_refund_adequate','outcome_measurable') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','제약 코드가 올바르지 않습니다.',path||'/constraint_code');
    end if;
    if jsonb_typeof(item->'value')<>'string' then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','제약 값은 문자열이어야 합니다.',path||'/value'); end if;
    if item->>'value' not in ('pass','fail','unknown') then perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','제약 값이 올바르지 않습니다.',path||'/value'); end if;
    if jsonb_typeof(item->'scope_type')<>'string' then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','제약 범위는 문자열이어야 합니다.',path||'/scope_type'); end if;
    scope:=item->>'scope_type';
    if scope not in ('offer','target','deliverable') then perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','제약 범위가 올바르지 않습니다.',path||'/scope_type'); end if;
    target_id:=app.ppl_int64(item,'target_id',path,true);
    deliverable_ref:=app.ppl_nullable_text(
      item,'deliverable_client_ref',path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if not ((scope='offer' and target_id is null and deliverable_ref is null) or
            (scope='target' and target_id is not null and deliverable_ref is null) or
            (scope='deliverable' and target_id is null and deliverable_ref is not null)) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','제약 범위 참조가 올바르지 않습니다.',path||'/scope_type');
    end if;
    if deliverable_ref is not null and not (deliverable_ref=any(seen_deliverables)) then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','제공 항목 참조가 현재 제안에 속하지 않습니다.',
        path||'/deliverable_client_ref');
    end if;
    dedupe:=(item->>'constraint_code')||':'||scope||':'||
      coalesce(target_id::text,deliverable_ref,'0');
    if dedupe=any(seen_constraints) then perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','제약 범위가 중복되었습니다.',path); end if;
    seen_constraints:=array_append(seen_constraints,dedupe);
    perform app.ppl_nullable_text(item,'source_ref',path,null,500);
    perform app.ppl_required_text(item,'confirmation_reason',path,null,500);
  end loop;
end $$;

revoke execute on function app.validate_ppl_choice_body(jsonb,boolean),
  app.validate_ppl_offer_body(jsonb) from public,anon,authenticated;
```

## Step 5: Add complete vendor/choice/offer domain helpers

- [ ] Add the vendor helper and wrappers exactly:

```sql
create function biz._record_ppl_vendor_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid,p_create boolean
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_vendor bigint; v_parent bigint; v_revision bigint; v_no integer;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_create then
    if p_expected_head_id is not null then
      perform app.raise_ppl_error('PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id');
    end if;
    insert into biz.vendors(vendor_key,created_by)
    values(p_body->>'vendor_key',p_actor) returning id into v_vendor;
    v_parent:=null; v_no:=1;
  else
    v_vendor:=app.ppl_int64(p_body,'vendor_id','/body',false);
    perform 1 from biz.vendors where id=v_vendor for update;
    if not found then perform app.raise_ppl_error('PPL_NOT_FOUND','공급자를 찾을 수 없습니다.','/body/vendor_id'); end if;
    if (select vendor_key from biz.vendors where id=v_vendor) is distinct from
       p_body->>'vendor_key' then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','공급자 키가 ID와 일치하지 않습니다.','/body/vendor_key');
    end if;
    select id,revision_no into v_parent,v_no from biz.vendor_heads where vendor_id=v_vendor;
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from app.ppl_int64(p_body,'vendor_revision_id','/body',false) then
      perform app.raise_ppl_error(
        'PPL_STALE_HEAD','최신 개정본이 바뀌었습니다.','/expected_head_id',
        jsonb_build_object('actual_head_id',v_parent,'expected_head_id',p_expected_head_id));
    end if;
    v_no:=v_no+1;
  end if;
  insert into biz.vendor_revisions(
    vendor_id,revision_no,supersedes_id,name_ko,vendor_type,contact_note,active,
    source_ref,confirmation_reason,revision_reason,created_by)
  values(
    v_vendor,v_no,v_parent,p_body->>'name_ko',p_body->>'vendor_type',
    p_body->>'contact_note',case when p_create then true else (p_body->>'active')::boolean end,
    p_body->>'source_ref',p_body->>'confirmation_reason',
    case when p_create then p_body->>'confirmation_reason'
         else p_body->>'revision_reason' end,p_actor)
  returning id into v_revision;
  return jsonb_build_object(
    'vendor_id',v_vendor,'vendor_revision_id',v_revision,'revision_no',v_no,
    'vendor_key',(select vendor_key from biz.vendors where id=v_vendor),
    'active',case when p_create then true else (p_body->>'active')::boolean end);
end $$;

create function biz.create_ppl_vendor(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'create_ppl_vendor');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_vendor_body(p_command->'body',false);
    data:=biz._record_ppl_vendor_revision(p_command->'body',c.expected_head_id,c.actor,true);
    return app.ppl_finish_command(c,data,'[]'::jsonb);
  exception when unique_violation then
    get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
    if failed_constraint='vendors_key_unique' then
      perform app.raise_ppl_error(
        'PPL_DUPLICATE_KEY','공급자 키가 이미 존재합니다.','/body/vendor_key');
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

create function biz.revise_ppl_vendor(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'revise_ppl_vendor');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_ppl_vendor_body(p_command->'body',true);
  data:=biz._record_ppl_vendor_revision(p_command->'body',c.expected_head_id,c.actor,false);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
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

- [ ] Add `_record_ppl_choice_set_revision(p_body jsonb,
  p_expected_head_id bigint,p_actor uuid,p_create boolean) returns jsonb` with
  this complete algorithm expressed as SQL statements, not application prose:

```sql
create function biz._record_ppl_choice_set_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid,p_create boolean
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_set bigint; v_parent bigint; v_revision bigint; v_no integer;
        v_status text; target jsonb; target_ids jsonb; n integer;
begin
  perform app.ppl_reference_snapshot_lock();
  if jsonb_array_length(p_body->'targets') not between 1 and 20 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','대상 수가 허용 범위를 벗어났습니다.','/body/targets');
  end if;
  if p_create then
    if p_expected_head_id is not null then perform app.raise_ppl_error('PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id'); end if;
    insert into biz.ppl_choice_sets(choice_set_key,vendor_id,product_id,created_by)
    values(p_body->>'choice_set_key',app.ppl_int64(p_body,'vendor_id','/body',false),
           app.ppl_int64(p_body,'product_id','/body',false),p_actor)
    returning id into v_set;
    v_parent:=null; v_no:=1; v_status:='opened';
  else
    v_set:=app.ppl_int64(p_body,'choice_set_id','/body',false);
    perform 1 from biz.ppl_choice_sets where id=v_set for update;
    if not found then perform app.raise_ppl_error('PPL_NOT_FOUND','선택 묶음을 찾을 수 없습니다.','/body/choice_set_id'); end if;
    select id,revision_no into v_parent,v_no from biz.ppl_choice_set_heads where choice_set_id=v_set;
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from app.ppl_int64(p_body,'choice_set_revision_id','/body',false) then
      perform app.raise_ppl_error('PPL_STALE_HEAD','최신 개정본이 바뀌었습니다.','/expected_head_id',jsonb_build_object('actual_head_id',v_parent,'expected_head_id',p_expected_head_id));
    end if;
    select event_type into v_status from biz.ppl_choice_set_events
     where choice_set_id=v_set order by created_at desc,id desc limit 1;
    if v_status='booked' then
      perform app.raise_ppl_error('PPL_INVALID_TRANSITION','예약된 묶음은 재개할 수 없습니다.','/body/reopen');
    elsif v_status in ('declined','expired','cancelled') and
          coalesce((p_body->>'reopen')::boolean,false)=false then
      perform app.raise_ppl_error('PPL_INVALID_TRANSITION','명시적 재개가 필요합니다.','/body/reopen');
    elsif v_status not in ('declined','expired','cancelled') and
          coalesce((p_body->>'reopen')::boolean,false)=true then
      perform app.raise_ppl_error('PPL_INVALID_TRANSITION','종료된 묶음만 명시적으로 재개할 수 있습니다.','/body/reopen');
    end if;
    v_no:=v_no+1;
    v_status:=case when coalesce((p_body->>'reopen')::boolean,false) then 'reopened' else 'revised' end;
  end if;
  insert into biz.ppl_choice_set_revisions(
    choice_set_id,revision_no,supersedes_id,title,objective,target_window_start,
    target_window_end,decision_deadline,choice_set_budget_amount,
    downside_limit_amount,experimental_allowed,target_audience_description,
    source_ref,confirmation_reason,created_by)
  values(v_set,v_no,v_parent,p_body->>'title',p_body->>'objective',
    (p_body->>'target_window_start')::timestamptz,(p_body->>'target_window_end')::timestamptz,
    (p_body->>'decision_deadline')::timestamptz,
    app.ppl_decimal(p_body,'choice_set_budget_amount','/body',true,0),
    app.ppl_decimal(p_body,'downside_limit_amount','/body',true,0),
    (p_body->>'experimental_allowed')::boolean,p_body->>'target_audience_description',
    p_body->>'source_ref',p_body->>'confirmation_reason',p_actor)
  returning id into v_revision;
  for target in select value from jsonb_array_elements(p_body->'targets') loop
    perform app.ppl_assert_keys(target,array[
      'client_ref','slot_id','window_label','weight','primary_target',
      'commission_model_assumption','source_ref','confirmation_reason'],'/body/targets');
    insert into biz.ppl_choice_set_targets(
      choice_set_revision_id,client_ref,slot_id,window_label,weight,primary_target,
      commission_model_assumption,source_ref,confirmation_reason,created_by)
    values(v_revision,target->>'client_ref',app.ppl_int64(target,'slot_id','/body/targets',true),
      target->>'window_label',app.ppl_decimal(target,'weight','/body/targets',true,8),
      (target->>'primary_target')::boolean,target->>'commission_model_assumption',
      target->>'source_ref',target->>'confirmation_reason',p_actor);
  end loop;
  insert into biz.ppl_choice_set_events(
    choice_set_id,choice_set_revision_id,event_type,reason,created_by)
  values(v_set,v_revision,v_status,
    coalesce(p_body->>'revision_reason',p_body->>'confirmation_reason'),p_actor);
  select jsonb_agg(jsonb_build_object('client_ref',client_ref,'target_id',id)
                   order by client_ref) into target_ids
    from biz.ppl_choice_set_targets where choice_set_revision_id=v_revision;
  return jsonb_build_object('choice_set_id',v_set,'choice_set_revision_id',v_revision,
    'revision_no',v_no,'lifecycle_status',v_status,'target_ids',target_ids);
end $$;

create function biz.create_ppl_choice_set(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'create_ppl_choice_set');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_choice_body(p_command->'body',false);
    data:=biz._record_ppl_choice_set_revision(
      p_command->'body',c.expected_head_id,c.actor,true);
    return app.ppl_finish_command(c,data,'[]'::jsonb);
  exception
    when unique_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in ('choice_set_key_unique','target_client_ref_unique') then
        perform app.raise_ppl_error(
          'PPL_DUPLICATE_KEY','선택 묶음 키 또는 대상이 중복되었습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when foreign_key_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in (
        'ppl_choice_sets_vendor_id_fkey','ppl_choice_sets_product_id_fkey',
        'ppl_choice_set_targets_slot_id_fkey') then
        perform app.raise_ppl_error(
          'PPL_NOT_FOUND','연결된 공급자, 상품 또는 슬롯을 찾을 수 없습니다.','/body');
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

create function biz.revise_ppl_choice_set(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'revise_ppl_choice_set');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_choice_body(p_command->'body',true);
    data:=biz._record_ppl_choice_set_revision(
      p_command->'body',c.expected_head_id,c.actor,false);
    return app.ppl_finish_command(c,data,'[]'::jsonb);
  exception
    when unique_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint='target_client_ref_unique' then
        perform app.raise_ppl_error(
          'PPL_DUPLICATE_KEY','대상 참조가 중복되었습니다.','/body/targets');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when foreign_key_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint='ppl_choice_set_targets_slot_id_fkey' then
        perform app.raise_ppl_error(
          'PPL_NOT_FOUND','연결된 슬롯을 찾을 수 없습니다.','/body/targets');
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
```

- [ ] Add the offer helper and public wrapper verbatim. This is structural
  recording only: it contains no formula, action, probability, or risk logic.

```sql
create function biz._record_ppl_offer_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_choice bigint; v_choice_revision bigint; v_vendor bigint;
        v_option bigint; v_parent bigint; v_revision bigint; v_no integer;
        v_mode text; v_option_key text; v_lifecycle text;
        deliverable jsonb; constraint_fact jsonb;
        program jsonb; deliverable_id bigint; target_id bigint; resolved_id bigint;
        deliverable_map jsonb:='{}'::jsonb; deliverable_ids jsonb;
        constraint_ids jsonb; warnings jsonb:='[]'::jsonb;
        deliverable_ordinality bigint; option_count integer;
begin
  perform app.ppl_reference_snapshot_lock();
  v_mode:=p_body->>'mode';
  v_choice:=app.ppl_int64(p_body,'choice_set_id','/body',false);
  v_option_key:=p_body->>'option_key';

  select vendor_id into v_vendor from biz.ppl_choice_sets
   where id=v_choice for update;
  if not found then perform app.raise_ppl_error(
    'PPL_NOT_FOUND','선택 묶음을 찾을 수 없습니다.','/body/choice_set_id'); end if;
  select id into v_choice_revision from biz.ppl_choice_set_heads
   where choice_set_id=v_choice;
  if v_choice_revision is null then perform app.raise_ppl_error(
    'PPL_NOT_FOUND','선택 묶음 최신 개정본을 찾을 수 없습니다.','/body/choice_set_id'); end if;
  select event_type into v_lifecycle
    from biz.ppl_choice_set_events
   where choice_set_id=v_choice
   order by created_at desc,id desc limit 1;
  if v_lifecycle='booked' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TRANSITION','예약된 묶음에는 제안을 추가하거나 개정할 수 없습니다.',
      '/body/choice_set_id');
  elsif v_lifecycle in ('declined','expired','cancelled') then
    perform app.raise_ppl_error(
      'PPL_INVALID_TRANSITION',
      '종료된 묶음은 revise_ppl_choice_set의 reopen=true 개정으로 먼저 재개해야 합니다.',
      '/body/choice_set_id');
  end if;

  if v_mode='create' then
    if p_expected_head_id is not null then perform app.raise_ppl_error(
      'PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id'); end if;
    select count(*) into option_count from biz.ppl_offer_options
     where choice_set_id=v_choice;
    if option_count>=50 then
      perform app.raise_ppl_error(
        'PPL_PAYLOAD_LIMIT','허용된 항목 수를 초과했습니다.',
        '/body/option_key',
        jsonb_build_object('actual',option_count+1,'limit',50));
    end if;
    insert into biz.ppl_offer_options(
      choice_set_id,vendor_id,option_key,created_by)
    values(v_choice,v_vendor,v_option_key,p_actor)
    returning id into v_option;
    v_parent:=null; v_no:=1;
  else
    v_option:=app.ppl_int64(p_body,'option_id','/body',false);
    perform 1 from biz.ppl_offer_options
     where id=v_option and choice_set_id=v_choice and vendor_id=v_vendor
       and option_key=v_option_key for update;
    if not found then perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','선택 묶음에 연결된 옵션이 아닙니다.','/body/option_id'); end if;
    select id,revision_no into v_parent,v_no from biz.ppl_offer_heads
     where option_id=v_option;
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from
         app.ppl_int64(p_body,'offer_revision_id','/body',false) then
      perform app.raise_ppl_error(
        'PPL_STALE_HEAD','최신 제안 개정본이 바뀌었습니다.','/expected_head_id',
        jsonb_build_object(
          'actual_head_id',v_parent,'expected_head_id',p_expected_head_id));
    end if;
    v_no:=v_no+1;
  end if;

  insert into biz.ppl_offer_revisions(
    option_id,revision_no,supersedes_id,quote_expiry,source_quoted_amount,
    quoted_base_amount,quote_vat_basis,quoted_vat_amount,
    nonrecoverable_vat_amount,agency_fee,production_cost,other_cost,currency,
    state,source_document_sha256,source_ref,revision_reason,created_by)
  values(
    v_option,v_no,v_parent,app.ppl_date(p_body,'quote_expiry','/body',true),
    app.ppl_decimal(p_body,'source_quoted_amount','/body',true,0),
    app.ppl_decimal(p_body,'quoted_base_amount','/body',true,0),
    p_body->>'quote_vat_basis',
    app.ppl_decimal(p_body,'quoted_vat_amount','/body',true,0),
    app.ppl_decimal(p_body,'nonrecoverable_vat_amount','/body',true,0),
    app.ppl_decimal(p_body,'agency_fee','/body',true,0),
    app.ppl_decimal(p_body,'production_cost','/body',true,0),
    app.ppl_decimal(p_body,'other_cost','/body',true,0),
    p_body->>'currency',p_body->>'state',p_body->>'source_document_sha256',
    p_body->>'source_ref',p_body->>'revision_reason',p_actor)
  returning id into v_revision;

  for deliverable,deliverable_ordinality in
    select value,ordinality
      from jsonb_array_elements(p_body->'deliverables') with ordinality
  loop
    program:=deliverable->'program';
    insert into biz.ppl_offer_deliverables(
      offer_revision_id,client_ref,channel_id,program_id,program_resolution,
      program_title_raw,program_resolution_reason,proposed_air_start,
      proposed_air_end,placement_mode,integration_level,duration_seconds,
      exposure_count,product_used_by_cast,brand_name_spoken,close_up_guaranteed,
      category_exclusivity,replay_included,ott_included,online_clip_included,
      clip_usage_rights,make_good_terms,cancellation_terms,guarantee_text,notes,
      created_by)
    values(
      v_revision,deliverable->>'client_ref',
      app.ppl_int64(deliverable,'channel_id','/body/deliverables',false),
      app.ppl_int64(program,'program_id','/body/deliverables/program',true),
      program->>'mode',program->>'raw_title',program->>'reason',
      app.ppl_timestamp(
        deliverable,'proposed_air_start','/body/deliverables',false),
      app.ppl_timestamp(
        deliverable,'proposed_air_end','/body/deliverables',false),
      deliverable->>'placement_mode',deliverable->>'integration_level',
      app.ppl_integer(
        deliverable,'duration_seconds','/body/deliverables',true,1,86400),
      app.ppl_integer(
        deliverable,'exposure_count','/body/deliverables',true,1,1000),
      app.ppl_boolean(
        deliverable,'product_used_by_cast','/body/deliverables',true),
      app.ppl_boolean(deliverable,'brand_name_spoken','/body/deliverables',true),
      app.ppl_boolean(
        deliverable,'close_up_guaranteed','/body/deliverables',true),
      deliverable->>'category_exclusivity',
      app.ppl_boolean(deliverable,'replay_included','/body/deliverables',true),
      app.ppl_boolean(deliverable,'ott_included','/body/deliverables',true),
      app.ppl_boolean(
        deliverable,'online_clip_included','/body/deliverables',true),
      deliverable->>'clip_usage_rights',deliverable->>'make_good_terms',
      deliverable->>'cancellation_terms',deliverable->>'guarantee_text',
      deliverable->>'notes',p_actor)
    returning id into deliverable_id;
    deliverable_map:=deliverable_map||
      jsonb_build_object(deliverable->>'client_ref',deliverable_id);
    if program->>'mode'='keep_raw' then
      warnings:=warnings||jsonb_build_array(jsonb_build_object(
        'code','PPL_WARNING_KEEP_RAW_PROGRAM',
        'field','/body/deliverables/'||(deliverable_ordinality-1)::text||'/program',
        'message_ko','프로그램 원문을 유지했습니다.'));
    end if;
  end loop;

  for constraint_fact in
    select value from jsonb_array_elements(p_body->'constraint_facts')
  loop
    target_id:=null; deliverable_id:=null;
    if constraint_fact->>'scope_type'='target' then
      target_id:=app.ppl_int64(
        constraint_fact,'target_id','/body/constraint_facts',false);
      perform 1 from biz.ppl_choice_set_targets
       where id=target_id and choice_set_revision_id=v_choice_revision;
      if not found then perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','현재 선택 묶음의 대상이 아닙니다.',
        '/body/constraint_facts/target_id'); end if;
    elsif constraint_fact->>'scope_type'='deliverable' then
      resolved_id:=(deliverable_map->>
        (constraint_fact->>'deliverable_client_ref'))::bigint;
      if resolved_id is null then perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','현재 제안의 제공 항목이 아닙니다.',
        '/body/constraint_facts/deliverable_client_ref'); end if;
      deliverable_id:=resolved_id;
    end if;
    insert into biz.ppl_offer_constraint_facts(
      offer_revision_id,constraint_code,value,scope_type,target_id,deliverable_id,
      source_ref,confirmation_reason,confirmed_by)
    values(
      v_revision,constraint_fact->>'constraint_code',constraint_fact->>'value',
      constraint_fact->>'scope_type',target_id,deliverable_id,
      constraint_fact->>'source_ref',constraint_fact->>'confirmation_reason',p_actor);
  end loop;

  select coalesce(jsonb_agg(jsonb_build_object(
      'client_ref',client_ref,'deliverable_id',id) order by client_ref),'[]'::jsonb)
    into deliverable_ids from biz.ppl_offer_deliverables
   where offer_revision_id=v_revision;
  select coalesce(jsonb_agg(id order by id),'[]'::jsonb)
    into constraint_ids from biz.ppl_offer_constraint_facts
   where offer_revision_id=v_revision;
  select coalesce(
           jsonb_agg(w.value order by
             w.value->>'code',w.value->>'field' nulls first,
             w.value->>'message_ko'),
           '[]'::jsonb)
    into warnings
    from jsonb_array_elements(warnings) as w(value);
  return jsonb_build_object(
    'data',jsonb_build_object(
      'choice_set_id',v_choice,'option_id',v_option,
      'offer_revision_id',v_revision,'revision_no',v_no,
      'state',p_body->>'state','deliverable_ids',deliverable_ids,
      'constraint_fact_ids',constraint_ids),
    'warnings',warnings);
end $$;

create function biz.record_ppl_offer_revision(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; result jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'record_ppl_offer_revision');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_offer_body(p_command->'body');
    if (p_command->'body'->>'mode')='create' and
       c.expected_head_id is not null then perform app.raise_ppl_error(
      'PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id');
    elsif (p_command->'body'->>'mode')='revise' and
          c.expected_head_id is distinct from
            app.ppl_int64(p_command->'body','offer_revision_id','/body',false) then
      perform app.raise_ppl_error(
        'PPL_STALE_HEAD','요청 본문과 최신 ID가 다릅니다.','/expected_head_id');
    end if;
    result:=biz._record_ppl_offer_revision(
      p_command->'body',c.expected_head_id,c.actor);
    return app.ppl_finish_command(c,result->'data',result->'warnings');
  exception
    when unique_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in (
        'option_key_unique','deliverable_client_ref_unique',
        'offer_constraint_scope_unique_idx') then
        perform app.raise_ppl_error(
          'PPL_DUPLICATE_KEY','옵션 또는 범위 참조가 중복되었습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when foreign_key_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in (
        'option_choice_vendor_fk','ppl_offer_deliverables_channel_id_fkey',
        'ppl_offer_deliverables_program_id_fkey') then
        perform app.raise_ppl_error(
          'PPL_NOT_FOUND','연결된 선택 묶음, 채널 또는 프로그램을 찾을 수 없습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when check_violation then perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 무결성 검증에 실패했습니다.',null);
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

revoke execute on function biz._record_ppl_vendor_revision(jsonb,bigint,uuid,boolean),
  biz._record_ppl_choice_set_revision(jsonb,bigint,uuid,boolean),
  biz._record_ppl_offer_revision(jsonb,bigint,uuid)
  from public,anon,authenticated;
revoke execute on function biz.create_ppl_vendor(jsonb),biz.revise_ppl_vendor(jsonb),
  biz.create_ppl_choice_set(jsonb),biz.revise_ppl_choice_set(jsonb),
  biz.record_ppl_offer_revision(jsonb) from public,anon;
grant execute on function biz.create_ppl_vendor(jsonb),biz.revise_ppl_vendor(jsonb),
  biz.create_ppl_choice_set(jsonb),biz.revise_ppl_choice_set(jsonb),
  biz.record_ppl_offer_revision(jsonb) to authenticated;
```

## Step 6: Add actor-scoped recovery and bounded references

- [ ] Implement `get_ppl_command_result` with this complete body:

```sql
create function biz.get_ppl_command_result(p_request jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_actor uuid; op text; rid uuid; stored jsonb;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array['schema_version','operation','request_id'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error('PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  v_actor:=auth.uid();
  if jsonb_typeof(p_request->'operation')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','작업 코드 문자열이 필요합니다.','/operation');
  end if;
  op:=p_request->>'operation';
  if op not in ('create_ppl_vendor','revise_ppl_vendor','create_ppl_choice_set',
    'revise_ppl_choice_set','record_ppl_offer_revision','record_ppl_manual_scenarios',
    'create_ppl_formula_version','approve_ppl_formula_version','create_ppl_risk_policy',
    'approve_ppl_risk_policy','activate_ppl_policy_pair',
    'record_ppl_initial_format_ruling','seal_ppl_offer_evaluation',
    'record_ppl_owner_decision','approve_ppl_offer_import') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','작업 코드가 올바르지 않습니다.','/operation');
  end if;
  if jsonb_typeof(p_request->'request_id')<>'string' or
     (p_request->>'request_id')!~'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','소문자 UUID가 필요합니다.','/request_id');
  end if;
  rid:=(p_request->>'request_id')::uuid;
  perform pg_advisory_xact_lock(hashtextextended(v_actor::text||':'||op||':'||rid::text,0));
  select jsonb_set(success_envelope,'{replayed}','true'::jsonb,false) into stored
    from app.command_receipts where app.command_receipts.actor=v_actor
      and operation=op and request_id=rid;
  return jsonb_build_object('schema_version',1,'data',
    case when stored is null then jsonb_build_object('state','confirmed_absent','response',null)
         else jsonb_build_object('state','applied','response',stored) end,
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
revoke execute on function biz.get_ppl_command_result(jsonb) from public,anon;
grant execute on function biz.get_ppl_command_result(jsonb) to authenticated;
```

- [ ] Add this complete reference function. It has five static CASE branches,
  uses each row's immutable creation timestamp for snapshot/keyset pagination,
  fetches `limit + 1`, and maps every prefix/base64/UTF-8/JSON/digest/body/
  surface/filter/future/sort/canonical-re-encoding failure to
  `PPL_INVALID_CURSOR`. After authentication and full request validation, a
  first page calls `app.ppl_reference_created_at()`, which takes the global
  lock, advances the persistent wall-clock watermark, and returns the observed
  timestamp; a later page takes no global lock and applies the frozen
  API §3 future check against that page transaction's
  `transaction_timestamp()`. The legacy
  broadcast date/time conversion to `Asia/Seoul` is reference-display encoding
  only; it does not settle Gate C's budget timezone.

```sql
create function biz.list_ppl_reference_data(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare
  v_kind text; v_filters jsonb; v_query text; v_channel_id bigint;
  v_limit integer; v_after text; v_surface text; v_filter_sha256 text;
  v_snapshot_at timestamptz; v_last_created_at timestamptz; v_last_id bigint;
  v_parts text[]; v_cursor_text text; v_cursor jsonb; v_cursor_count integer;
  v_padding integer; v_rows jsonb; v_items jsonb; v_last jsonb;
  v_cursor_body jsonb; v_cursor_body_text text; v_next_cursor text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','kind','filters','limit','after'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.',
      '/schema_version');
  end if;
  if jsonb_typeof(p_request->'kind')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','참조 종류 문자열이 필요합니다.','/kind');
  end if;
  v_kind:=p_request->>'kind';
  if v_kind not in ('product','eligible_slot','vendor','channel','tv_show') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','참조 종류가 올바르지 않습니다.','/kind');
  end if;
  v_filters:=p_request->'filters';
  perform app.ppl_assert_keys(v_filters,array['query','channel_id'],'/filters');
  v_query:=app.ppl_nullable_text(v_filters,'query','/filters',null,100);
  v_channel_id:=app.ppl_int64(v_filters,'channel_id','/filters',true);
  if v_channel_id is not null and v_kind not in ('eligible_slot','tv_show') then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','이 참조 종류에는 채널 필터를 사용할 수 없습니다.',
      '/filters/channel_id');
  end if;
  v_limit:=app.ppl_integer(p_request,'limit','',false,1,50);
  if p_request->'after'='null'::jsonb then
    v_after:=null;
  elsif jsonb_typeof(p_request->'after')='string' then
    v_after:=p_request->>'after';
  else
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','커서는 문자열 또는 null이어야 합니다.','/after');
  end if;

  v_surface:='list_ppl_reference_data:'||v_kind;
  v_filter_sha256:=encode(
    public.digest(convert_to(v_filters::text,'UTF8'),'sha256'),'hex');

  if v_after is null then
    v_snapshot_at:=app.ppl_reference_created_at();
    v_last_created_at:=null;
    v_last_id:=null;
  else
    begin
      v_parts:=string_to_array(v_after,'.');
      if cardinality(v_parts)<>3 or v_parts[1]<>'ppl1' or
         v_parts[2] !~ '^[A-Za-z0-9_-]+$' or
         char_length(v_parts[2])%4=1 or
         v_parts[3] !~ '^[0-9a-f]{64}$' then
        raise exception 'invalid cursor framing';
      end if;
      v_padding:=(4-(char_length(v_parts[2])%4))%4;
      v_cursor_text:=convert_from(
        decode(
          translate(v_parts[2],'-_','+/')||repeat('=',v_padding),
          'base64'),
        'UTF8');
      if rtrim(translate(
           replace(encode(convert_to(v_cursor_text,'UTF8'),'base64'),E'\n',''),
           '+/','-_'),'=')<>v_parts[2] then
        raise exception 'noncanonical base64url cursor';
      end if;
      if encode(
           public.digest(convert_to(v_cursor_text,'UTF8'),'sha256'),'hex'
         )<>v_parts[3] then
        raise exception 'invalid cursor digest';
      end if;
      v_cursor:=v_cursor_text::jsonb;
      if v_cursor::text<>v_cursor_text or jsonb_typeof(v_cursor)<>'object' then
        raise exception 'noncanonical cursor body';
      end if;
      select count(*) into v_cursor_count from jsonb_object_keys(v_cursor);
      if v_cursor_count<>6 or not (
        v_cursor ?& array[
          'filter_sha256','last_created_at','last_id',
          'snapshot_at','surface','v'
        ]) then
        raise exception 'invalid cursor keys';
      end if;
      if v_cursor->'v'<>'1'::jsonb or
         jsonb_typeof(v_cursor->'filter_sha256')<>'string' or
         (v_cursor->>'filter_sha256')!~'^[0-9a-f]{64}$' or
         jsonb_typeof(v_cursor->'surface')<>'string' or
         v_cursor->>'surface'<>v_surface or
         v_cursor->>'filter_sha256'<>v_filter_sha256 then
        raise exception 'invalid cursor binding';
      end if;
      v_snapshot_at:=app.ppl_timestamp(
        v_cursor,'snapshot_at','/after',false);
      v_last_created_at:=app.ppl_timestamp(
        v_cursor,'last_created_at','/after',false);
      v_last_id:=app.ppl_int64(v_cursor,'last_id','/after',false);
      if v_snapshot_at>transaction_timestamp() or
         v_last_created_at>v_snapshot_at then
        raise exception 'invalid cursor timestamp';
      end if;
    exception when others then
      perform app.raise_ppl_error(
        'PPL_INVALID_CURSOR','커서가 올바르지 않습니다.','/after');
    end;
  end if;

  case v_kind
  when 'product' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select p.id,p.created_at as sort_created_at,
               jsonb_build_object(
                 'id',p.id,'revision_id',null,'key',null,
                 'label_ko',left(btrim(p.name_ko),120),
                 'channel_id',null,'product_id',null,'slot_at',null,
                 'commission_model',null) as item
          from biz.products p
         where p.created_at<=v_snapshot_at
           and char_length(btrim(p.name_ko)) between 1 and 120
           and (v_query is null or
                strpos(lower(p.name_ko),lower(v_query))>0)
           and (v_last_created_at is null or
                (p.created_at,p.id)<(v_last_created_at,v_last_id))
         order by p.created_at desc,p.id desc
         limit v_limit+1
      ) q;
  when 'channel' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select c.id,c.created_at as sort_created_at,
               jsonb_build_object(
                 'id',c.id,'revision_id',null,'key',c.code,
                 'label_ko',left(btrim(c.name_ko),120),
                 'channel_id',null,'product_id',null,'slot_at',null,
                 'commission_model',null) as item
          from biz.channels c
         where c.created_at<=v_snapshot_at
           and char_length(btrim(c.name_ko)) between 1 and 120
           and (v_query is null or
                strpos(lower(c.name_ko),lower(v_query))>0 or
                strpos(lower(c.code),lower(v_query))>0)
           and (v_last_created_at is null or
                (c.created_at,c.id)<(v_last_created_at,v_last_id))
         order by c.created_at desc,c.id desc
         limit v_limit+1
      ) q;
  when 'vendor' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select v.id,r.created_at as sort_created_at,
               jsonb_build_object(
                 'id',v.id,'revision_id',r.id,'key',v.vendor_key,
                 'label_ko',r.name_ko,'channel_id',null,'product_id',null,
                 'slot_at',null,'commission_model',null) as item
          from biz.vendors v
          join biz.vendor_revisions r on r.vendor_id=v.id
         where v.created_at<=v_snapshot_at
           and r.created_at<=v_snapshot_at and r.active
           and not exists (
             select 1 from biz.vendor_revisions newer
              where newer.supersedes_id=r.id
                and newer.created_at<=v_snapshot_at
           )
           and (v_query is null or
                strpos(lower(r.name_ko),lower(v_query))>0 or
                strpos(lower(v.vendor_key),lower(v_query))>0)
           and (v_last_created_at is null or
                (r.created_at,v.id)<(v_last_created_at,v_last_id))
         order by r.created_at desc,v.id desc
         limit v_limit+1
      ) q;
  when 'eligible_slot' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select s.id,s.created_at as sort_created_at,
               jsonb_build_object(
                 'id',s.id,'revision_id',null,'key',null,
                 'label_ko',left(
                   c.name_ko||' · '||p.name_ko||' · '||
                   to_char(s.broadcast_date,'YYYY-MM-DD')||
                   case when s.start_time is null then ''
                        else ' '||to_char(s.start_time,'HH24:MI') end,
                   120),
                 'channel_id',s.channel_id,'product_id',s.product_id,
                 'slot_at',case when s.start_time is null then null else
                   to_char(
                     ((s.broadcast_date+s.start_time)
                       at time zone 'Asia/Seoul') at time zone 'UTC',
                     'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') end,
                 'commission_model',s.commission_model) as item
          from biz.broadcast_slots s
          join biz.channels c on c.id=s.channel_id
          join biz.products p on p.id=s.product_id
         where s.created_at<=v_snapshot_at
           and s.commission_model is not null
           and (v_channel_id is null or s.channel_id=v_channel_id)
           and (v_query is null or
                strpos(lower(c.name_ko),lower(v_query))>0 or
                strpos(lower(p.name_ko),lower(v_query))>0)
           and (v_last_created_at is null or
                (s.created_at,s.id)<(v_last_created_at,v_last_id))
         order by s.created_at desc,s.id desc
         limit v_limit+1
      ) q;
  when 'tv_show' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select t.id,t.created_at as sort_created_at,
               jsonb_build_object(
                 'id',t.id,'revision_id',null,'key',null,
                 'label_ko',left(btrim(t.name_ko),120),
                 'channel_id',matched_channel.id,'product_id',null,
                 'slot_at',null,'commission_model',null) as item
          from biz.tv_shows t
          left join lateral (
            select c.id
              from biz.channels c
             where c.created_at<=v_snapshot_at
               and (c.name_ko=t.broadcaster_ko or c.code=t.broadcaster_ko)
             order by c.id limit 1
          ) matched_channel on true
         where t.created_at<=v_snapshot_at
           and char_length(btrim(t.name_ko)) between 1 and 120
           and (v_channel_id is null or matched_channel.id=v_channel_id)
           and (v_query is null or
                strpos(lower(t.name_ko),lower(v_query))>0)
           and (v_last_created_at is null or
                (t.created_at,t.id)<(v_last_created_at,v_last_id))
         order by t.created_at desc,t.id desc
         limit v_limit+1
      ) q;
  end case;

  select coalesce(
           jsonb_agg(e.value->'item' order by e.ordinality),
           '[]'::jsonb)
    into v_items
    from jsonb_array_elements(v_rows) with ordinality as e(value,ordinality)
   where e.ordinality<=v_limit;

  v_next_cursor:=null;
  if jsonb_array_length(v_rows)>v_limit then
    v_last:=v_rows->(v_limit-1);
    v_cursor_body:=jsonb_build_object(
      'filter_sha256',v_filter_sha256,
      'last_created_at',v_last->>'sort_created_at',
      'last_id',(v_last->>'sort_id')::bigint,
      'snapshot_at',to_char(
        v_snapshot_at at time zone 'UTC',
        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
      'surface',v_surface,'v',1);
    v_cursor_body_text:=v_cursor_body::text;
    v_next_cursor:='ppl1.'||
      rtrim(translate(
        replace(encode(convert_to(v_cursor_body_text,'UTF8'),'base64'),E'\n',''),
        '+/','-_'),'=')||'.'||
      encode(
        public.digest(convert_to(v_cursor_body_text,'UTF8'),'sha256'),'hex');
  end if;

  return jsonb_build_object(
    'schema_version',1,
    'data',jsonb_build_object(
      'kind',v_kind,
      'snapshot_at',to_char(
        v_snapshot_at at time zone 'UTC',
        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
      'items',v_items,'next_cursor',v_next_cursor),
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

revoke execute on function biz.list_ppl_reference_data(jsonb) from public,anon;
grant execute on function biz.list_ppl_reference_data(jsonb) to authenticated;
```

## Step 7: Harden source classification without changing arithmetic

- [ ] Create migration 004 with this complete final effective SQL. These are the
  full view bodies, security-invoker definitions, and closed ACLs; no copy or
  historical-diff step remains:

```sql
create or replace view biz.slot_pnl with (security_invoker=true) as
with alloc as (
  select slot_id,
         sum(amount) filter (
           where source in ('form','excel_import')
         ) as ppl_allocated,
         sum(amount) filter (
           where source = 'agency_excel_import'
         ) as agency_ppl_allocated
  from biz.ppl_allocations
  group by slot_id
)
select
  s.id                                   as slot_id,
  s.broadcast_date,
  s.start_time,
  c.code                                 as channel_code,
  c.name_ko                              as channel_name_ko,
  p.name_ko                              as product_name_ko,
  s.commission_model,
  s.sale_price,
  s.commission_rate,
  s.target_amount,
  s.target_qty,
  r.stage,
  r.gross_amount,
  r.net_amount,
  a.ppl_allocated,
  r.gross_amount::numeric / nullif(s.target_amount, 0)
                                           as achievement_rate,
  r.net_amount::numeric / nullif(r.gross_amount, 0)
                                           as conversion_rate,
  r.net_amount * s.commission_rate          as commission_revenue,
  (r.net_amount * s.commission_rate)
    - coalesce(s.fixed_fee, 0)
    - coalesce(a.ppl_allocated, 0)
    - ((r.net_amount::numeric / nullif(s.sale_price,0))
       * coalesce(s.set_cost, 0))
    - (r.net_amount * coalesce(s.vendor_fee_rate, 0))
                                           as operating_profit,
  case
    when s.commission_rate is null or s.commission_rate = 0 then null
    else (
      (coalesce(s.fixed_fee,0) + coalesce(a.ppl_allocated,0))
      / nullif(
          s.commission_rate
          - coalesce(s.vendor_fee_rate,0)
          - (coalesce(s.set_cost,0) / nullif(s.sale_price,0)),
          0)
    ) / nullif(s.target_amount, 0)
  end                                      as bep_ratio,
  s.source                                 as slot_source,
  s.entered_by                             as slot_entered_by,
  r.source                                 as result_source,
  r.entered_by                             as result_entered_by,
  a.agency_ppl_allocated
from biz.broadcast_slots s
join biz.channels c on c.id = s.channel_id
join biz.products p on p.id = s.product_id
left join biz.latest_results r on r.slot_id = s.id
left join alloc a on a.slot_id = s.id;

create or replace view biz.ppl_monthly with (security_invoker=true) as
with alloc as (
  select date_trunc('month', s.broadcast_date)::date as month,
         sum(al.amount) filter (
           where al.source in ('form','excel_import')
         ) as alloc_total,
         sum(al.amount) filter (
           where al.source = 'agency_excel_import'
         ) as agency_alloc_total
  from biz.ppl_allocations al
  join biz.broadcast_slots s on s.id = al.slot_id
  group by 1
)
select
  coalesce(pp.pay_month, alloc.month) as month,
  coalesce(pp.amount, 0) as paid_total,
  coalesce(alloc.alloc_total, 0) as alloc_total,
  coalesce(pp.amount, 0) - coalesce(alloc.alloc_total, 0) as diff,
  coalesce(alloc.agency_alloc_total, 0) as agency_alloc_total
from biz.ppl_payments pp
full outer join alloc on alloc.month = pp.pay_month;

revoke all on biz.slot_pnl,biz.ppl_monthly from public,anon,authenticated;
grant select on biz.slot_pnl,biz.ppl_monthly to authenticated;
```

- [ ] Add this complete effective-source regression to
  `db/tests/test_metric_views.py`:

```python
def test_effective_ppl_views_use_positive_internal_sources_and_invoker(db):
    rows = db.execute(
        """select c.relname,pg_get_viewdef(c.oid,true),c.reloptions
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relname in ('slot_pnl','ppl_monthly')"""
    ).fetchall()
    assert {name for name,_,_ in rows} == {"slot_pnl","ppl_monthly"}
    for name, definition, options in rows:
        compact = " ".join(definition.lower().split())
        assert "agency_excel_import" in compact
        assert "<> 'agency_excel_import'" not in compact
        assert "form" in compact and "excel_import" in compact
        assert "security_invoker=true" in (options or [])
```

Historical migrations correctly keep their old text; only effective
`pg_get_viewdef` is the structural gate.

- [ ] In `import/run_import.py`, add the one private lock helper and invoke it
  as the first statement inside both database transaction blocks. This is a
  lock-order correction only; do not change parsing, evidence payloads,
  arithmetic, or commit behavior:

```python
def _lock_ppl_reference_snapshot(conn) -> None:
    """Acquire the repository-wide reference lock before any lane lock/write."""
    conn.execute("SELECT app.ppl_reference_snapshot_lock()")
```

The agency lane must be ordered exactly:

```python
    with psycopg.connect(dsn) as conn:  # ONE transaction: reject → rollback
        _lock_ppl_reference_snapshot(conn)
        _lock_agency_lane(conn)
```

The internal lane must be ordered exactly:

```python
    with psycopg.connect(dsn) as conn:  # ONE transaction: reject → rollback (spec §9.5)
        _lock_ppl_reference_snapshot(conn)
        _lock_import_root(conn, workbook_sha, args.year)
```

Thus neither `_lock_agency_lane`, `_lock_import_root`, `_evidence`, nor domain
work can precede the global lock. Later timestamp defaults and
`_record_slot_trusted` calls reacquire the transaction lock reentrantly.

- [ ] Append this production-source order pin to
  `import/tests/test_import_end_to_end.py`; the existing end-to-end tests are
  the behavior pin for the otherwise unchanged trusted-loader body:

```python
def test_both_import_lanes_take_reference_lock_before_other_stateful_work():
    source = pathlib.Path(run_import.__file__).read_text(encoding="utf-8")
    agency = source[
        source.index("def _agency_main("):
        source.index("\ndef main(")
    ]
    internal = source[source.index("\ndef main("):]

    agency_connect = agency.index("with psycopg.connect(dsn) as conn:")
    agency_global = agency.index("_lock_ppl_reference_snapshot(conn)", agency_connect)
    assert agency_connect < agency_global < agency.index("_lock_agency_lane(conn)")
    assert agency_global < agency.index("_evidence(conn")

    internal_connect = internal.index("with psycopg.connect(dsn) as conn:")
    internal_global = internal.index("_lock_ppl_reference_snapshot(conn)", internal_connect)
    assert internal_connect < internal_global < internal.index("_lock_import_root(conn")
    assert internal_global < internal.index("_evidence(conn")
```

## Step 8: Verify, review, and commit once

- [ ] Run:

```bash
scripts/db_test.sh
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  import/tests/test_import_end_to_end.py -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

- [ ] Audit every new table/view/RPC with owner/viewer/nonmember/anon/direct-
  write tests; confirm receipts have no table SELECT policy/grant; confirm every
  wrapper authorizes before begin/validation/casts; confirm positive effective
  source classification and all head views are invoker.
- [ ] Re-run the focused DB and import files above and require zero failures.
- [ ] Obtain independent domain, concurrency, idempotency, RLS, cursor, and wire
  reviews. Fix findings before commit.
- [ ] Update `ARCHITECTURE.md` with command-backed facts and stamp. Update the
  DB test row in `OPERATIONS.md` from the Task-1 count to the fresh complete
  Task-2 suite count and captured output; do not precompute either value.
- [ ] Update `docs/MANUAL.md` in the same Task-2 commit with these literal
  owner-facing truths (plain text, no emoji):

  1. Replace the PPL comparison feature-table row with:

     ```text
     | PPL 제안 비교·판단 | **[개발 중]** · 제안·선택지 개정 이력 입력과 제한된 참조 조회 기반은 데이터베이스에서 사용 가능; 계산 엔진·비교 화면은 **[예정]**, 계산식·위험/행동 정책·초기 파일 형식은 **[소유자 확정 전]** |
     ```

  2. Replace the `지금 상태:` paragraph with a sentence that states the
     existing broadcast/import readouts, active two-member boundary, and the
     PPL vendor/choice/offer revision write path plus bounded reference reads
     are implemented and synthetically verified, while the PPL calculation
     engine/comparison screen and chat/recommendation remain unavailable.
  3. In the PPL plan section, replace the current two-sentence claim beginning
     `기존 앱 안에 PPL 판단 화면을 더해` and ending
     `지금은 설계와 통신 규약만 확정한 상태` (currently lines 39–42). Do not
     append beside or leave that stale claim. The replacement must say that the
     database revision-write and bounded-reference boundary is implemented and
     synthetically verified, while the comparison UI and calculation engine
     are still unavailable. Then append this evidence paragraph:

     ```text
     지금 데이터베이스에서 사용할 수 있는 범위는 공급자, 선택 묶음, 제안 선택지와 제공 항목을 새 개정으로 기록하고 이전 개정을 보존하는 입력 기반, 그리고 활성 구성원용 참조·명령 결과 조회입니다. 참조 목록은 첫 페이지의 한 시점을 고정해 다음 페이지에도 같은 기준을 사용합니다. 계산식 승인, 위험 정책 활성화, 제안 비교 계산, 최종 결정·예약, 화면 표시는 아직 사용할 수 없습니다.
     ```

  4. Replace Promise 4's present-day evidence with the semantic inventory:
     two legacy owner-write RPCs (`record_slot`, `record_result`), five Task-2
     owner-write RPCs (`create_ppl_vendor`, `revise_ppl_vendor`,
     `create_ppl_choice_set`, `revise_ppl_choice_set`,
     `record_ppl_offer_revision`), and two active-member reads
     (`list_ppl_reference_data`, `get_ppl_command_result`). Explicitly say the
     later engine/policy/decision and chat/recommendation surfaces are not yet
     available.
  5. Make the decision-digest comparison-table row use the same `2 + 5 + 2`
     inventory rather than claiming only `RPC 두 개` exist.
  6. Set the footer exactly to
     `*Last verified: 2026-07-17 @ 9a50d8e + Task 2 working tree*`.

- [ ] Verify the manual semantically; a raw RPC-name count is not the gate:

```bash
rg -n 'RPC 두 개|서버 쪽 RPC 두 개|입력 전용 RPC 두' docs/MANUAL.md
rg -n 'record_slot|record_result|create_ppl_vendor|revise_ppl_vendor|create_ppl_choice_set|revise_ppl_choice_set|record_ppl_offer_revision|list_ppl_reference_data|get_ppl_command_result|계산 엔진|비교 화면|채팅|추천' docs/MANUAL.md
rg -nF '*Last verified: 2026-07-17 @ 9a50d8e + Task 2 working tree*' docs/MANUAL.md
```

  Expected: the stale `RPC 두 개` search has no matches; prose groups exactly
  two legacy owner writes, five Task-2 owner writes, and two member reads, and
  says the later engine/chat surfaces remain unavailable. The old sentence
  claiming only design and the wire contract are complete must also have no
  match:

```bash
rg -n '지금은 설계와 통신 규약만 확정한' docs/MANUAL.md
```

  Derive any count from the fresh output; do not paste a precomputed test or
  line count.
- [ ] Pin the participating write sites after implementation. This grep must
  show production/default-using inserts without `created_at`/`confirmed_at` in
  their column lists; explicit timestamps may appear only in isolated
  synthetic test fixtures:

```bash
rg -n -U 'insert into biz\.(channels|products|tv_shows|broadcast_slots|vendors|vendor_revisions|ppl_choice_sets|ppl_choice_set_revisions|ppl_choice_set_targets|ppl_choice_set_events|ppl_offer_options|ppl_offer_revisions|ppl_offer_deliverables|ppl_offer_constraint_facts)[\s\S]{0,500}(created_at|confirmed_at)' \
  import scripts supabase/migrations/20260717000200_ppl_offer_domain.sql \
  supabase/migrations/20260717000300_ppl_offer_write_path.sql
```

  Review every match rather than treating an empty result as assumed proof.
- [ ] Inspect function definitions and concurrency evidence for the universal
  lock order. Every public non-replay writer must show receipt/replay before
  the reference lock; every private revision writer must show the reference
  lock before its first row/advisory lock. The cross-operation test must finish
  both futures without SQLSTATE `40P01`, `55P03`, or `57014`:

```bash
rg -n -U 'create function app\.ppl_begin_command[\s\S]{0,2200}pg_advisory_xact_lock[\s\S]{0,1800}replay_response[\s\S]{0,350}ppl_reference_snapshot_lock\(\)[\s\S]{0,180}return c' \
  supabase/migrations/20260717000300_ppl_offer_write_path.sql
rg -n -U 'create function biz\._record_ppl_(vendor|choice_set|offer)_revision[\s\S]{0,700}ppl_reference_snapshot_lock\(\)[\s\S]{0,700}(for update|pg_advisory_xact_lock)' \
  supabase/migrations/20260717000300_ppl_offer_write_path.sql
```
- [ ] Stage only the named files and create exactly one commit:

```bash
env -u GIT_INDEX_FILE git add \
  supabase/migrations/20260717000200_ppl_offer_domain.sql \
  supabase/migrations/20260717000300_ppl_offer_write_path.sql \
  supabase/migrations/20260717000400_internal_ppl_source_guard.sql \
  db/tests/test_ppl_offer_domain.py db/tests/test_ppl_offer_write_path.py \
  db/tests/test_ppl_offer_api_contract.py db/tests/test_metric_views.py \
  db/tests/test_rls_grants.py import/run_import.py \
  import/tests/test_import_end_to_end.py ARCHITECTURE.md OPERATIONS.md \
  docs/MANUAL.md \
  docs/superpowers/plans/2026-07-17-ppl-offer-task2-domain.md \
  docs/superpowers/plans/2026-07-17-ppl-offer-task3-engine.md
env -u GIT_INDEX_FILE git commit -m "feat(ppl): add revisioned offer domain"
```

Stop after the local commit. Do not activate policy, load real data, push, merge,
or start Task 3.
