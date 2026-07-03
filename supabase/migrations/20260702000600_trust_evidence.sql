-- migration 6: evidence ledger, Phase-1 minimal (spec §4.2)
create table trust.evidence (
  id             bigint generated always as identity primary key,
  kind           text not null check (kind in
                   ('import_root','merge_checklist','import_report','reconciliation_report')),
  payload        jsonb not null,
  content_sha256 text not null,
  prev_hash      text,
  chain_hash     text not null,
  created_at     timestamptz not null default now()
);

-- chain AND content hash computed server-side; ALL client-supplied hash values
-- are ignored/overwritten — the chain is bound to the stored payload itself
create or replace function trust.evidence_chain() returns trigger
language plpgsql as $$
declare
  prev text;
begin
  select chain_hash into prev from trust.evidence order by id desc limit 1;
  new.content_sha256 := encode(digest(new.payload::text, 'sha256'), 'hex');
  new.prev_hash  := prev;
  new.chain_hash := encode(digest(coalesce(prev, '') || new.content_sha256, 'sha256'), 'hex');
  return new;
end $$;

create trigger evidence_chain
  before insert on trust.evidence
  for each row execute function trust.evidence_chain();

create or replace function trust.block_mutation() returns trigger
language plpgsql as $$
begin
  raise exception '% on trust.% is forbidden: the ledger is append-only (spec §4.2)', tg_op, tg_table_name;
end $$;

create trigger evidence_append_only
  before update or delete on trust.evidence
  for each row execute function trust.block_mutation();

-- TRUNCATE bypasses row triggers — block it too (review finding, Task 8)
create trigger evidence_no_truncate
  before truncate on trust.evidence
  for each statement execute function trust.block_mutation();

-- serialize inserts so the chain never forks. ADVISORY lock, not LOCK TABLE:
-- the INSERT already holds RowExclusive on the table before this trigger fires,
-- so LOCK TABLE IN EXCLUSIVE MODE is a lock upgrade → deadlock under real
-- concurrency (proven by the two-connection race test). An advisory xact lock
-- is acquired fresh — the second writer waits instead of deadlocking.
create or replace function trust.evidence_lock() returns trigger
language plpgsql as $$
begin
  perform pg_advisory_xact_lock(hashtextextended('trust.evidence', 0));
  return new;
end $$;

create trigger evidence_serialize
  before insert on trust.evidence
  for each statement execute function trust.evidence_lock();
