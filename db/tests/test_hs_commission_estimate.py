from __future__ import annotations

import json

import psycopg
import pytest

from test_ppl_offer_api_contract import OUTSIDER, OWNER, add_member, auth, reset


def _estimate(db, **overrides):
    request = {
        "schema_version": 1,
        "selling_case_revision_id": overrides.pop("selling_case_revision_id"),
        "product_id": overrides.pop("product_id"),
        "channel_id": overrides.pop("channel_id"),
        "commission_model": overrides.pop("commission_model", "정률"),
        **overrides,
    }
    return db.execute(
        "select biz.list_hs_offer_cards(%s::jsonb)",
        (json.dumps(request, separators=(",", ":")),),
    ).fetchone()[0]


def _fixture(db):
    product_a = db.execute(
        "insert into biz.products(name_ko) values('합성 추정 상품 A') returning id"
    ).fetchone()[0]
    product_b = db.execute(
        "insert into biz.products(name_ko) values('합성 추정 상품 B') returning id"
    ).fetchone()[0]
    channel_a = db.execute(
        "insert into biz.channels(code,name_ko) values('CEA','합성 추정 채널 A') returning id"
    ).fetchone()[0]
    channel_b = db.execute(
        "insert into biz.channels(code,name_ko) values('CEB','합성 추정 채널 B') returning id"
    ).fetchone()[0]
    case_id = db.execute(
        "insert into biz.selling_cases(case_key,product_id,created_by) "
        "values('commission-estimate-case',%s,%s) returning id",
        (product_a, OWNER),
    ).fetchone()[0]
    revision_id = db.execute(
        "insert into biz.selling_case_revisions("
        "selling_case_id,revision_no,title,sale_price,unit_or_set_cost,"
        "confirmation_reason,revision_reason,created_by"
        ") values(%s,1,'합성 추정 판단',100000,50000,'합성 확인','최초 기록',%s) "
        "returning id",
        (case_id, OWNER),
    ).fetchone()[0]
    return product_a, product_b, channel_a, channel_b, revision_id


def _slot(db, product_id, channel_id, rate, *, model="정률", source="excel_import"):
    db.execute(
        "insert into biz.broadcast_slots("
        "broadcast_date,channel_id,product_id,commission_model,commission_rate,"
        "source,source_ref,entered_by"
        ") values(date '2030-01-01',%s,%s,%s,%s,%s,'synthetic://aggregate-only','synthetic-test')",
        (channel_id, product_id, model, rate, source),
    )


def test_estimate_uses_narrowest_nonempty_scope_and_excel_rows_only(db):
    add_member(db, OWNER)
    product_a, product_b, channel_a, channel_b, revision_id = _fixture(db)
    _slot(db, product_a, channel_a, "0.20")
    _slot(db, product_a, channel_a, "0.30")
    _slot(db, product_a, channel_a, "0.99", source="form")
    _slot(db, product_a, channel_b, "0.40")
    _slot(db, product_b, channel_a, "0.50")
    _slot(db, product_b, channel_b, "0.60")
    auth(db, OWNER)

    response = _estimate(
        db, selling_case_revision_id=revision_id,
        product_id=product_a, channel_id=channel_a,
    )
    assert set(response) == {"schema_version", "data", "warnings"}
    assert response["warnings"] == []
    assert response["data"] == {
        "selling_case_revision_id": revision_id,
        "product_id": product_a,
        "channel_id": channel_a,
        "commission_model": "정률",
        "estimate_rate": "0.25",
        "sample_count": 2,
        "scope": "product_channel_model",
        "source_kind": "excel_import",
        "provenance_kind": "workbook_history_mean",
        "quote_status": "estimate_not_quote",
    }

    reset(db)
    db.execute(
        "delete from biz.broadcast_slots where product_id=%s and channel_id=%s",
        (product_a, channel_a),
    )
    auth(db, OWNER)
    fallback = _estimate(
        db, selling_case_revision_id=revision_id,
        product_id=product_a, channel_id=channel_a,
    )
    assert fallback["data"]["scope"] == "product_model"
    assert fallback["data"]["sample_count"] == 1
    assert fallback["data"]["estimate_rate"] == "0.4"


def test_estimate_excludes_null_invalid_has_no_sample_and_skips_fixed_fee(db):
    add_member(db, OWNER)
    product_a, _product_b, channel_a, _channel_b, revision_id = _fixture(db)
    _slot(db, product_a, channel_a, None)
    _slot(db, product_a, channel_a, "1.20")
    _slot(db, product_a, channel_a, "NaN")
    auth(db, OWNER)

    no_sample = _estimate(
        db, selling_case_revision_id=revision_id,
        product_id=product_a, channel_id=channel_a,
    )
    assert no_sample["data"]["estimate_rate"] is None
    assert no_sample["data"]["sample_count"] == 0
    assert no_sample["data"]["scope"] == "no_sample"

    fixed = _estimate(
        db, selling_case_revision_id=revision_id,
        product_id=product_a, channel_id=channel_a, commission_model="정액",
    )
    assert fixed["data"]["estimate_rate"] is None
    assert fixed["data"]["sample_count"] == 0
    assert fixed["data"]["scope"] == "fixed_fee"


def test_estimate_rejects_nonmembers_unknown_fields_and_cross_product_binding(db):
    add_member(db, OWNER)
    product_a, product_b, channel_a, _channel_b, revision_id = _fixture(db)
    auth(db, OUTSIDER)
    with pytest.raises(psycopg.errors.RaiseException):
        _estimate(
            db, selling_case_revision_id=revision_id,
            product_id=product_a, channel_id=channel_a,
        )

    reset(db)
    auth(db, OWNER)
    with pytest.raises(psycopg.errors.RaiseException) as extra:
        _estimate(
            db, selling_case_revision_id=revision_id,
            product_id=product_a, channel_id=channel_a, extra=True,
        )
    assert "PPL_UNKNOWN_FIELD" in str(extra.value)

    with pytest.raises(psycopg.errors.RaiseException) as mismatch:
        _estimate(
            db, selling_case_revision_id=revision_id,
            product_id=product_b, channel_id=channel_a,
        )
    assert "PPL_SCOPE_MISMATCH" in str(mismatch.value)


def test_estimate_provenance_cannot_be_confirmed_or_use_ambiguous_units(db):
    add_member(db, OWNER)
    product_a, _product_b, channel_a, _channel_b, revision_id = _fixture(db)
    case_id = db.execute(
        "select selling_case_id from biz.selling_case_revisions where id=%s",
        (revision_id,),
    ).fetchone()[0]
    offer_id = db.execute(
        "insert into biz.hs_offers(selling_case_id,offer_key,created_by) "
        "values(%s,'commission-estimate-offer',%s) returning id",
        (case_id, OWNER),
    ).fetchone()[0]
    provenance = (
        "commission-estimate:v1:workbook_history_mean:"
        "product_channel_model:4:0.25"
    )
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "insert into biz.hs_offer_revisions("
            "hs_offer_id,revision_no,selling_case_revision_id,channel_id,"
            "proposed_start,proposed_end,commission_model,commission_rate,state,"
            "source_ref,confirmation_reason,revision_reason,created_by"
            ") values(%s,1,%s,%s,'2030-01-01T00:00:00Z',"
            "'2030-01-01T01:00:00Z','정률',0.25,'confirmed',%s,"
            "'합성 확인','최초 기록',%s)",
            (offer_id, revision_id, channel_a, provenance, OWNER),
        )

    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "insert into biz.hs_offer_revisions("
            "hs_offer_id,revision_no,selling_case_revision_id,channel_id,"
            "proposed_start,proposed_end,commission_model,commission_rate,state,"
            "source_ref,confirmation_reason,revision_reason,created_by"
            ") values(%s,1,%s,%s,'2030-01-01T00:00:00Z',"
            "'2030-01-01T01:00:00Z','정률',25,'draft',%s,"
            "'합성 확인','최초 기록',%s)",
            (offer_id, revision_id, channel_a, provenance, OWNER),
        )
