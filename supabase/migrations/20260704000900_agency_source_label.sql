-- migration 9: agency-lane evidence-source label (T14 owner decision Q2,
-- 2026-07-04 — recorded in .superpowers/sdd/progress.md T14 entry).
--
-- 루템 is OUR VENDOR/MANUFACTURER; its placement agency shares the 편성 공유
-- schedule workbook — a SECOND, independent evidence source for facts the
-- ledger already models (docs/data-sources/2026-07-03-agency-schedule-analysis.md).
-- Loads from that source are labeled source='agency_excel_import' so
-- provenance always distinguishes internal-workbook facts from agency-claimed
-- facts; the workbook identity (sha256) rides in the import_root evidence.
--
-- Scope: ONLY the tables the agency lane writes — biz.ppl_placements and
-- biz.ppl_allocations. biz.broadcast_slots / biz.broadcast_results /
-- biz.ppl_payments keep their two-value check: the agency lane NEVER writes
-- them (slots come from the internal lane; the agency lane links to them via
-- allocations). biz.entity_aliases.source has no check constraint (free text).

alter table biz.ppl_placements drop constraint ppl_placements_source_check;
alter table biz.ppl_placements add constraint ppl_placements_source_check
  check (source in ('form','excel_import','agency_excel_import'));

alter table biz.ppl_allocations drop constraint ppl_allocations_source_check;
alter table biz.ppl_allocations add constraint ppl_allocations_source_check
  check (source in ('form','excel_import','agency_excel_import'));
