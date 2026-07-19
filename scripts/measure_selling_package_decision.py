#!/usr/bin/env python3
"""Read a sealed selling-package result without recomputing policy inputs."""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Sequence


def _arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Measure one persisted selling-package evaluation batch."
    )
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--evaluation-batch-id", required=True, type=int)
    return parser.parse_args(argv)


def measure(connection, evaluation_batch_id: int) -> dict:
    row = connection.execute(
        """
        select b.id,b.selling_case_id,b.selling_case_revision_id,
               b.formula_version_id,b.risk_policy_id,b.policy_activation_id,
               b.snapshot_sha256,b.winner_package_evaluation_id,
               coalesce((
                 select jsonb_agg(jsonb_build_object(
                   'package_evaluation_id',e.id,
                   'rank',e.rank,
                   'manual_policy_action',e.manual_policy_action)
                   order by e.rank)
                   from decision.selling_package_evaluations e
                  where e.evaluation_batch_id=b.id
               ),'[]'::jsonb)
          from decision.selling_package_evaluation_batches b
         where b.id=%s
        """,
        (evaluation_batch_id,),
    ).fetchone()
    if row is None:
        raise LookupError("evaluation batch not found")
    (
        batch_id,
        selling_case_id,
        selling_case_revision_id,
        formula_version_id,
        risk_policy_id,
        policy_activation_id,
        snapshot_sha256,
        winner_package_evaluation_id,
        persisted_results,
    ) = row
    winner_rows = [
        item for item in persisted_results
        if item["package_evaluation_id"] == winner_package_evaluation_id
    ]
    ranks = [item["rank"] for item in persisted_results]
    return {
        "evaluation_batch_id": batch_id,
        "selling_case_id": selling_case_id,
        "selling_case_revision_id": selling_case_revision_id,
        "formula_version_id": formula_version_id,
        "risk_policy_id": risk_policy_id,
        "policy_activation_id": policy_activation_id,
        "snapshot_sha256": snapshot_sha256,
        "winner_package_evaluation_id": winner_package_evaluation_id,
        "persisted_results": persisted_results,
        "consistency": {
            "contiguous_ranks": ranks == list(range(1, len(ranks) + 1)),
            "winner_resolves_once": (
                not winner_rows if winner_package_evaluation_id is None
                else len(winner_rows) == 1
            ),
        },
    }


def main(
    argv: Sequence[str] | None = None,
    *,
    connect: Callable | None = None,
) -> int:
    args = _arguments(argv)
    if connect is None:
        import psycopg

        connect = psycopg.connect
    with connect(args.dsn) as connection:
        report = measure(connection, args.evaluation_batch_id)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
