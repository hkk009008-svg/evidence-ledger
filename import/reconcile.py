"""Recompute-and-diff: DB-derived metrics vs the workbook's own derived cells (spec §9.4)."""
from __future__ import annotations

import dataclasses


@dataclasses.dataclass
class Diff:
    source_ref: str
    metric: str
    workbook_value: float
    computed_value: float | None   # None: the database could not compute it


METRICS = ["achievement_rate", "conversion_rate", "operating_profit"]


def reconcile(conn, rows, tolerance: float = 0.005) -> list[Diff]:
    diffs: list[Diff] = []
    for r in rows:
        if r.gross_amount is None:
            continue  # planned rows have nothing to reconcile
        db = conn.execute(
            """SELECT p.achievement_rate, p.conversion_rate, p.operating_profit
               FROM biz.slot_pnl p
               JOIN biz.broadcast_slots s ON s.id = p.slot_id
               WHERE s.source_ref = %s""",
            (r.source_ref,),
        ).fetchone()
        if db is None:
            continue  # rejected row
        for metric, computed in zip(METRICS, db):
            wbv = r.derived_cells.get(metric)
            if wbv is None:
                # the workbook claims nothing to check: a blank cell, or an
                # error cell already reported as nonnumeric_derived_cell
                # (대사 제외 by owner ruling)
                continue
            if computed is None:
                # the workbook has a value the database cannot reproduce (a
                # NULL input, a zero divisor): a mismatch, never a silent pass
                diffs.append(Diff(r.source_ref, metric, float(wbv), None))
                continue
            wbv, computed = float(wbv), float(computed)
            denom = max(abs(wbv), abs(computed), 1e-9)
            if abs(wbv - computed) / denom > tolerance:
                diffs.append(Diff(r.source_ref, metric, wbv, computed))
    return diffs
