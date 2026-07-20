create or replace view biz.slot_pnl with (security_invoker=true) as
with alloc as (
  select slot_id,
         sum(amount) filter (
           where source in ('form','excel_import')
         ) as ppl_allocated,
         sum(amount) filter (
           where source = 'agency_excel_import'
         ) as agency_ppl_allocated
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
  r.gross_amount::numeric / nullif(s.target_amount, 0)
                                           as achievement_rate,
  r.net_amount::numeric / nullif(r.gross_amount, 0)
                                           as conversion_rate,
  r.net_amount * s.commission_rate          as commission_revenue,
  (r.net_amount * s.commission_rate)
    - coalesce(s.fixed_fee, 0)
    - coalesce(a.ppl_allocated, 0)
    - ((r.net_amount::numeric / nullif(s.sale_price,0))
       * coalesce(s.set_cost, 0))
    - (r.net_amount * coalesce(s.vendor_fee_rate, 0))
                                           as operating_profit,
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
  end                                      as bep_ratio,
  s.source                                 as slot_source,
  s.entered_by                             as slot_entered_by,
  r.source                                 as result_source,
  r.entered_by                             as result_entered_by,
  a.agency_ppl_allocated
from biz.broadcast_slots s
join biz.channels c on c.id = s.channel_id
join biz.products p on p.id = s.product_id
left join biz.latest_results r on r.slot_id = s.id
left join alloc a on a.slot_id = s.id;

create or replace view biz.ppl_monthly with (security_invoker=true) as
with alloc as (
  select date_trunc('month', s.broadcast_date)::date as month,
         sum(al.amount) filter (
           where al.source in ('form','excel_import')
         ) as alloc_total,
         sum(al.amount) filter (
           where al.source = 'agency_excel_import'
         ) as agency_alloc_total
  from biz.ppl_allocations al
  join biz.broadcast_slots s on s.id = al.slot_id
  group by 1
)
select
  coalesce(pp.pay_month, alloc.month) as month,
  coalesce(pp.amount, 0) as paid_total,
  coalesce(alloc.alloc_total, 0) as alloc_total,
  coalesce(pp.amount, 0) - coalesce(alloc.alloc_total, 0) as diff,
  coalesce(alloc.agency_alloc_total, 0) as agency_alloc_total
from biz.ppl_payments pp
full outer join alloc on alloc.month = pp.pay_month;

revoke all on biz.slot_pnl,biz.ppl_monthly from public,anon,authenticated;
grant select on biz.slot_pnl,biz.ppl_monthly to authenticated;
