"""Hermetic unit tests (no DB) for the pre-write checklist-coverage guard.

Memorializes two real incidents (2026-07-07): a NEW workbook (entity_type, raw)
variant absent from the owner-signed checklist, and a CRLF-corrupted checklist
field that stopped byte-matching the parser's LF output. Both silently became
their own canonical entity at signed import before this guard. Coverage is
byte-exact string equality — the CRLF case must be CAUGHT, not normalized away.

All data here is SYNTHETIC (R-DATA): no real show/channel/producer names.
Import style mirrors the hermetic file import/tests/test_load_agency_unit.py.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from load_agency import agency_entity_pairs  # noqa: E402
from load_staging import entity_pairs, uncovered_variants  # noqa: E402
from propose_merges import MergeRow  # noqa: E402


# ---------------------------------------------------------------------------
# Minimal synthetic rows: only the fields the pair enumerators read.
# ---------------------------------------------------------------------------

class _InternalRow:
    def __init__(self, channel_raw="", product_raw="", ppl_show_raw="",
                 producer_raw=""):
        self.channel_raw = channel_raw
        self.product_raw = product_raw
        self.ppl_show_raw = ppl_show_raw
        self.producer_raw = producer_raw


class _AgencyRow:
    def __init__(self, channel_raw=None, item_raw=None, family="가족A",
                 ppl_show_raw=None, agency_raw=None, company_raw=None):
        self.channel_raw = channel_raw
        self.item_raw = item_raw
        self.family = family
        self.ppl_show_raw = ppl_show_raw
        self.agency_raw = agency_raw
        self.company_raw = company_raw


def _merge(entity_type, variant, decision="MERGE", canonical=None):
    return MergeRow(entity_type, canonical or variant, variant, decision=decision)


# ---------------------------------------------------------------------------
# uncovered_variants — coverage semantics
# ---------------------------------------------------------------------------

def test_uncovered_variants_flags_pair_absent_from_checklist():
    pairs = [("channel", "채널갑"), ("product", "제품을")]
    checklist = [_merge("channel", "채널갑")]        # product 제품을 uncovered
    assert uncovered_variants(pairs, checklist) == [("product", "제품을")]


def test_uncovered_variants_merge_row_covers_its_pair():
    pairs = [("tv_show", "쇼하나")]
    checklist = [_merge("tv_show", "쇼하나", decision="MERGE", canonical="쇼")]
    assert uncovered_variants(pairs, checklist) == []


def test_uncovered_variants_keep_row_covers_its_pair():
    # a decided KEEP row covers just as a MERGE row does
    pairs = [("producer", "제작갑")]
    checklist = [_merge("producer", "제작갑", decision="KEEP")]
    assert uncovered_variants(pairs, checklist) == []


def test_uncovered_variants_result_is_sorted_and_deduped():
    pairs = [("product", "을"), ("channel", "갑"), ("product", "을"),
             ("channel", "갑"), ("product", "가")]
    assert uncovered_variants(pairs, []) == [
        ("channel", "갑"), ("product", "가"), ("product", "을")]


def test_uncovered_variants_matching_is_byte_exact_crlf_incident():
    """The CRLF incident (2026-07-07): the checklist field carried an embedded
    \\r (CRLF-corrupted CSV) while the parser emits LF-clean values, so the
    strings no longer byte-matched and the variant silently became its own
    canonical. Byte-exact equality must CATCH this — SYNTHETIC names only."""
    row_variant = "채널값"                    # parser output: no carriage return
    checklist_variant = "채널값\r"             # CRLF-corrupted checklist field
    pairs = [("channel", row_variant)]
    checklist = [_merge("channel", checklist_variant, decision="KEEP")]
    # the \r-bearing checklist row does NOT cover the clean parser value
    assert uncovered_variants(pairs, checklist) == [("channel", "채널값")]


def test_uncovered_variants_extra_inert_checklist_rows_are_fine():
    # one-directional: a checklist variant no longer occurring is inert
    pairs = [("channel", "채널갑")]
    checklist = [_merge("channel", "채널갑"), _merge("channel", "사라진채널")]
    assert uncovered_variants(pairs, checklist) == []


# ---------------------------------------------------------------------------
# entity_pairs — internal-lane enumeration
# ---------------------------------------------------------------------------

def test_entity_pairs_enumerates_four_fields_when_truthy():
    rows = [_InternalRow(channel_raw="채널갑", product_raw="제품을",
                         ppl_show_raw="쇼하나", producer_raw="제작갑")]
    assert set(entity_pairs(rows)) == {
        ("channel", "채널갑"), ("product", "제품을"),
        ("tv_show", "쇼하나"), ("producer", "제작갑")}


def test_entity_pairs_skips_falsy_raw():
    rows = [_InternalRow(channel_raw="채널갑", product_raw="",
                         ppl_show_raw="", producer_raw="제작갑")]
    assert set(entity_pairs(rows)) == {
        ("channel", "채널갑"), ("producer", "제작갑")}


# ---------------------------------------------------------------------------
# agency_entity_pairs — agency-lane enumeration (mirrors _ensure_entities scan)
# ---------------------------------------------------------------------------

def test_agency_entity_pairs_matches_ensure_entities_scan():
    rows = [_AgencyRow(channel_raw="채널갑", item_raw="상품을", family="가족A",
                       ppl_show_raw="쇼하나", agency_raw="대행갑",
                       company_raw="홈사갑")]
    assert set(agency_entity_pairs(rows)) == {
        ("channel", "채널갑"), ("product", "상품을"),
        ("tv_show", "쇼하나"), ("producer", "대행갑"),
        ("channel", "홈사갑")}          # company_raw scanned as a channel spelling


def test_agency_entity_pairs_product_falls_back_to_family():
    # product_of: 아이템 column when present, else the sheet family
    rows = [_AgencyRow(channel_raw="채널갑", item_raw=None, family="가족A",
                       ppl_show_raw="쇼하나", agency_raw="대행갑")]
    pairs = set(agency_entity_pairs(rows))
    assert ("product", "가족A") in pairs        # family fallback
    assert not any(et == "product" and v is None for et, v in pairs)


def test_agency_entity_pairs_skips_falsy_channels_and_company():
    rows = [_AgencyRow(channel_raw=None, item_raw="상품을", family="가족A",
                       ppl_show_raw=None, agency_raw=None, company_raw=None)]
    assert set(agency_entity_pairs(rows)) == {("product", "상품을")}
