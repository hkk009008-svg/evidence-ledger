-- Phase 2 Task 2.2: complete go-forward slot validations.
-- Owner-approved commission_rate upper bounds:
--   정률 <= 0.48, 반특 <= 0.45, 완특 <= 0.25,
--   직매입 <= 0.49, 반반특 <= 0.30, 정액 <= 0.15 when present.
-- Near-duplicate slots are notices only: warn, never block (spec C-15).

create or replace function biz.record_slot(p jsonb) returns jsonb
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
  v_auth_user            uuid    := auth.uid();
  v_source               text    := case when v_auth_user is not null then 'form' else p->>'source' end;
  v_entered_by           text    := case when v_auth_user is not null then biz._entry_identity() else p->>'entered_by' end;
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

  -- Go-forward validations (spec §9): hard for 'form', warn for 'excel_import'.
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
    v_hard_warnings := v_hard_warnings || format('target_amount <= 0: %s', p->>'target_amount');
  end if;

  if v_target_qty is not null and v_target_qty <= 0 then
    v_hard_warnings := v_hard_warnings || format('target_qty <= 0: %s', p->>'target_qty');
  end if;

  if v_source = 'form' and array_length(v_hard_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_hard_warnings, '; ');
  end if;

  select count(*) into v_near_duplicate_count
    from biz.broadcast_slots
   where channel_id = v_channel
     and broadcast_date = v_broadcast_date;

  if v_near_duplicate_count > 0 then
    v_notices := v_notices ||
      format('근접 중복: 같은 채널·같은 날짜에 기존 편성 %s건', v_near_duplicate_count);
  end if;

  v_insert_target_amount := case
    when v_source = 'excel_import' and v_target_amount < 0 then null
    else v_target_amount
  end;
  v_insert_target_qty := case
    when v_source = 'excel_import' and v_target_qty < 0 then null
    else v_target_qty
  end;

  insert into biz.broadcast_slots
    (broadcast_date, start_time, channel_id, product_id, commission_model,
     sale_price, commission_rate, vendor_fee_rate, set_cost, fixed_fee,
     target_amount, target_qty, responsible_ko, source, source_ref, entered_by)
  values
    (v_broadcast_date, (p->>'start_time')::time, v_channel, v_product,
     v_commission_model,
     (p->>'sale_price')::numeric, v_commission_rate,
     (p->>'vendor_fee_rate')::numeric, (p->>'set_cost')::numeric, (p->>'fixed_fee')::numeric,
     v_insert_target_amount, v_insert_target_qty,
     p->>'responsible_ko', v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id, 'warnings', to_jsonb(v_hard_warnings || v_notices));
end $$;

revoke execute on function biz.record_slot(jsonb) from public;
grant execute on function biz.record_slot(jsonb) to authenticated;
