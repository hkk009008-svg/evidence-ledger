import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from propose_merges import propose, read_checklist, write_checklist  # noqa: E402
import make_fixture  # noqa: E402
from parse_workbook import parse  # noqa: E402


@pytest.fixture(scope="module")
def rows(tmp_path_factory):
    p = tmp_path_factory.mktemp("wb") / "fixture.xlsx"
    make_fixture.build(p)
    return parse(p, year=2026).rows


def test_show_spelling_variants_grouped(rows):
    merges = propose(rows)
    shows = [m for m in merges if m.entity_type == "tv_show"]
    variants = {m.variant for m in shows}
    assert "잘살면좋자나" in variants and "잘살면 좋잖아" in variants
    canon = {m.canonical_suggestion for m in shows if m.variant in ("잘살면좋자나", "잘살면 좋잖아")}
    assert len(canon) == 1  # both point at the same suggested canonical


def test_producer_variants_grouped(rows):
    merges = propose(rows)
    producers = {m.variant: m.canonical_suggestion for m in merges if m.entity_type == "producer"}
    assert producers.get("488") == producers.get("488스튜디오")


def test_checklist_roundtrip_requires_decisions(rows, tmp_path):
    merges = propose(rows)
    path = tmp_path / "merges.csv"
    write_checklist(merges, path)
    with pytest.raises(ValueError, match="decision"):
        read_checklist(path)          # blank decisions → refuse
    # owner stand-in: decide everything, rewrite, reload
    for m in merges:
        m.decision = "MERGE" if m.note != "단독" else "KEEP"
    write_checklist(merges, path)
    decided = read_checklist(path)
    assert decided and all(m.decision in ("MERGE", "KEEP") for m in decided)
