-- migration: slot_pnl provenance projection (T14 item 7, owner decision 2026-07-04)
-- Spec §4.1 wants source/entered_by provenance visible on the broadcast detail
-- screen; the view did not project those columns. Both base tables carry them
-- (broadcast_slots.source/entered_by, broadcast_results.source/entered_by), so
-- project BOTH under distinct snake_case names: slot_* from the slot row,
-- result_* from the latest result revision (head of the supersede chain).
-- CREATE OR REPLACE VIEW keeps existing columns' names/types/positions and only
-- APPENDS — formulas below are byte-identical to 20260702000500_biz_metric_views.sql
-- (formula changes remain parity-gated per that migration's header).
create or replace view biz.slot_pnl as
with alloc as (
  select slot_id, sum(amount) as ppl_allocated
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
  -- 영업이익 (hypothesis; see 20260702000500 header)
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
  -- provenance (spec §4.1 / T14 item 7): who entered this and via which lane —
  -- slot row vs latest result revision, NULL result_* for planned slots
  s.source                               as slot_source,
  s.entered_by                           as slot_entered_by,
  r.source                               as result_source,
  r.entered_by                           as result_entered_by
from biz.broadcast_slots s
join biz.channels c on c.id = s.channel_id
join biz.products p on p.id = s.product_id
left join biz.latest_results r on r.slot_id = s.id
left join alloc a on a.slot_id = s.id;
