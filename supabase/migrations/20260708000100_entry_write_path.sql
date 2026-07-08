-- ADR-007: Phase 2 client write path -- exactly two RPCs, auth-stamped.
-- Authenticated clients may execute record_slot/record_result only; direct table
-- writes and resolver RPCs stay ungranted.

create or replace function biz._entry_identity() returns text
language sql stable as $$
  select coalesce(nullif(auth.jwt()->>'email', ''), auth.uid()::text)
$$;

revoke execute on function biz._entry_identity() from public;

create or replace function biz.record_slot(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_channel    bigint := biz.resolve_channel(p->>'channel_code');
  v_product    bigint := biz.resolve_product(p->>'product_name_ko');
  v_auth_user  uuid   := auth.uid();
  v_source     text   := case when v_auth_user is not null then 'form' else p->>'source' end;
  v_entered_by text   := case when v_auth_user is not null then biz._entry_identity() else p->>'entered_by' end;
  v_warnings   text[] := '{}';
  v_id         bigint;
begin
  if v_channel is null then
    raise exception '미확인 채널: % (merge checklist에 추가 필요)', p->>'channel_code';
  end if;
  if v_product is null then
    raise exception '미확인 상품: % (merge checklist에 추가 필요)', p->>'product_name_ko';
  end if;

  -- go-forward validations (spec §9): hard for 'form', warn for 'excel_import'
  if (p->>'commission_rate') is not null and (p->>'commission_rate')::numeric > 1 then
    v_warnings := v_warnings || format('commission_rate > 1: %s', p->>'commission_rate');
  end if;
  if (p->>'target_amount') is not null and (p->>'target_amount')::numeric <= 0 then
    v_warnings := v_warnings || format('target_amount <= 0: %s', p->>'target_amount');
  end if;
  if v_source = 'form' and array_length(v_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_warnings, '; ');
  end if;

  insert into biz.broadcast_slots
    (broadcast_date, start_time, channel_id, product_id, commission_model,
     sale_price, commission_rate, vendor_fee_rate, set_cost, fixed_fee,
     target_amount, target_qty, responsible_ko, source, source_ref, entered_by)
  values
    ((p->>'broadcast_date')::date, (p->>'start_time')::time, v_channel, v_product,
     p->>'commission_model',
     (p->>'sale_price')::numeric, (p->>'commission_rate')::numeric,
     (p->>'vendor_fee_rate')::numeric, (p->>'set_cost')::numeric, (p->>'fixed_fee')::numeric,
     (p->>'target_amount')::numeric, (p->>'target_qty')::numeric,
     p->>'responsible_ko', v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id, 'warnings', to_jsonb(v_warnings));
end $$;

create or replace function biz.record_result(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_auth_user  uuid   := auth.uid();
  v_source     text   := case when v_auth_user is not null then 'form' else p->>'source' end;
  v_entered_by text   := case when v_auth_user is not null then biz._entry_identity() else p->>'entered_by' end;
  v_warnings   text[] := '{}';
  v_id         bigint;
begin
  if (p->>'net_amount')::numeric > (p->>'gross_amount')::numeric then
    v_warnings := v_warnings ||
      format('net_amount(%s) > gross_amount(%s)', p->>'net_amount', p->>'gross_amount');
  end if;
  if v_source = 'form' and array_length(v_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_warnings, '; ');
  end if;

  insert into biz.broadcast_results
    (slot_id, stage, gross_amount, net_amount, supersedes_id, reason, source, source_ref, entered_by)
  values
    ((p->>'slot_id')::bigint, p->>'stage',
     (p->>'gross_amount')::numeric, (p->>'net_amount')::numeric,
     (p->>'supersedes_id')::bigint, p->>'reason',
     v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id, 'warnings', to_jsonb(v_warnings));
end $$;

revoke execute on function biz.record_slot(jsonb) from public;
revoke execute on function biz.record_result(jsonb) from public;
revoke execute on function biz.resolve_channel(text) from public;
revoke execute on function biz.resolve_product(text) from public;

grant execute on function biz.record_slot(jsonb) to authenticated;
grant execute on function biz.record_result(jsonb) to authenticated;
