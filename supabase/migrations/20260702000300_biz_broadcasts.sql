-- migration 3: 편성(slots) + 결과(results, immutable revisions) (spec §4.1)
create table biz.broadcast_slots (
  id               bigint generated always as identity primary key,
  broadcast_date   date not null,
  start_time       time,
  channel_id       bigint not null references biz.channels(id),
  product_id       bigint not null references biz.products(id),
  commission_model text not null check (commission_model in ('정률','반특','완특','직매입','반반특','정액')),
  sale_price       numeric(14,0) check (sale_price >= 0),
  commission_rate  numeric(7,5) check (commission_rate >= 0),
  vendor_fee_rate  numeric(7,5) check (vendor_fee_rate >= 0),   -- 밴더수수료
  set_cost         numeric(14,2) check (set_cost >= 0),          -- 세트원가
  fixed_fee        numeric(14,0) check (fixed_fee >= 0),         -- 정액비(+)
  target_amount    numeric(16,0) check (target_amount >= 0),     -- 목표금액
  target_qty       numeric(12,2) check (target_qty >= 0),        -- 목표수량
  responsible_ko   text,                                         -- 담당자
  source           text not null check (source in ('form','excel_import')),
  source_ref       text,                                         -- e.g. '방송스케줄!r14'
  entered_by       text not null,
  created_at       timestamptz not null default now()
  -- NO unique(channel, datetime): same-day rebroadcasts are legitimate (spec §4.1 / C-15)
);

create table biz.broadcast_results (
  id            bigint generated always as identity primary key,
  slot_id       bigint not null references biz.broadcast_slots(id),
  stage         text not null check (stage in ('provisional','settled')),
  gross_amount  numeric(16,0) not null check (gross_amount >= 0),  -- 총주문(+)
  net_amount    numeric(16,0) not null check (net_amount >= 0),    -- 순주문(+)
  supersedes_id bigint unique references biz.broadcast_results(id),
  reason        text,
  source        text not null check (source in ('form','excel_import')),
  source_ref    text,
  entered_by    text not null,
  entered_at    timestamptz not null default now(),
  -- corrections must say why (spec §4.1)
  constraint correction_requires_reason check (supersedes_id is null or reason is not null)
);

-- one chain per slot: a second ROOT result for the same slot would give
-- latest_results two heads and double-count P&L (Codex verification finding)
create unique index one_root_result_per_slot
  on biz.broadcast_results(slot_id) where supersedes_id is null;

-- immutability: corrections are NEW revisions, never edits (spec §4.1)
create or replace function biz.block_mutation() returns trigger
language plpgsql as $$
begin
  raise exception '% on % is forbidden: append a new revision instead (spec §4.1)', tg_op, tg_table_name;
end $$;

create trigger broadcast_results_immutable
  before update or delete on biz.broadcast_results
  for each row execute function biz.block_mutation();

create trigger broadcast_results_no_truncate
  before truncate on biz.broadcast_results
  for each statement execute function biz.block_mutation();

-- a supersede must stay within its slot: cross-slot supersede would silently
-- orphan the target slot in latest_results (review finding, Task 5)
create or replace function biz.enforce_same_slot_supersede() returns trigger
language plpgsql as $$
declare
  target_slot bigint;
begin
  if new.supersedes_id is not null then
    select slot_id into target_slot from biz.broadcast_results where id = new.supersedes_id;
    if target_slot is distinct from new.slot_id then
      raise exception 'cross-slot supersede forbidden: slot % cannot supersede a result of slot %',
        new.slot_id, target_slot;
    end if;
  end if;
  return new;
end $$;

create trigger broadcast_results_same_slot_supersede
  before insert on biz.broadcast_results
  for each row execute function biz.enforce_same_slot_supersede();

-- "latest" = the revision no other revision supersedes (head of chain, spec §4.1)
create view biz.latest_results as
select r.*
from biz.broadcast_results r
where not exists (
  select 1 from biz.broadcast_results s where s.supersedes_id = r.id
);
