import copy
import json
import uuid

import psycopg
import pytest


OWNER = "11111111-1111-4111-8111-111111111111"
VIEWER = "22222222-2222-4222-8222-222222222222"
OUTSIDER = "33333333-3333-4333-8333-333333333333"
PACKAGE_TABLES = (
    "selling_cases",
    "selling_case_revisions",
    "hs_offers",
    "hs_offer_revisions",
    "selling_package_link_sets",
    "selling_package_candidate_links",
)
PACKAGE_OPERATIONS = (
    "create_selling_case",
    "revise_selling_case",
    "record_hs_offer_revision",
    "record_selling_package_candidate_links",
)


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
        "insert into biz.products(name_ko) values ('합성상품A') returning id"
    ).fetchone()[0]
    other_product = db.execute(
        "insert into biz.products(name_ko) values ('합성상품B') returning id"
    ).fetchone()[0]
    _auth(db, OWNER)
    return {
        "channel_id": channel,
        "product_id": product,
        "other_product_id": other_product,
    }


def _case_body(product_id, *, key="case_demo"):
    return {
        "case_key": key,
        "product_id": product_id,
        "title": "합성 판매 판단",
        "sale_price": "379000",
        "unit_or_set_cost": "120000",
        "available_units": 40,
        "promotion_description": "합성 프로모션",
        "other_constraints": None,
        "decision_deadline": "2026-12-09T00:00:00Z",
        "source_ref": "synthetic://selling-case",
        "confirmation_reason": "합성 판매 조건 확인",
    }


def _create_case(
    db,
    product_id,
    *,
    key="case_demo",
    request_id=None,
    expected_case_id=1,
    expected_revision_id=1,
):
    request_id = request_id or str(uuid.uuid4())
    response = _rpc(
        db,
        "create_selling_case",
        _command(_case_body(product_id, key=key), request_id=request_id),
    )
    assert response == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": False,
        "data": {
            "selling_case_id": expected_case_id,
            "selling_case_revision_id": expected_revision_id,
        },
        "warnings": [],
    }
    return response["data"]


def _hs_body(case_id, channel_id, *, key="hs_demo", state="confirmed"):
    return {
        "mode": "create",
        "selling_case_id": case_id,
        "hs_offer_id": None,
        "hs_offer_revision_id": None,
        "offer_key": key,
        "channel_id": channel_id,
        "proposed_start": "2026-12-10T01:00:00Z",
        "proposed_end": "2026-12-10T02:00:00Z",
        "quote_expiry": "2026-12-09",
        "commission_model": "정률",
        "commission_rate": "0.25",
        "fixed_fee": "0",
        "per_settled_unit_fee": None,
        "settlement_days": 30,
        "returns_terms": "합성 반품 조건",
        "cancellation_terms": "합성 취소 조건",
        "make_good_terms": "합성 보상 조건",
        "inventory_terms": "합성 재고 조건",
        "exclusivity_terms": None,
        "other_terms": None,
        "state": state,
        "source_document_sha256": None,
        "source_ref": "synthetic://hs-offer",
        "confirmation_reason": "합성 홈쇼핑 조건 확인",
        "revision_reason": "합성 최초 제안",
    }


def _record_hs(
    db,
    body,
    *,
    head=None,
    request_id=None,
    expected_offer_id=1,
    expected_revision_id=1,
):
    request_id = request_id or str(uuid.uuid4())
    response = _rpc(
        db,
        "record_hs_offer_revision",
        _command(body, head=head, request_id=request_id),
    )
    assert response == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": False,
        "data": {
            "hs_offer_id": expected_offer_id,
            "hs_offer_revision_id": expected_revision_id,
        },
        "warnings": [],
    }
    return response["data"]


def _seed_ppl(db, product_id, channel_id, *, suffix="a"):
    _reset(db)
    vendor = db.execute(
        "insert into biz.vendors(vendor_key,created_by) "
        "values (%s,%s) returning id",
        (f"vendor_{suffix}", OWNER),
    ).fetchone()[0]
    choice = db.execute(
        """insert into biz.ppl_choice_sets(
             choice_set_key,vendor_id,product_id,created_by)
           values (%s,%s,%s,%s) returning id""",
        (f"choice_{suffix}", vendor, product_id, OWNER),
    ).fetchone()[0]
    choice_revision = db.execute(
        """insert into biz.ppl_choice_set_revisions(
             choice_set_id,revision_no,supersedes_id,title,objective,
             target_window_start,target_window_end,decision_deadline,
             choice_set_budget_amount,downside_limit_amount,
             experimental_allowed,target_audience_description,source_ref,
             confirmation_reason,created_by)
           values (%s,1,null,'합성 PPL 묶음','direct_sales',
                   '2026-12-01T00:00:00Z','2026-12-31T00:00:00Z',
                   '2026-11-30T00:00:00Z',null,null,false,null,
                   'synthetic://ppl-choice','합성 PPL 묶음 확인',%s)
           returning id""",
        (choice, OWNER),
    ).fetchone()[0]
    option = db.execute(
        """insert into biz.ppl_offer_options(
             choice_set_id,vendor_id,option_key,created_by)
           values (%s,%s,%s,%s) returning id""",
        (choice, vendor, f"option_{suffix}", OWNER),
    ).fetchone()[0]
    offer_revision = db.execute(
        """insert into biz.ppl_offer_revisions(
             option_id,revision_no,supersedes_id,quote_expiry,
             source_quoted_amount,quoted_base_amount,quote_vat_basis,
             quoted_vat_amount,nonrecoverable_vat_amount,agency_fee,
             production_cost,other_cost,currency,state,
             source_document_sha256,source_ref,revision_reason,created_by)
           values (%s,1,null,'2026-12-09',null,null,'unknown',
                   null,null,null,null,null,'KRW','confirmed',null,
                   'synthetic://ppl-offer','합성 PPL 최초 제안',%s)
           returning id""",
        (option, OWNER),
    ).fetchone()[0]
    deliverable = db.execute(
        """insert into biz.ppl_offer_deliverables(
             offer_revision_id,client_ref,channel_id,program_id,
             program_resolution,program_title_raw,program_resolution_reason,
             proposed_air_start,proposed_air_end,placement_mode,
             integration_level,created_by)
           values (%s,%s,%s,null,'keep_raw','합성 프로그램','합성 원문 유지',
                   '2026-12-10T01:10:00Z','2026-12-10T01:20:00Z',
                   'studio','mention',%s) returning id""",
        (offer_revision, f"deliverable_{suffix}", channel_id, OWNER),
    ).fetchone()[0]
    _auth(db, OWNER)
    return {
        "choice_set_id": choice,
        "choice_set_revision_id": choice_revision,
        "option_id": option,
        "offer_revision_id": offer_revision,
        "deliverable_id": deliverable,
    }


def _link_body(case_revision_id, hs_revision_id, ppl, *, prior=None):
    return {
        "selling_case_revision_id": case_revision_id,
        "prior_link_set_id": prior,
        "links": [{
            "client_ref": "package_a",
            "hs_offer_revision_id": hs_revision_id,
            "ppl_choice_set_revision_id": ppl["choice_set_revision_id"],
            "ppl_offer_revision_id": ppl["offer_revision_id"],
            "ppl_deliverable_ids": [ppl["deliverable_id"]],
            "source_ref": "synthetic://package-link",
        }],
        "confirmation_reason": "합성 패키지 연결 확인",
    }


def _counts(db):
    _reset(db)
    counts = {
        name: db.execute(f"select count(*) from biz.{name}").fetchone()[0]
        for name in PACKAGE_TABLES
    }
    counts["receipts"] = db.execute(
        "select count(*) from app.command_receipts where operation=any(%s)",
        (list(PACKAGE_OPERATIONS),),
    ).fetchone()[0]
    counts["evidence"] = db.execute(
        "select count(*) from trust.evidence"
    ).fetchone()[0]
    return counts


def _assert_error(db, operation, payload, code):
    before = _counts(db)
    _auth(db, OWNER)
    with pytest.raises(psycopg.Error) as exc:
        _rpc(db, operation, payload)
    assert exc.value.diag.message_primary == code
    assert exc.value.diag.message_hint == "selling-package-api-v1"
    assert _counts(db) == before
    _auth(db, OWNER)


def test_selling_case_create_replay_and_changed_payload_conflict(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    request_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    body = _case_body(refs["product_id"])
    payload = _command(body, request_id=request_id)
    first = _rpc(db, "create_selling_case", payload)
    assert first == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": False,
        "data": {"selling_case_id": 1, "selling_case_revision_id": 1},
        "warnings": [],
    }
    replay = _rpc(db, "create_selling_case", payload)
    assert replay == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": True,
        "data": {"selling_case_id": 1, "selling_case_revision_id": 1},
        "warnings": [],
    }
    changed = copy.deepcopy(payload)
    changed["body"]["title"] = "다른 합성 제목"
    _assert_error(db, "create_selling_case", changed, "PPL_IDEMPOTENCY_CONFLICT")


def test_selling_case_revision_requires_current_expected_head(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    case = _create_case(db, refs["product_id"])
    body = {
        key: value
        for key, value in _case_body(refs["product_id"]).items()
        if key not in {"case_key", "product_id"}
    }
    body.update({
        "selling_case_id": case["selling_case_id"],
        "selling_case_revision_id": case["selling_case_revision_id"],
        "title": "합성 판매 판단 개정",
        "revision_reason": "합성 조건 개정",
    })
    request_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
    response = _rpc(
        db,
        "revise_selling_case",
        _command(body, head=case["selling_case_revision_id"], request_id=request_id),
    )
    assert response == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": False,
        "data": {"selling_case_id": 1, "selling_case_revision_id": 2},
        "warnings": [],
    }
    _assert_error(
        db,
        "revise_selling_case",
        _command(body, head=case["selling_case_revision_id"]),
        "PPL_STALE_HEAD",
    )
    _reset(db)
    assert db.execute(
        """select revision_no,supersedes_id,title
             from biz.selling_case_revisions order by revision_no"""
    ).fetchall() == [
        (1, None, "합성 판매 판단"),
        (2, 1, "합성 판매 판단 개정"),
    ]


def test_hs_offer_revision_is_complete_and_immutable(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    case = _create_case(db, refs["product_id"])
    original = _hs_body(case["selling_case_id"], refs["channel_id"])
    offer = _record_hs(db, original)
    revised = copy.deepcopy(original)
    revised.update({
        "mode": "revise",
        "hs_offer_id": offer["hs_offer_id"],
        "hs_offer_revision_id": offer["hs_offer_revision_id"],
        "fixed_fee": "50000",
        "revision_reason": "합성 수수료 개정",
    })
    _record_hs(
        db,
        revised,
        head=offer["hs_offer_revision_id"],
        expected_revision_id=2,
    )
    _reset(db)
    rows = db.execute(
        """select revision_no,supersedes_id,selling_case_revision_id,
                  channel_id,proposed_start,proposed_end,quote_expiry,
                  commission_model,commission_rate,fixed_fee,
                  per_settled_unit_fee,settlement_days,returns_terms,
                  cancellation_terms,make_good_terms,inventory_terms,
                  exclusivity_terms,other_terms,state,source_document_sha256,
                  source_ref,confirmation_reason,revision_reason,created_by
             from biz.hs_offer_revisions order by revision_no"""
    ).fetchall()
    assert len(rows) == 2
    assert rows[0][0:3] == (1, None, case["selling_case_revision_id"])
    assert rows[0][3] == refs["channel_id"]
    assert str(rows[0][4]) == "2026-12-10 01:00:00+00:00"
    assert str(rows[0][5]) == "2026-12-10 02:00:00+00:00"
    assert str(rows[0][6]) == "2026-12-09"
    assert rows[0][7:] == (
        "정률", 0.25, 0, None, 30, "합성 반품 조건", "합성 취소 조건",
        "합성 보상 조건", "합성 재고 조건", None, None, "confirmed",
        None, "synthetic://hs-offer", "합성 홈쇼핑 조건 확인",
        "합성 최초 제안", uuid.UUID(OWNER),
    )
    assert rows[1][0:3] == (2, 1, case["selling_case_revision_id"])
    assert rows[1][9] == 50000
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(
            "update biz.hs_offer_revisions set fixed_fee=1 where id=1"
        )
    assert db.execute(
        "select fixed_fee from biz.hs_offer_revisions where id=1"
    ).fetchone()[0] == 0


def test_noncanonical_hs_money_and_nullable_commission_tuple_fail_closed(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    bad_case = _case_body(refs["product_id"])
    bad_case["sale_price"] = "0379000"
    _assert_error(
        db, "create_selling_case", _command(bad_case), "PPL_INVALID_TYPE"
    )
    case = _create_case(db, refs["product_id"])
    bad_hs = _hs_body(case["selling_case_id"], refs["channel_id"])
    bad_hs["commission_rate"] = 0.25
    _assert_error(
        db, "record_hs_offer_revision", _command(bad_hs), "PPL_INVALID_TYPE"
    )
    nullable = _hs_body(case["selling_case_id"], refs["channel_id"])
    nullable.update({
        "commission_rate": None,
        "fixed_fee": None,
        "per_settled_unit_fee": None,
    })
    _record_hs(db, nullable)
    _reset(db)
    assert db.execute(
        """select commission_model,commission_rate,fixed_fee,
                  per_settled_unit_fee
             from biz.hs_offer_revisions"""
    ).fetchone() == ("정률", None, None, None)


def test_hs_offer_rejects_cross_product_or_cross_case_scope(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    case_a = _create_case(db, refs["product_id"])
    case_b = _create_case(
        db,
        refs["other_product_id"],
        key="case_other",
        expected_case_id=2,
        expected_revision_id=2,
    )
    original = _hs_body(case_a["selling_case_id"], refs["channel_id"])
    offer = _record_hs(db, original)
    cross_scope = copy.deepcopy(original)
    cross_scope.update({
        "mode": "revise",
        "selling_case_id": case_b["selling_case_id"],
        "hs_offer_id": offer["hs_offer_id"],
        "hs_offer_revision_id": offer["hs_offer_revision_id"],
        "revision_reason": "합성 교차 범위 시도",
    })
    _assert_error(
        db,
        "record_hs_offer_revision",
        _command(cross_scope, head=offer["hs_offer_revision_id"]),
        "PPL_SCOPE_MISMATCH",
    )


def test_candidate_links_require_current_matching_ppl_scope(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    case = _create_case(db, refs["product_id"])
    hs = _record_hs(
        db, _hs_body(case["selling_case_id"], refs["channel_id"])
    )
    ppl = _seed_ppl(db, refs["product_id"], refs["channel_id"])
    body = _link_body(case["selling_case_revision_id"], hs["hs_offer_revision_id"], ppl)
    request_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
    response = _rpc(
        db,
        "record_selling_package_candidate_links",
        _command(body, request_id=request_id),
    )
    assert response == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": False,
        "data": {
            "link_set_id": 1,
            "link_count": 1,
            "generated_no_ppl_count": 1,
        },
        "warnings": [],
    }
    mismatched = _seed_ppl(
        db, refs["other_product_id"], refs["channel_id"], suffix="other"
    )
    mismatch_body = _link_body(
        case["selling_case_revision_id"],
        hs["hs_offer_revision_id"],
        mismatched,
        prior=1,
    )
    _assert_error(
        db,
        "record_selling_package_candidate_links",
        _command(mismatch_body, head=1),
        "PPL_SCOPE_MISMATCH",
    )
    _reset(db)
    second_revision = db.execute(
        """insert into biz.ppl_offer_revisions(
             option_id,revision_no,supersedes_id,quote_expiry,
             source_quoted_amount,quoted_base_amount,quote_vat_basis,
             quoted_vat_amount,nonrecoverable_vat_amount,agency_fee,
             production_cost,other_cost,currency,state,
             source_document_sha256,source_ref,revision_reason,created_by)
           values (%s,2,%s,'2026-12-09',null,null,'unknown',
                   null,null,null,null,null,'KRW','confirmed',null,
                   'synthetic://ppl-offer-v2','합성 PPL 개정',%s)
           returning id""",
        (ppl["option_id"], ppl["offer_revision_id"], OWNER),
    ).fetchone()[0]
    assert second_revision > ppl["offer_revision_id"]
    _assert_error(
        db,
        "record_selling_package_candidate_links",
        _command(
            _link_body(
                case["selling_case_revision_id"],
                hs["hs_offer_revision_id"],
                ppl,
                prior=1,
            ),
            head=1,
        ),
        "PPL_STALE_HEAD",
    )


def test_server_not_client_owns_no_ppl_candidate(db):
    _add_member(db, OWNER)
    refs = _seed_refs(db)
    case = _create_case(db, refs["product_id"])
    _record_hs(db, _hs_body(case["selling_case_id"], refs["channel_id"]))
    _record_hs(
        db,
        _hs_body(
            case["selling_case_id"], refs["channel_id"], key="hs_confirmed_two"
        ),
        expected_offer_id=2,
        expected_revision_id=2,
    )
    _record_hs(
        db,
        _hs_body(
            case["selling_case_id"],
            refs["channel_id"],
            key="hs_draft",
            state="draft",
        ),
        expected_offer_id=3,
        expected_revision_id=3,
    )
    body = {
        "selling_case_revision_id": case["selling_case_revision_id"],
        "prior_link_set_id": None,
        "links": [],
        "confirmation_reason": "합성 무 PPL 기준선 확인",
    }
    request_id = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
    response = _rpc(
        db,
        "record_selling_package_candidate_links",
        _command(body, request_id=request_id),
    )
    assert response == {
        "schema_version": 1,
        "request_id": request_id,
        "replayed": False,
        "data": {
            "link_set_id": 1,
            "link_count": 0,
            "generated_no_ppl_count": 2,
        },
        "warnings": [],
    }
    _reset(db)
    assert db.execute(
        "select count(*) from biz.selling_package_candidate_links"
    ).fetchone()[0] == 0
    client_no_ppl = copy.deepcopy(body)
    client_no_ppl["prior_link_set_id"] = 1
    client_no_ppl["links"] = [{
        "client_ref": "no_ppl",
        "hs_offer_revision_id": 1,
        "ppl_choice_set_revision_id": None,
        "ppl_offer_revision_id": None,
        "ppl_deliverable_ids": [],
        "source_ref": None,
        "ppl_mode": "no_ppl",
    }]
    _assert_error(
        db,
        "record_selling_package_candidate_links",
        _command(client_no_ppl, head=1),
        "PPL_UNKNOWN_FIELD",
    )


@pytest.mark.parametrize(
    ("user_id", "role", "code"),
    [(VIEWER, "viewer", "PPL_NOT_OWNER"), (OUTSIDER, None, "PPL_NOT_MEMBER")],
)
def test_nonowner_commands_fail_before_payload_cast(db, user_id, role, code):
    _add_member(db, OWNER)
    if role is not None:
        _add_member(db, user_id, role)
    _auth(db, user_id)
    for operation in PACKAGE_OPERATIONS:
        before = _counts(db)
        _auth(db, user_id)
        with pytest.raises(psycopg.Error) as exc:
            _rpc(db, operation, "malformed-before-body-cast")
        assert exc.value.diag.message_primary == code
        assert exc.value.diag.message_hint == "selling-package-api-v1"
        assert _counts(db) == before
