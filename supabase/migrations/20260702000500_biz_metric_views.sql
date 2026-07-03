-- migration 5: derived metrics — VIEWS ONLY, single formula source (spec §4.1)
-- FORMULA STATUS: initial hypothesis pending import parity adjudication (spec §9.4).
-- Any change to these formulas after parity review is a new migration + test update.
-- KNOWN HYPOTHESIS LIMITS (resolve at parity, Task 14):
--   * 정액 slots: commission_rate is NULL → commission_revenue/operating_profit NULL
--     (their commission lives in fixed_fee; workbook parity decides the real formula).
--   * ppl_monthly compares air-month (allocations) to pay-month (payments): a nonzero
--     diff can be payment-timing lag, not a data error — owner adjudicates semantics.

create view biz.slot_pnl as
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
  -- 영업이익 (hypothesis; see header)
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
  end                                                            as bep_ratio
from biz.broadcast_slots s
join biz.channels c on c.id = s.channel_id
join biz.products p on p.id = s.product_id
left join biz.latest_results r on r.slot_id = s.id
left join alloc a on a.slot_id = s.id;

-- 월별 PPL: 지급(요약 sheet) vs 안분(배분 합) — the cross-sheet reconciliation, derived
create view biz.ppl_monthly as
with alloc as (
  select date_trunc('month', s.broadcast_date)::date as month, sum(al.amount) as alloc_total
  from biz.ppl_allocations al
  join biz.broadcast_slots s on s.id = al.slot_id
  group by 1
)
select
  coalesce(pp.pay_month, alloc.month)          as month,
  coalesce(pp.amount, 0)                       as paid_total,
  coalesce(alloc.alloc_total, 0)               as alloc_total,
  coalesce(pp.amount, 0) - coalesce(alloc.alloc_total, 0) as diff
from biz.ppl_payments pp
full outer join alloc on alloc.month = pp.pay_month;
