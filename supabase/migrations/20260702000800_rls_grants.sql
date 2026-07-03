-- migration 8: RLS + SELECT-only client access (spec §3.1, §3.2)
-- The 2-user fence: signups are disabled in supabase/config.toml
-- ([auth] enable_signup = false); accounts provisioned by scripts/seed_users.sh.

alter table biz.channels          enable row level security;
alter table biz.products          enable row level security;
alter table biz.tv_shows          enable row level security;
alter table biz.producers         enable row level security;
alter table biz.entity_aliases    enable row level security;
alter table biz.broadcast_slots   enable row level security;
alter table biz.broadcast_results enable row level security;
alter table biz.ppl_placements    enable row level security;
alter table biz.ppl_payments      enable row level security;
alter table biz.ppl_allocations   enable row level security;
alter table trust.evidence        enable row level security;

-- one shared workspace, two equal readers (spec §15: no per-user splits in v1)
do $$
declare t text;
begin
  foreach t in array array[
    'biz.channels','biz.products','biz.tv_shows','biz.producers','biz.entity_aliases',
    'biz.broadcast_slots','biz.broadcast_results',
    'biz.ppl_placements','biz.ppl_payments','biz.ppl_allocations',
    'trust.evidence']
  loop
    execute format('create policy read_authenticated on %s for select to authenticated using (true)', t);
  end loop;
end $$;

grant usage on schema biz   to authenticated;
grant usage on schema trust to authenticated;
grant select on all tables in schema biz   to authenticated;  -- includes views
grant select on all tables in schema trust to authenticated;

-- explicitly nothing for anon, nothing writable for authenticated:
revoke insert, update, delete on all tables in schema biz   from authenticated;
revoke insert, update, delete on all tables in schema trust from authenticated;
