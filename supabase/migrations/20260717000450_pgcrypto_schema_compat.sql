-- Normalize pgcrypto across empty scratch and Supabase-preinstalled databases.
-- Historical migrations call only these two public.digest signatures.
do $pgcrypto_compat$
declare
  extension_oid oid;
  extension_schema name;
  extension_relocatable boolean;
  conflicting_signature regprocedure;
begin
  select e.oid,n.nspname,e.extrelocatable
    into extension_oid,extension_schema,extension_relocatable
    from pg_catalog.pg_extension e
    join pg_catalog.pg_namespace n on n.oid=e.extnamespace
   where e.extname='pgcrypto';

  if extension_oid is null then
    raise exception 'pgcrypto compatibility requires the pgcrypto extension';
  end if;
  if not extension_relocatable then
    raise exception 'pgcrypto compatibility requires a relocatable extension';
  end if;
  if extension_schema not in ('public','extensions') then
    raise exception 'pgcrypto compatibility rejects extension schema %',
      extension_schema;
  end if;

  select p.oid::pg_catalog.regprocedure
    into conflicting_signature
    from pg_catalog.pg_proc p
    join pg_catalog.pg_namespace n on n.oid=p.pronamespace
   where n.nspname='public'
     and p.proname='digest'
     and not exists (
      select 1
        from pg_catalog.pg_depend d
       where d.classid='pg_catalog.pg_proc'::pg_catalog.regclass
         and d.objid=p.oid
         and d.refclassid='pg_catalog.pg_extension'::pg_catalog.regclass
         and d.refobjid=extension_oid
         and d.deptype='e'
     )
   order by p.oid
   limit 1;
  if conflicting_signature is not null then
    raise exception 'pgcrypto compatibility rejects conflicting function %',
      conflicting_signature;
  end if;

  execute 'create schema if not exists extensions';
  if extension_schema='public' then
    execute 'alter extension pgcrypto set schema extensions';
  end if;
end
$pgcrypto_compat$;

create function public.digest(p_data bytea,p_type text) returns bytea
language sql immutable strict parallel safe security invoker
set search_path=pg_catalog,pg_temp as $$
  select extensions.digest(p_data,p_type)
$$;

create function public.digest(p_data text,p_type text) returns bytea
language sql immutable strict parallel safe security invoker
set search_path=pg_catalog,pg_temp as $$
  select extensions.digest(p_data,p_type)
$$;

revoke all on function public.digest(bytea,text)
  from public,anon,authenticated;
revoke all on function public.digest(text,text)
  from public,anon,authenticated;

comment on function public.digest(bytea,text) is
  'Historical migration compatibility wrapper; not a supported client RPC surface.';
comment on function public.digest(text,text) is
  'Historical migration compatibility wrapper; not a supported client RPC surface.';
