from __future__ import annotations

import argparse
import json
import pathlib
import uuid
from typing import Callable, Sequence

import psycopg

SYNTHETIC_MEMBER_ID = "11111111-1111-4111-8111-111111111111"
INPUT_KEYS = {"schema_version", "member_id", "evaluation_batch_id"}


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic-fixture", action="store_true")
    source.add_argument("--input", type=pathlib.Path)
    return parser.parse_args(argv)


def _binding(args: argparse.Namespace, conn) -> tuple[str, int]:
    if args.synthetic_fixture:
        row = conn.execute(
            """select id from decision.evaluation_batches
                where created_by=%s order by created_at desc,id desc limit 1""",
            (SYNTHETIC_MEMBER_ID,),
        ).fetchone()
        if row is None:
            raise SystemExit("synthetic evaluation batch not found")
        return SYNTHETIC_MEMBER_ID, row[0]
    try:
        value = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise SystemExit("invalid measurement input") from error
    if not isinstance(value, dict) or set(value) != INPUT_KEYS or \
            value["schema_version"] != 1 or \
            not isinstance(value["member_id"], str) or \
            isinstance(value["evaluation_batch_id"], bool) or \
            not isinstance(value["evaluation_batch_id"], int) or \
            value["evaluation_batch_id"] <= 0:
        raise SystemExit("invalid measurement input")
    try:
        member_id = str(uuid.UUID(value["member_id"]))
    except ValueError as error:
        raise SystemExit("invalid measurement input") from error
    return member_id, value["evaluation_batch_id"]


def measure(conn, member_id: str, batch_id: int) -> dict:
    row = conn.execute(
        """select b.contract_version,b.id,b.formula_version_id,b.risk_policy_id,
                  b.policy_activation_id,decision._ppl_utc(b.decision_cutoff_at),
                  b.snapshot_hash_contract,b.snapshot_sha256,b.input_snapshot,
                  coalesce((
                    select jsonb_agg(decision._ppl_offer_item(e.id)
                                     order by o.option_key,e.offer_revision_id)
                      from decision.offer_evaluations e
                      join biz.ppl_offer_options o on o.id=e.option_id
                     where e.evaluation_batch_id=b.id
                  ),'[]'::jsonb)
             from decision.evaluation_batches b
            where b.id=%s and b.created_by=%s""",
        (batch_id, member_id),
    ).fetchone()
    if row is None:
        raise SystemExit("evaluation batch not found")
    return {
        "contract_version": row[0], "evaluation_batch_id": row[1],
        "formula_version_id": row[2], "risk_policy_id": row[3],
        "policy_activation_id": row[4], "decision_cutoff_at": row[5],
        "snapshot_hash_contract": row[6], "snapshot_sha256": row[7],
        "exact_inputs": row[8], "persisted_results": row[9],
    }


def main(
        argv: Sequence[str] | None = None,
        connect: Callable[..., object] = psycopg.connect) -> int:
    args = _arguments(argv)
    with connect(args.dsn, autocommit=True) as conn:
        member_id, batch_id = _binding(args, conn)
        output = measure(conn, member_id, batch_id)
    print(json.dumps(
        output, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
