create schema if not exists app;
revoke all on schema app from public, anon, authenticated;
grant usage on schema app to authenticated;

create table app.members (
  user_id uuid primary key,
  role text not null constraint members_role_check check (role in ('owner','viewer')),
  active boolean not null default true,
  created_at timestamptz not null default transaction_timestamp(),
  created_by uuid not null,
  revoked_at timestamptz,
  revoked_by uuid,
  constraint members_revocation_consistency check (
    (active and revoked_at is null and revoked_by is null) or
    (not active and revoked_at is not null and revoked_by is not null)
  )
);
alter table app.members enable row level security;
revoke all on app.members from public, anon, authenticated;
create index members_active_role_idx on app.members(role, user_id) where active;

create function app.enforce_active_member_limit() returns trigger
language plpgsql
security definer
set search_path = pg_catalog, app, pg_temp
as $$
declare v_count integer;
begin
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended('app.members.active_limit', 0)
  );
  if new.active then
    select count(*) into v_count
      from app.members m
     where m.active and m.user_id <> new.user_id;
    if v_count >= 2 then
      raise exception using errcode='P0001', message='PPL_ACTIVE_MEMBER_LIMIT';
    end if;
  end if;
  return new;
end $$;
revoke execute on function app.enforce_active_member_limit() from public, anon, authenticated;
create trigger members_active_limit
before insert or update of active, role on app.members
for each row execute function app.enforce_active_member_limit();

create function app.raise_ppl_error(
  p_code text, p_message_ko text, p_path text default null,
  p_detail jsonb default null, p_sqlstate text default 'P0001'
) returns void
language plpgsql
security definer
set search_path = pg_catalog, app, pg_temp
as $$
begin
  raise exception using
    errcode = p_sqlstate,
    message = p_code,
    detail = pg_catalog.jsonb_build_object(
      'code', p_code, 'detail', p_detail,
      'message_ko', p_message_ko, 'path', p_path
    )::text,
    hint = 'ppl-offer-api-v1';
end $$;
revoke execute on function app.raise_ppl_error(text,text,text,jsonb,text)
  from public, anon, authenticated;

create function app.is_active_member() returns boolean
language sql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
  select exists (
    select 1 from app.members m
     where m.user_id = auth.uid() and m.active
  )
$$;

create function app.is_active_owner() returns boolean
language sql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
  select exists (
    select 1 from app.members m
     where m.user_id = auth.uid() and m.active and m.role='owner'
  )
$$;

create function app.require_active_member() returns void
language plpgsql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
begin
  if auth.uid() is null or not app.is_active_member() then
    perform app.raise_ppl_error(
      'PPL_NOT_MEMBER','활성 사용자만 이용할 수 있습니다.',null,null,'42501'
    );
  end if;
end $$;

create function app.require_active_owner() returns void
language plpgsql stable security definer
set search_path = pg_catalog, app, pg_temp
as $$
begin
  perform app.require_active_member();
  if not app.is_active_owner() then
    perform app.raise_ppl_error(
      'PPL_NOT_OWNER','소유자만 이 작업을 할 수 있습니다.',null,null,'42501'
    );
  end if;
end $$;

revoke execute on function app.is_active_member() from public, anon;
revoke execute on function app.is_active_owner() from public, anon;
revoke execute on function app.require_active_member() from public, anon, authenticated;
revoke execute on function app.require_active_owner() from public, anon, authenticated;
grant execute on function app.is_active_member() to authenticated;
grant execute on function app.is_active_owner() to authenticated;

do $$
declare r record;
begin
  for r in select * from (values
    ('biz','channels'),('biz','products'),('biz','tv_shows'),('biz','producers'),
    ('biz','entity_aliases'),('biz','broadcast_slots'),('biz','broadcast_results'),
    ('biz','ppl_placements'),('biz','ppl_payments'),('biz','ppl_allocations'),
    ('trust','evidence')
  ) as x(schema_name, table_name)
  loop
    execute format('drop policy if exists read_authenticated on %I.%I',
                   r.schema_name, r.table_name);
    execute format(
      'create policy read_active_member on %I.%I for select to authenticated using (app.is_active_member())',
      r.schema_name, r.table_name
    );
  end loop;
end $$;

alter view biz.latest_results set (security_invoker=true);
alter view biz.slot_pnl set (security_invoker=true);
alter view biz.ppl_monthly set (security_invoker=true);

create function biz._record_slot_trusted(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_broadcast_date       date    := (p->>'broadcast_date')::date;
  v_channel              bigint  := biz.resolve_channel(p->>'channel_code');
  v_product              bigint  := biz.resolve_product(p->>'product_name_ko');
  v_commission_model     text    := p->>'commission_model';
  v_commission_rate      numeric := (p->>'commission_rate')::numeric;
  v_commission_limit     numeric;
  v_target_amount        numeric := (p->>'target_amount')::numeric;
  v_target_qty           numeric := (p->>'target_qty')::numeric;
  v_insert_target_amount numeric;
  v_insert_target_qty    numeric;
  v_source               text    := p->>'source';
  v_entered_by           text    := p->>'entered_by';
  v_hard_warnings        text[]  := '{}';
  v_notices              text[]  := '{}';
  v_near_duplicate_count bigint;
  v_id                   bigint;
begin
  if v_channel is null then
    raise exception '미확인 채널: % (merge checklist에 추가 필요)', p->>'channel_code';
  end if;
  if v_product is null then
    raise exception '미확인 상품: % (merge checklist에 추가 필요)', p->>'product_name_ko';
  end if;

  v_commission_limit := case v_commission_model
    when '정률' then 0.48
    when '반특' then 0.45
    when '완특' then 0.25
    when '직매입' then 0.49
    when '반반특' then 0.30
    when '정액' then 0.15
    else null
  end;

  if v_commission_rate is not null and v_commission_limit is not null
     and v_commission_rate > v_commission_limit then
    v_hard_warnings := v_hard_warnings ||
      format('commission_rate > %s for %s: %s',
             v_commission_limit, v_commission_model, v_commission_rate);
  elsif v_commission_rate is not null and v_commission_rate > 1 then
    v_hard_warnings := v_hard_warnings ||
      format('commission_rate > 1: %s', v_commission_rate);
  end if;
  if v_target_amount is not null and v_target_amount <= 0 then
    v_hard_warnings := v_hard_warnings ||
      format('target_amount <= 0: %s', p->>'target_amount');
  end if;
  if v_target_qty is not null and v_target_qty <= 0 then
    v_hard_warnings := v_hard_warnings ||
      format('target_qty <= 0: %s', p->>'target_qty');
  end if;
  if v_source = 'form' and array_length(v_hard_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_hard_warnings, '; ');
  end if;

  select count(*) into v_near_duplicate_count
    from biz.broadcast_slots
   where channel_id = v_channel and broadcast_date = v_broadcast_date;
  if v_near_duplicate_count > 0 then
    v_notices := v_notices ||
      format('근접 중복: 같은 채널·같은 날짜에 기존 편성 %s건', v_near_duplicate_count);
  end if;

  v_insert_target_amount := case
    when v_source = 'excel_import' and v_target_amount < 0 then null
    else v_target_amount end;
  v_insert_target_qty := case
    when v_source = 'excel_import' and v_target_qty < 0 then null
    else v_target_qty end;

  insert into biz.broadcast_slots
    (broadcast_date, start_time, channel_id, product_id, commission_model,
     sale_price, commission_rate, vendor_fee_rate, set_cost, fixed_fee,
     target_amount, target_qty, responsible_ko, source, source_ref, entered_by)
  values
    (v_broadcast_date, (p->>'start_time')::time, v_channel, v_product,
     v_commission_model, (p->>'sale_price')::numeric, v_commission_rate,
     (p->>'vendor_fee_rate')::numeric, (p->>'set_cost')::numeric,
     (p->>'fixed_fee')::numeric, v_insert_target_amount, v_insert_target_qty,
     p->>'responsible_ko', v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id,
    'warnings', to_jsonb(v_hard_warnings || v_notices));
end $$;

create function biz._record_result_trusted(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_source     text   := p->>'source';
  v_entered_by text   := p->>'entered_by';
  v_warnings   text[] := '{}';
  v_id         bigint;
begin
  if (p->>'net_amount')::numeric > (p->>'gross_amount')::numeric then
    v_warnings := v_warnings ||
      format('net_amount(%s) > gross_amount(%s)',
             p->>'net_amount', p->>'gross_amount');
  end if;
  if v_source = 'form' and array_length(v_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_warnings, '; ');
  end if;

  insert into biz.broadcast_results
    (slot_id, stage, gross_amount, net_amount, supersedes_id, reason,
     source, source_ref, entered_by)
  values
    ((p->>'slot_id')::bigint, p->>'stage',
     (p->>'gross_amount')::numeric, (p->>'net_amount')::numeric,
     (p->>'supersedes_id')::bigint, p->>'reason',
     v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id, 'warnings', to_jsonb(v_warnings));
end $$;

create or replace function biz.record_slot(p jsonb) returns jsonb
language plpgsql security definer
set search_path = biz, trust, pg_temp
as $$
begin
  perform app.require_active_owner();
  return biz._record_slot_trusted(
    p || jsonb_build_object('source','form','entered_by',biz._entry_identity())
  );
end $$;

create or replace function biz.record_result(p jsonb) returns jsonb
language plpgsql security definer
set search_path = biz, trust, pg_temp
as $$
begin
  perform app.require_active_owner();
  return biz._record_result_trusted(
    p || jsonb_build_object('source','form','entered_by',biz._entry_identity())
  );
end $$;

revoke execute on function biz._record_slot_trusted(jsonb) from public, anon, authenticated;
revoke execute on function biz._record_result_trusted(jsonb) from public, anon, authenticated;
revoke execute on function biz.record_slot(jsonb) from public, anon;
revoke execute on function biz.record_result(jsonb) from public, anon;
grant execute on function biz.record_slot(jsonb) to authenticated;
grant execute on function biz.record_result(jsonb) to authenticated;
