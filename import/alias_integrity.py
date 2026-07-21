"""Fail-closed validation for owner-approved entity alias bindings."""
from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Iterator


@dataclasses.dataclass(frozen=True)
class AliasBinding:
    entity_type: str
    alias: str
    canonical: str


@dataclasses.dataclass(frozen=True)
class AliasConflict:
    entity_type: str
    alias: str
    existing_entity_id: int
    existing_canonical: str
    proposed_canonical: str


class AliasConflictError(ValueError):
    def __init__(self, conflicts: Iterable[AliasConflict]):
        self.conflicts = tuple(conflicts)
        details = "; ".join(
            f"{conflict.entity_type}:{conflict.alias} "
            f"existing={conflict.existing_entity_id}:{conflict.existing_canonical} "
            f"proposed={conflict.proposed_canonical}"
            for conflict in self.conflicts
        )
        super().__init__(f"contradictory alias bindings: {details}")


def _lookup_alias(conn, binding: AliasBinding):
    # Keep the literal set inside the scanner's function-local closed flow;
    # moving it to module scope makes the execute argument unclassifiable.
    alias_lookups = {
        "channel": """SELECT a.entity_id, c.code
                    FROM biz.entity_aliases a
                    JOIN biz.channels c ON c.id = a.entity_id
                   WHERE a.entity_type = 'channel' AND a.alias = %s""",
        "product": """SELECT a.entity_id, p.name_ko
                    FROM biz.entity_aliases a
                    JOIN biz.products p ON p.id = a.entity_id
                   WHERE a.entity_type = 'product' AND a.alias = %s""",
        "tv_show": """SELECT a.entity_id, s.name_ko
                    FROM biz.entity_aliases a
                    JOIN biz.tv_shows s ON s.id = a.entity_id
                   WHERE a.entity_type = 'tv_show' AND a.alias = %s""",
        "producer": """SELECT a.entity_id, p.name_ko
                    FROM biz.entity_aliases a
                    JOIN biz.producers p ON p.id = a.entity_id
                   WHERE a.entity_type = 'producer' AND a.alias = %s""",
    }
    try:
        query = alias_lookups[binding.entity_type]
    except KeyError as exc:
        raise ValueError(f"unknown entity_type: {binding.entity_type}") from exc
    return conn.execute(query, (binding.alias,)).fetchone()


def find_alias_conflicts(
    conn, bindings: Iterable[AliasBinding]
) -> Iterator[AliasConflict]:
    for binding in bindings:
        existing = _lookup_alias(conn, binding)
        if existing is None:
            continue
        entity_id, canonical = existing
        if canonical != binding.canonical:
            yield AliasConflict(
                binding.entity_type,
                binding.alias,
                entity_id,
                canonical,
                binding.canonical,
            )


def validate_alias_plan(conn, bindings: Iterable[AliasBinding]) -> None:
    conflicts = tuple(find_alias_conflicts(conn, bindings))
    if conflicts:
        raise AliasConflictError(conflicts)


def insert_alias_if_absent(
    conn,
    binding: AliasBinding,
    entity_id: int,
    source: str,
    approved_by: str,
) -> None:
    conn.execute(
        """INSERT INTO biz.entity_aliases(
               entity_type, entity_id, alias, source, approved_by
           ) VALUES (%s,%s,%s,%s,%s)
           ON CONFLICT (entity_type, alias) DO NOTHING""",
        (binding.entity_type, entity_id, binding.alias, source, approved_by),
    )


def assert_alias_target(conn, binding: AliasBinding, entity_id: int) -> None:
    existing = _lookup_alias(conn, binding)
    if existing is not None and existing == (entity_id, binding.canonical):
        return
    existing_id, canonical = existing or (-1, "<missing>")
    raise AliasConflictError((
        AliasConflict(
            binding.entity_type,
            binding.alias,
            existing_id,
            canonical,
            binding.canonical,
        ),
    ))


def insert_alias_checked(
    conn,
    binding: AliasBinding,
    entity_id: int,
    source: str,
    approved_by: str,
) -> None:
    insert_alias_if_absent(conn, binding, entity_id, source, approved_by)
    assert_alias_target(conn, binding, entity_id)
