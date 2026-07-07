-- migration: allow NULL commission_model on broadcast_slots (owner decision 2026-07-07, ADR-005)
-- The internal workbook is also a forward schedule: rows for upcoming
-- broadcasts (2026-07-09..07-30 at adjudication time) have a blank
-- 수수료형태 because the deal is not settled yet (15 rows), plus one past
-- zero-order slot (16 of 437). NULL = 미정, same NULL-loud doctrine as the
-- 정액 P&L decision (T14 item 4): record the unknown, never invent a value
-- and never drop the row. Known-model strings are still enforced; the loader
-- maps blank cells to NULL (import/load_staging.py).
alter table biz.broadcast_slots
  alter column commission_model drop not null;

alter table biz.broadcast_slots
  drop constraint broadcast_slots_commission_model_check;

alter table biz.broadcast_slots
  add constraint broadcast_slots_commission_model_check
  check (commission_model is null
         or commission_model in ('정률','반특','완특','직매입','반반특','정액'));

comment on column biz.broadcast_slots.commission_model is
  '수수료형태. NULL = 미정 (편성 확정 전 스케줄 행 — 계약 조건 미확정) (ADR-005, owner 2026-07-07)';
