-- 증거원장 Phase 1 · migration 1: schemas, roles, extensions
create extension if not exists pgcrypto;

create schema if not exists biz;    -- business records (spec §4.1)
create schema if not exists trust;  -- evidence ledger (spec §4.2)

-- AI roles are created now so Phase-3 wiring is a GRANT, not a migration ordering
-- problem. Cluster-level: CREATE ROLE is not idempotent across scratch DBs on the
-- same server, hence the guards.
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'ai_readonly') then
    create role ai_readonly nologin;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'catalog_executor') then
    create role catalog_executor nologin;
  end if;
end $$;
