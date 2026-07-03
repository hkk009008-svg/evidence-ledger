-- migration 10: source-aware P&L views — cross-lane double-count guard
-- (T14 item 6 build review round 1, 2026-07-04; decision recorded as ADR-002).
--
-- Migration 9 made the agency lane (source='agency_excel_import') a SECOND
-- writer into biz.ppl_allocations, deliberately linking to the SAME
-- internal-lane broadcast_slots — that linkage is the lane's whole point.
-- But the agency workbook is a second, independent EVIDENCE source for the
-- same real-world PPL cost the internal lane already models
-- (docs/data-sources/2026-07-03-agency-schedule-analysis.md §6 frames its use
-- as cross-source RECONCILIATION). With migration 5's undiscriminated
-- sum(amount), loading both lanes into one DB would double-subtract PPL from
-- operating_profit on every doubly-allocated slot and make ppl_monthly's
-- paid-vs-alloc diff meaningless.
--
-- Decision (ADR-002): P&L arithmetic counts INTERNAL-lane allocations only
-- (source <> 'agency_excel_import' — the formulas' effective meaning before
-- the agency source existed); agency-lane sums surface as separate
-- reconciliation columns (agency_ppl_allocated / agency_alloc_total) appended
-- to the same views. Dual-loading both lanes is therefore SAFE by
-- construction: no view arithmetic ever adds the two sources together.
--
-- FORMULA STATUS unchanged from migration 5 (spec §9.4 hypotheses pending
-- parity adjudication): this migration pins the formulas' pre-agency
-- semantics and appends columns. CREATE OR REPLACE VIEW keeps every existing
-- column (name/type/order) and preserves grants (migration 8).

create or replace view biz.slot_pnl as
with alloc as (
  select slot_id,
         sum(amount) filter (where source <> 'agency_excel_import') as ppl_allocated,
         sum(amount) filter (where source =  'agency_excel_import') as agency_ppl_allocated
  from biz.ppl_allocations
  group by slot_id
)
select
  s.id                                   as slot_id,
  s.broadcast_date,
  s.start_time,
  c.code                                 as channel_code,
  c.name_ko                              as channel_name_ko,
  p.name_ko                              as product_name_ko,
  s.commission_model,
  s.sale_price,
  s.commission_rate,
  s.target_amount,
  s.target_qty,
  r.stage,
  r.gross_amount,
  r.net_amount,
  a.ppl_allocated,
  -- 달성률
  r.gross_amount::numeric / nullif(s.target_amount, 0)          as achievement_rate,
  -- 전환률
  r.net_amount::numeric  / nullif(r.gross_amount, 0)            as conversion_rate,
  -- 수수료 매출
  r.net_amount * s.commission_rate                              as commission_revenue,
  -- 영업이익 (hypothesis; see migration 5 header)
  (r.net_amount * s.commission_rate)
    - coalesce(s.fixed_fee, 0)
    - coalesce(a.ppl_allocated, 0)
    - ((r.net_amount::numeric / nullif(s.sale_price,0)) * coalesce(s.set_cost, 0))
    - (r.net_amount * coalesce(s.vendor_fee_rate, 0))           as operating_profit,
  -- B.E.P: NET amount needed for zero profit ÷ target (net-basis proxy, parity-gated;
  -- note target_amount is gross-basis — mixed bases pending parity adjudication)
  case
    when s.commission_rate is null or s.commission_rate = 0 then null
    else (
      (coalesce(s.fixed_fee,0) + coalesce(a.ppl_allocated,0))
      / nullif(
          s.commission_rate
          - coalesce(s.vendor_fee_rate,0)
          - (coalesce(s.set_cost,0) / nullif(s.sale_price,0)),
          0)
    ) / nullif(s.target_amount, 0)
  end                                                            as bep_ratio,
  -- 출처 provenance (T14 item 7, migration 20260704000200): CREATE OR REPLACE
  -- may not drop or reorder existing columns, so positions 21-24 are preserved
  -- verbatim here (merge reconciliation: this migration was authored on a
  -- branch that predated 20260704000200; without these four columns the
  -- migration chain errors at apply time).
  s.source                               as slot_source,
  s.entered_by                           as slot_entered_by,
  r.source                               as result_source,
  r.entered_by                           as result_entered_by,
  -- 대행사 대조용: agency-lane claimed cost for the SAME slot (reconciliation
  -- column — never enters the P&L arithmetic above)
  a.agency_ppl_allocated
from biz.broadcast_slots s
join biz.channels c on c.id = s.channel_id
join biz.products p on p.id = s.product_id
left join biz.latest_results r on r.slot_id = s.id
left join alloc a on a.slot_id = s.id;

-- 월별 PPL: 지급(요약 sheet) vs 안분(배분 합) — internal-lane bookkeeping;
-- agency_alloc_total rides along as the cross-source reconciliation column.
create or replace view biz.ppl_monthly as
with alloc as (
  select date_trunc('month', s.broadcast_date)::date as month,
         sum(al.amount) filter (where al.source <> 'agency_excel_import') as alloc_total,
         sum(al.amount) filter (where al.source =  'agency_excel_import') as agency_alloc_total
  from biz.ppl_allocations al
  join biz.broadcast_slots s on s.id = al.slot_id
  group by 1
)
select
  coalesce(pp.pay_month, alloc.month)          as month,
  coalesce(pp.amount, 0)                       as paid_total,
  coalesce(alloc.alloc_total, 0)               as alloc_total,
  coalesce(pp.amount, 0) - coalesce(alloc.alloc_total, 0) as diff,
  coalesce(alloc.agency_alloc_total, 0)        as agency_alloc_total
from biz.ppl_payments pp
full outer join alloc on alloc.month = pp.pay_month;
