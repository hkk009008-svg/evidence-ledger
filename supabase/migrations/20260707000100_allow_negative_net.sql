-- migration: allow negative net_amount on broadcast_results (owner decision 2026-07-07, ADR-004)
-- The 2026 internal workbook records rows where 순주문(net) is negative with
-- positive 총주문(gross): cancellations/returns from earlier broadcasts are
-- netted against a later date's figures (16 of 437 rows, 2026-02..2026-04).
-- The original column check (net_amount >= 0) encoded a schema-side assumption
-- the owner's accounting does not share — record reality instead of rejecting it.
-- gross_amount >= 0 (its own separate check) is unchanged; NOT NULL is unchanged.
alter table biz.broadcast_results
  drop constraint broadcast_results_net_amount_check;

comment on column biz.broadcast_results.net_amount is
  '순주문(KRW). 음수 허용 — 이전 방송 반품/취소가 이후 날짜 행에 순액 반영되는 실데이터 패턴 (ADR-004, owner 2026-07-07)';
