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
