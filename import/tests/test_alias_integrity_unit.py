import pathlib
import sys

import pytest


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


class _Result:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class _Connection:
    def __init__(self, aliases=None, entity_ids=None):
        self.aliases = aliases or {}
        self.entity_ids = entity_ids or {}
        self.canonical_by_id = {
            (entity_type, entity_id): canonical
            for (entity_type, canonical), entity_id in self.entity_ids.items()
        }
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        if "JOIN biz.channels" in sql:
            entity_type = "channel"
        elif "JOIN biz.products" in sql:
            entity_type = "product"
        elif "JOIN biz.tv_shows" in sql:
            entity_type = "tv_show"
        elif "JOIN biz.producers" in sql:
            entity_type = "producer"
        elif "INSERT INTO biz.entity_aliases" in sql:
            entity_type, entity_id, alias, _source, _approved_by = params
            if (entity_type, alias) in self.aliases:
                return _Result()
            canonical = self.canonical_by_id[(entity_type, entity_id)]
            self.aliases[(entity_type, alias)] = (entity_id, canonical)
            return _Result()
        elif "SELECT id FROM biz.channels" in sql:
            return _Result((self.entity_ids[("channel", params[0])],))
        elif "SELECT id FROM biz.products" in sql:
            return _Result((self.entity_ids[("product", params[0])],))
        elif "SELECT id FROM biz.tv_shows" in sql:
            return _Result((self.entity_ids[("tv_show", params[0])],))
        elif "SELECT id FROM biz.producers" in sql:
            return _Result((self.entity_ids[("producer", params[0])],))
        elif "SELECT biz.resolve_channel" in sql:
            return _Result((self.entity_ids[("channel", params[0])],))
        else:
            return _Result()
        return _Result(self.aliases.get((entity_type, params[0])))


def test_validate_alias_plan_accepts_absent_and_same_but_rejects_conflict():
    from alias_integrity import (
        AliasBinding,
        AliasConflict,
        AliasConflictError,
        validate_alias_plan,
    )

    conn = _Connection({("channel", "별칭하나"): (7, "채널갑")})

    validate_alias_plan(conn, [AliasBinding("channel", "없는별칭", "채널갑")])
    validate_alias_plan(conn, [AliasBinding("channel", "별칭하나", "채널갑")])

    with pytest.raises(AliasConflictError) as raised:
        validate_alias_plan(
            conn,
            [AliasBinding("channel", "별칭하나", "채널을")],
        )

    assert raised.value.conflicts == (
        AliasConflict("channel", "별칭하나", 7, "채널갑", "채널을"),
    )


def test_validate_alias_plan_aggregates_every_contradiction():
    from alias_integrity import AliasBinding, AliasConflictError, validate_alias_plan

    conn = _Connection({
        ("channel", "별칭하나"): (7, "채널갑"),
        ("product", "제품별칭"): (8, "제품갑"),
    })
    bindings = [
        AliasBinding("channel", "별칭하나", "채널을"),
        AliasBinding("product", "제품별칭", "제품을"),
    ]

    with pytest.raises(AliasConflictError) as raised:
        validate_alias_plan(conn, bindings)

    assert [conflict.entity_type for conflict in raised.value.conflicts] == [
        "channel",
        "product",
    ]
    assert len([sql for sql, _ in conn.calls if sql.lstrip().startswith("SELECT")]) == 2


def test_insert_alias_checked_re_reads_authoritative_target_after_insert():
    from alias_integrity import AliasBinding, insert_alias_checked

    binding = AliasBinding("tv_show", "쇼별칭", "쇼갑")
    conn = _Connection({("tv_show", "쇼별칭"): (9, "쇼갑")})

    insert_alias_checked(conn, binding, 9, "excel_import", "합성승인자")

    assert "INSERT INTO biz.entity_aliases" in conn.calls[0][0]
    assert "ON CONFLICT (entity_type, alias) DO NOTHING" in conn.calls[0][0]
    assert conn.calls[0][1] == (
        "tv_show",
        9,
        "쇼별칭",
        "excel_import",
        "합성승인자",
    )
    assert "JOIN biz.tv_shows" in conn.calls[1][0]
    assert conn.calls[1][1] == ("쇼별칭",)


def test_insert_alias_checked_rejects_conflicting_race_target():
    from alias_integrity import AliasBinding, AliasConflictError, insert_alias_checked

    binding = AliasBinding("producer", "제작별칭", "제작을")
    conn = _Connection({("producer", "제작별칭"): (12, "제작갑")})

    with pytest.raises(AliasConflictError) as raised:
        insert_alias_checked(conn, binding, 13, "agency_excel_import", "합성승인자")

    assert raised.value.conflicts[0].existing_entity_id == 12
    assert raised.value.conflicts[0].existing_canonical == "제작갑"
    assert raised.value.conflicts[0].proposed_canonical == "제작을"


def test_unknown_entity_type_fails_before_query():
    from alias_integrity import AliasBinding, validate_alias_plan

    conn = _Connection()
    with pytest.raises(ValueError, match="unknown entity_type"):
        validate_alias_plan(conn, [AliasBinding("unknown", "별칭", "표준")])
    assert conn.calls == []


@pytest.mark.parametrize("lane", ["internal", "agency"])
def test_each_loader_preflights_every_alias_before_first_canonical_insert(lane):
    from types import SimpleNamespace

    from propose_merges import MergeRow

    row = SimpleNamespace(
        channel_raw="채널별칭",
        product_raw="제품별칭",
        item_raw="제품별칭",
        family="합성제품군",
        ppl_show_raw=None,
        producer_raw=None,
        agency_raw=None,
        company_raw=None,
    )
    checklist = [
        MergeRow("channel", "채널갑", "채널별칭", decision="MERGE"),
        MergeRow("product", "제품갑", "제품별칭", decision="MERGE"),
    ]
    conn = _Connection(entity_ids={
        ("channel", "채널갑"): 7,
        ("product", "제품갑"): 8,
    })

    if lane == "internal":
        from load_staging import _ensure_entities

        _ensure_entities(conn, [row], checklist, "합성승인자")
    else:
        from load_agency import _ensure_entities

        _ensure_entities(conn, [row], checklist, "합성승인자")

    first_insert = next(
        index
        for index, (sql, _params) in enumerate(conn.calls)
        if sql.lstrip().startswith("INSERT")
    )
    preflight = conn.calls[:first_insert]
    assert len(preflight) == 2
    assert all("FROM biz.entity_aliases" in sql for sql, _params in preflight)
    assert conn.aliases == {
        ("channel", "채널별칭"): (7, "채널갑"),
        ("product", "제품별칭"): (8, "제품갑"),
    }
