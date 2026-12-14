"""Load parsed rows via the validation RPCs (source='excel_import')."""
from __future__ import annotations

import dataclasses
import json

from alias_integrity import AliasBinding, insert_alias_checked, validate_alias_plan


@dataclasses.dataclass
class LoadReport:
    slots_inserted: int = 0
    results_inserted: int = 0
    warnings: list = dataclasses.field(default_factory=list)   # (source_ref, warning)
    rejects: list = dataclasses.field(default_factory=list)    # (source_ref, error)


def _canonical_map(checklist):
    """(entity_type, variant) -> canonical name."""
    return {(m.entity_type, m.variant): (m.canonical_suggestion if m.decision == "MERGE" else m.variant)
            for m in checklist}


def entity_pairs(rows):
    """Yield (entity_type, raw) for every truthy entity field of every row —
    channel/product/tv_show/producer. The single source of the (etype, raw)
    universe: _ensure_entities' DB-write path AND run_import's pre-write
    coverage guard both consume this, so the guard can never drift from the
    variants actually written."""
    for r in rows:
        for etype, raw in (("channel", r.channel_raw), ("product", r.product_raw),
                           ("tv_show", r.ppl_show_raw), ("producer", r.producer_raw)):
            if raw:
                yield (etype, raw)


def uncovered_variants(pairs, checklist):
    """Sorted distinct (entity_type, raw) pairs NOT covered by the signed
    checklist. EVERY checklist row covers its (entity_type, variant) pair — this
    reads only (entity_type, variant), never m.decision; decided-ness (no blank
    MERGE/KEEP) is enforced UPSTREAM by read_checklist, which raises on any
    undecided row before this runs. Coverage is byte-exact string equality — a
    CRLF-corrupted checklist field no longer byte-matches the parser's LF output
    and is correctly seen as NOT covering (the 2026-07-07 incident).
    One-directional: extra checklist rows whose variant no longer occurs are
    inert."""
    covered = {(m.entity_type, m.variant) for m in checklist}
    return sorted({p for p in pairs if p not in covered})


def _ensure_entities(conn, rows, checklist, entered_by):
    cmap = _canonical_map(checklist)
    seen = {"channel": {}, "product": {}, "tv_show": {}, "producer": {}}
    for etype, raw in entity_pairs(rows):
        seen[etype][raw] = cmap.get((etype, raw), raw)
    alias_bindings = [
        AliasBinding(etype, variant, canonical)
        for etype, mapping in seen.items()
        for variant, canonical in mapping.items()
        if variant != canonical
    ]
    validate_alias_plan(conn, alias_bindings)
    inserts = {
        "channel":  "INSERT INTO biz.channels(code, name_ko) VALUES (%s,%s) ON CONFLICT (code) DO NOTHING",
        "product":  "INSERT INTO biz.products(name_ko) VALUES (%s) ON CONFLICT (name_ko) DO NOTHING",
        "tv_show":  "INSERT INTO biz.tv_shows(name_ko) VALUES (%s) ON CONFLICT (name_ko) DO NOTHING",
        "producer": "INSERT INTO biz.producers(name_ko) VALUES (%s) ON CONFLICT (name_ko) DO NOTHING",
    }
    id_lookup = {
        "channel":  "SELECT id FROM biz.channels WHERE code=%s",
        "product":  "SELECT id FROM biz.products WHERE name_ko=%s",
        "tv_show":  "SELECT id FROM biz.tv_shows WHERE name_ko=%s",
        "producer": "SELECT id FROM biz.producers WHERE name_ko=%s",
    }
    for etype, mapping in seen.items():
        for canonical in sorted(set(mapping.values())):
            if etype == "channel":
                conn.execute(inserts[etype], (canonical, canonical))
            else:
                conn.execute(inserts[etype], (canonical,))
        for variant, canonical in mapping.items():
            if variant != canonical:
                eid = conn.execute(id_lookup[etype], (canonical,)).fetchone()[0]
                insert_alias_checked(
                    conn,
                    AliasBinding(etype, variant, canonical),
                    eid,
                    "excel_import",
                    entered_by,
                )
    return seen


def load(conn, rows, ppl_payments, checklist, entered_by) -> LoadReport:
    rep = LoadReport()
    seen = _ensure_entities(conn, rows, checklist, entered_by)

    # PPL 지급 요약: one amount per pay_month (the table's unique key). A second
    # amount for a month -- a repeated month row in the sheet, or a month the
    # database already holds -- is not loaded; the first amount stays. Whether
    # such amounts should add up is not settled, so a DIFFERING one is a loud
    # warning, never a silent drop (parity with the PPL금액 divergence below).
    first_payment: dict = {}
    for month, amount in ppl_payments:
        if month in first_payment:
            if amount != first_payment[month]:
                rep.warnings.append((
                    "PPL 지급 요약",
                    f"PPL 지급액 불일치 (divergent): {month:%Y-%m} 최초 값 "
                    f"{first_payment[month]} 유지, 같은 달의 다른 값 {amount} 무시됨"))
            continue
        first_payment[month] = amount
        inserted = conn.execute(
            """INSERT INTO biz.ppl_payments(pay_month, amount, source, source_ref, entered_by)
               VALUES (%s,%s,'excel_import','PPL 지급 요약',%s) ON CONFLICT (pay_month) DO NOTHING
               RETURNING id""",
            (month, amount, entered_by),
        ).fetchone()
        if inserted is None:
            existing = conn.execute(
                "SELECT amount, source FROM biz.ppl_payments WHERE pay_month = %s",
                (month,),
            ).fetchone()
            if existing is not None and existing[0] != amount:
                rep.warnings.append((
                    "PPL 지급 요약",
                    f"PPL 지급액 불일치 (divergent): {month:%Y-%m} 이미 기록된 값 "
                    f"{existing[0]} (source={existing[1]}) 유지, 워크북 값 {amount} "
                    f"무시됨"))

    # (row, slot_id) for every successfully-inserted slot that carries PPL
    # signal -- deferred so placements/allocations can be resolved across the
    # whole group (Finding 3: the package PPL금액 may sit on the FIRST row of a
    # merged-cell group while PPL안분비용 appears on EVERY row, so an
    # allocation must not be gated on same-row amount presence).
    ppl_rows: list[tuple] = []
    for r in rows:
        if not r.weekday_ok:
            rep.rejects.append((r.source_ref, "요일 불일치 (데이터 손상 의심)"))
            continue
        # Finding 3 (3): a blank 홈사 (channel) cell must reject cleanly with the
        # row's source_ref -- never a bare KeyError that aborts the whole
        # one-transaction import. record_slot needs a channel_code.
        if not r.channel_raw or r.channel_raw not in seen["channel"]:
            rep.rejects.append((r.source_ref, "홈사(채널) 셀이 비어 있음 — 슬롯 생성 불가"))
            continue
        slot_payload = {
            "broadcast_date": r.broadcast_date.isoformat(),
            "start_time": r.start_time.isoformat() if r.start_time else None,
            "channel_code": seen["channel"][r.channel_raw],
            "product_name_ko": seen["product"][r.product_raw],
            # blank 수수료형태 = 미정 (unsettled deal, ADR-005) -> NULL, never ''
            "commission_model": r.commission_model or None,
            "sale_price": r.sale_price, "commission_rate": r.commission_rate,
            "vendor_fee_rate": r.vendor_fee_rate, "set_cost": r.set_cost,
            "fixed_fee": r.fixed_fee,
            "target_amount": r.target_amount, "target_qty": r.target_qty,
            "source": "excel_import", "source_ref": r.source_ref, "entered_by": entered_by,
        }
        res = conn.execute("SELECT biz._record_slot_trusted(%s::jsonb)",
                           (json.dumps(slot_payload, ensure_ascii=False),)).fetchone()[0]
        slot_id = res["id"]
        rep.slots_inserted += 1
        rep.warnings += [(r.source_ref, w) for w in res["warnings"]]

        if r.gross_amount is not None and r.net_amount is not None:
            res2 = conn.execute("SELECT biz._record_result_trusted(%s::jsonb)", (json.dumps({
                "slot_id": slot_id, "stage": "provisional",
                "gross_amount": r.gross_amount, "net_amount": r.net_amount,
                "source": "excel_import", "source_ref": r.source_ref, "entered_by": entered_by,
            }),)).fetchone()[0]
            rep.results_inserted += 1
            rep.warnings += [(r.source_ref, w) for w in res2["warnings"]]

        # A row participates in PPL if it names a show AND carries either a
        # placement amount OR an allocation (decoupled -- Finding 3 (1)).
        if r.ppl_show_raw and (r.ppl_amount or r.ppl_allocated):
            ppl_rows.append((r, slot_id))

    # --- Pass 1: materialize placements from any row carrying a PPL금액;
    # record a loud divergence warning when a later mention of the same group
    # disagrees on the amount (Finding 3 (2)); first mention still wins. ---
    placement_ids: dict[tuple, int] = {}
    placement_amounts: dict[tuple, int] = {}
    for r, _slot_id in ppl_rows:
        if not r.ppl_amount:
            continue
        key = _placement_key(r, seen)
        if key not in placement_ids:
            show, producer, month = key
            placement_ids[key] = conn.execute(
                """INSERT INTO biz.ppl_placements(tv_show_id, producer_id, amount, period_month, source, source_ref, entered_by)
                   VALUES ((SELECT id FROM biz.tv_shows WHERE name_ko=%s),
                           (SELECT id FROM biz.producers WHERE name_ko=%s),
                           %s,%s,'excel_import',%s,%s) RETURNING id""",
                (show, producer, r.ppl_amount, month, r.source_ref, entered_by),
            ).fetchone()[0]
            placement_amounts[key] = int(r.ppl_amount)
        elif int(r.ppl_amount) != placement_amounts[key]:
            rep.warnings.append((
                r.source_ref,
                f"PPL금액 불일치 (divergent): 최초 반영값 {placement_amounts[key]} 유지, "
                f"이 행 값 {int(r.ppl_amount)} 무시됨 — show={key[0]!r} producer={key[1]!r} "
                f"month={key[2].isoformat()}"))

    # --- Pass 2: insert every allocation, independent of same-row amount.
    # An allocation whose group never materialized a placement is an ORPHAN:
    # it must be loud (reject with source_ref), never a silent drop that would
    # mask operating_profit at reconciliation (Finding 3 (1)). ---
    for r, slot_id in ppl_rows:
        if not r.ppl_allocated:
            continue
        key = _placement_key(r, seen)
        placement_id = placement_ids.get(key)
        if placement_id is None:
            rep.rejects.append((
                r.source_ref,
                f"PPL 안분비용은 있으나 대응하는 PPL금액(placement)이 어느 행에도 없음 — "
                f"show={key[0]!r} producer={key[1]!r} month={key[2].isoformat()}"))
            continue
        conn.execute(
            """INSERT INTO biz.ppl_allocations(placement_id, slot_id, amount, method, method_reason, source, source_ref, entered_by)
               VALUES (%s,%s,%s,'manual','워크북 안분값 이관','excel_import',%s,%s)
               ON CONFLICT (placement_id, slot_id) DO NOTHING""",
            (placement_id, slot_id, r.ppl_allocated, r.source_ref, entered_by),
        )
    return rep


def _placement_key(r, seen):
    """(canonical show, canonical producer|None, period_month) — the
    ppl_placements dedup key (matches the existing (show, producer, month)
    grouping)."""
    show = seen["tv_show"][r.ppl_show_raw]
    producer = seen["producer"].get(r.producer_raw)
    month = r.broadcast_date.replace(day=1)
    return (show, producer, month)
