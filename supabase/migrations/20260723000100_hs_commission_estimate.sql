-- Aggregate-only commission-rate estimate from canonical Excel-imported history.
-- The structured source_ref is intentionally constrained so estimated offers
-- remain provisional and cannot enter confirmed downstream evaluation.

alter table biz.hs_offer_revisions
  add constraint hs_offer_commission_rate_fraction_check
  check (commission_rate is null or commission_rate between 0 and 1),
  add constraint hs_offer_commission_estimate_provenance_check
  check (
    source_ref is null
    or source_ref not like 'commission-estimate:%'
    or (
      source_ref ~ '^commission-estimate:v1:workbook_history_mean:(product_channel_model|product_model|channel_model|model):[1-9][0-9]*:(0(\.[0-9]+)?|1(\.0+)?)$'
      and state='draft'
      and commission_model<>'정액'
      and commission_rate is not null
    )
  );

create function biz._get_hs_commission_rate_estimate(p_request jsonb)
returns jsonb
language plpgsql stable security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  v_case_revision bigint;
  v_product bigint;
  v_bound_product bigint;
  v_channel bigint;
  v_model text;
  v_rate numeric;
  v_count bigint:=0;
  v_scope text:='no_sample';
  es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','selling_case_revision_id','product_id','channel_id',
    'commission_model'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number'
     or p_request->>'schema_version' is distinct from '1' then
    perform app.sp_raise_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.',
      '/schema_version');
  end if;
  v_case_revision:=app.ppl_int64(
    p_request,'selling_case_revision_id','',false);
  v_product:=app.ppl_int64(p_request,'product_id','',false);
  v_channel:=app.ppl_int64(p_request,'channel_id','',false);
  if jsonb_typeof(p_request->'commission_model') is distinct from 'string' then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','수수료 모델은 문자열이어야 합니다.',
      '/commission_model');
  end if;
  v_model:=p_request->>'commission_model';
  if v_model not in ('정률','반특','완특','직매입','반반특','정액') then
    perform app.sp_raise_error(
      'PPL_INVALID_ENUM','수수료 모델이 올바르지 않습니다.',
      '/commission_model');
  end if;
  select c.product_id into v_bound_product
    from biz.selling_case_revisions r
    join biz.selling_cases c on c.id=r.selling_case_id
   where r.id=v_case_revision;
  if not found then
    perform app.sp_raise_error(
      'PPL_NOT_FOUND','판매 판단 개정을 찾을 수 없습니다.',
      '/selling_case_revision_id');
  end if;
  if v_bound_product is distinct from v_product then
    perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','판매 판단의 상품과 요청 상품이 다릅니다.',
      '/product_id');
  end if;
  perform 1 from biz.channels where id=v_channel;
  if not found then
    perform app.sp_raise_error(
      'PPL_NOT_FOUND','채널을 찾을 수 없습니다.','/channel_id');
  end if;

  if v_model='정액' then
    v_scope:='fixed_fee';
  else
    select avg(s.commission_rate),count(*)
      into v_rate,v_count
      from biz.broadcast_slots s
     where s.source='excel_import'
       and s.commission_model=v_model
       and s.product_id=v_product
       and s.channel_id=v_channel
       and s.commission_rate is not null
       and s.commission_rate between 0 and 1;
    if v_count>0 then
      v_scope:='product_channel_model';
    else
      select avg(s.commission_rate),count(*)
        into v_rate,v_count
        from biz.broadcast_slots s
       where s.source='excel_import'
         and s.commission_model=v_model
         and s.product_id=v_product
         and s.commission_rate is not null
         and s.commission_rate between 0 and 1;
      if v_count>0 then
        v_scope:='product_model';
      else
        select avg(s.commission_rate),count(*)
          into v_rate,v_count
          from biz.broadcast_slots s
         where s.source='excel_import'
           and s.commission_model=v_model
           and s.channel_id=v_channel
           and s.commission_rate is not null
           and s.commission_rate between 0 and 1;
        if v_count>0 then
          v_scope:='channel_model';
        else
          select avg(s.commission_rate),count(*)
            into v_rate,v_count
            from biz.broadcast_slots s
           where s.source='excel_import'
             and s.commission_model=v_model
             and s.commission_rate is not null
             and s.commission_rate between 0 and 1;
          if v_count>0 then v_scope:='model'; end if;
        end if;
      end if;
    end if;
  end if;

  return jsonb_build_object(
    'schema_version',1,
    'data',jsonb_build_object(
      'selling_case_revision_id',v_case_revision,
      'product_id',v_product,
      'channel_id',v_channel,
      'commission_model',v_model,
      'estimate_rate',case when v_count=0 then null
                           else decision._ppl_decimal(v_rate) end,
      'sample_count',v_count,
      'scope',v_scope,
      'source_kind','excel_import',
      'provenance_kind','workbook_history_mean',
      'quote_status','estimate_not_quote'),
    'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

alter function biz.list_hs_offer_cards(jsonb)
  rename to _list_hs_offer_cards_v1;

revoke all on function biz._get_hs_commission_rate_estimate(jsonb)
  from public,anon,authenticated;
revoke all on function biz._list_hs_offer_cards_v1(jsonb)
  from public,anon,authenticated;

create function biz.list_hs_offer_cards(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  es text; em text; ed text; eh text; ens text; ec text;
begin
  if p_request ? 'product_id'
     or p_request ? 'channel_id'
     or p_request ? 'commission_model' then
    return biz._get_hs_commission_rate_estimate(p_request);
  end if;
  return biz._list_hs_offer_cards_v1(p_request);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

revoke all on function biz.list_hs_offer_cards(jsonb)
  from public,anon,authenticated;
grant execute on function biz.list_hs_offer_cards(jsonb)
  to authenticated;
