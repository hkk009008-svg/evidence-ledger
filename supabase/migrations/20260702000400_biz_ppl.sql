-- migration 4: PPL 계약/지급/안분 (spec §4.1)
create table biz.ppl_placements (
  id                bigint generated always as identity primary key,
  tv_show_id        bigint not null references biz.tv_shows(id),
  producer_id       bigint references biz.producers(id),
  amount            numeric(16,0) not null check (amount >= 0),  -- PPL금액
  period_month      date not null check (period_month = date_trunc('month', period_month)::date),
  payment_status_ko text,                                        -- e.g. '1/15 지급 완'
  source            text not null check (source in ('form','excel_import')),
  source_ref        text,
  entered_by        text not null,
  created_at        timestamptz not null default now()
);

-- 월별 PPL 지급 (PPL 지급 요약 sheet); reconciliation vs allocations is derived, never keyed
create table biz.ppl_payments (
  id         bigint generated always as identity primary key,
  pay_month  date not null unique check (pay_month = date_trunc('month', pay_month)::date),
  amount     numeric(16,0) not null check (amount >= 0),
  source     text not null check (source in ('form','excel_import')),
  source_ref text,
  entered_by text not null,
  created_at timestamptz not null default now()
);

-- PPL 안분: the subjective judgment inside 영업이익, made explicit (spec §4.1 / C-7)
create table biz.ppl_allocations (
  id            bigint generated always as identity primary key,
  placement_id  bigint not null references biz.ppl_placements(id),
  slot_id       bigint not null references biz.broadcast_slots(id),
  amount        numeric(16,0) not null check (amount >= 0),      -- PPL 안분비용
  method        text not null check (method in ('equal_split','revenue_proportional','manual')),
  method_reason text,
  source        text not null check (source in ('form','excel_import')),
  source_ref    text,
  entered_by    text not null,
  created_at    timestamptz not null default now(),
  constraint manual_requires_reason check (method <> 'manual' or method_reason is not null),
  unique (placement_id, slot_id)
);
