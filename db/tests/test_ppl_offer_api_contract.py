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
