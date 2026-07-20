-- Product-first Selling Package Task 3P / Task 1.
-- This migration owns only revisioned selling cases, HS offers, and the
-- owner-confirmed PPL candidate-link set. Evaluation and owner effects remain
-- separately routed.

create function app.sp_raise_error(
  p_code text,p_message_ko text,p_path text default null,
  p_detail jsonb default null,p_sqlstate text default 'P0001'
) returns void
language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
begin
  raise exception using
    errcode=p_sqlstate,
    message=p_code,
    detail=jsonb_build_object(
      'code',p_code,'detail',p_detail,
      'message_ko',p_message_ko,'path',p_path
    )::text,
    hint='selling-package-api-v1',
    schema='app',
    constraint='selling_package_contract_error_v1';
end $$;

create function app.sp_rethrow_or_redact(
  p_sqlstate text,p_message text,p_detail_text text,p_hint text,
  p_schema_name text,p_constraint_name text
) returns void
language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare
  v_detail jsonb;
  v_valid boolean:=false;
  v_codes constant text[]:=array[
    'PPL_SCHEMA_UNSUPPORTED','PPL_NOT_MEMBER','PPL_NOT_OWNER',
    'PPL_UNKNOWN_FIELD','PPL_FORBIDDEN_FIELD','PPL_INVALID_TYPE',
    'PPL_INVALID_ENUM','PPL_DUPLICATE_KEY','PPL_SCOPE_MISMATCH',
    'PPL_IDEMPOTENCY_CONFLICT','PPL_STALE_HEAD','PPL_PAYLOAD_LIMIT',
    'PPL_NOT_FOUND','PPL_INTERNAL'
  ];
begin
  begin
    if p_message=any(v_codes) and p_sqlstate in ('P0001','42501') and
       p_hint in ('ppl-offer-api-v1','selling-package-api-v1') then
      v_detail:=p_detail_text::jsonb;
      v_valid:=jsonb_typeof(v_detail)='object' and
        v_detail->>'code'=p_message;
    end if;
  exception when others then
    v_valid:=false;
  end;
  if v_valid then
    perform app.sp_raise_error(
      p_message,coalesce(v_detail->>'message_ko','요청을 처리할 수 없습니다.'),
      case when v_detail->'path'='null'::jsonb then null
           else v_detail->>'path' end,
      case when v_detail->'detail'='null'::jsonb then null
           else v_detail->'detail' end,
      case when p_message in ('PPL_NOT_MEMBER','PPL_NOT_OWNER')
           then '42501' else 'P0001' end);
  end if;
  perform app.sp_raise_error(
    'PPL_INTERNAL','내부 오류가 발생했습니다.',null,null,'P0001');
end $$;

create table biz.selling_cases (
  id bigint generated always as identity primary key,
  case_key text not null,
  product_id bigint not null references biz.products(id) on delete restrict,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_cases_key_check
    check(case_key~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint selling_cases_key_unique unique(case_key),
  constraint selling_cases_product_pair unique(id,product_id)
);

create table biz.selling_case_revisions (
  id bigint generated always as identity primary key,
  selling_case_id bigint not null
    references biz.selling_cases(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint
    references biz.selling_case_revisions(id) on delete restrict,
  title text not null,
  sale_price numeric(18,0) not null,
  unit_or_set_cost numeric(18,0) not null,
  available_units integer,
  promotion_description text,
  other_constraints text,
  decision_deadline timestamptz,
  source_ref text,
  confirmation_reason text not null,
  revision_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_case_revision_no_check check(revision_no>0),
  constraint selling_case_title_check
    check(title=btrim(title) and char_length(title) between 1 and 120),
  constraint selling_case_money_check
    check(sale_price>=0 and unit_or_set_cost>=0),
  constraint selling_case_units_check
    check(available_units is null or available_units>0),
  constraint selling_case_promotion_check check(
    promotion_description is null or
    (promotion_description=btrim(promotion_description) and
     char_length(promotion_description) between 1 and 500)),
  constraint selling_case_constraints_check check(
    other_constraints is null or
    (other_constraints=btrim(other_constraints) and
     char_length(other_constraints) between 1 and 1000)),
  constraint selling_case_source_ref_check check(
    source_ref is null or
    (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint selling_case_confirmation_check check(
    confirmation_reason=btrim(confirmation_reason) and
    char_length(confirmation_reason) between 1 and 500),
  constraint selling_case_revision_reason_check check(
    revision_reason=btrim(revision_reason) and
    char_length(revision_reason) between 1 and 500),
  constraint selling_case_revision_unique unique(selling_case_id,revision_no),
  constraint selling_case_parent_unique unique(supersedes_id)
);
create unique index selling_case_one_root_idx
  on biz.selling_case_revisions(selling_case_id)
  where supersedes_id is null;

create table biz.hs_offers (
  id bigint generated always as identity primary key,
  selling_case_id bigint not null
    references biz.selling_cases(id) on delete restrict,
  offer_key text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint hs_offers_key_check
    check(offer_key~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint hs_offers_key_unique unique(selling_case_id,offer_key),
  constraint hs_offers_case_pair unique(id,selling_case_id)
);

create table biz.hs_offer_revisions (
  id bigint generated always as identity primary key,
  hs_offer_id bigint not null references biz.hs_offers(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.hs_offer_revisions(id) on delete restrict,
  selling_case_revision_id bigint not null
    references biz.selling_case_revisions(id) on delete restrict,
  channel_id bigint not null references biz.channels(id) on delete restrict,
  proposed_start timestamptz not null,
  proposed_end timestamptz not null,
  quote_expiry date,
  commission_model text not null,
  commission_rate numeric(18,8),
  fixed_fee numeric(18,0),
  per_settled_unit_fee numeric(18,0),
  settlement_days integer,
  returns_terms text,
  cancellation_terms text,
  make_good_terms text,
  inventory_terms text,
  exclusivity_terms text,
  other_terms text,
  state text not null,
  source_document_sha256 text,
  source_ref text,
  confirmation_reason text not null,
  revision_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint hs_offer_revision_no_check check(revision_no>0),
  constraint hs_offer_time_check check(proposed_end>proposed_start),
  constraint hs_offer_commission_model_check check(
    commission_model in ('정률','반특','완특','직매입','반반특','정액')),
  constraint hs_offer_money_check check(
    (commission_rate is null or commission_rate>=0) and
    (fixed_fee is null or fixed_fee>=0) and
    (per_settled_unit_fee is null or per_settled_unit_fee>=0)),
  constraint hs_offer_settlement_check check(
    settlement_days is null or settlement_days between 0 and 365),
  constraint hs_offer_state_check check(
    state in ('draft','confirmed','withdrawn','expired')),
  constraint hs_offer_hash_check check(
    source_document_sha256 is null or
    source_document_sha256~'^[0-9a-f]{64}$'),
  constraint hs_offer_terms_check check(
    (returns_terms is null or
     (returns_terms=btrim(returns_terms) and char_length(returns_terms) between 1 and 500)) and
    (cancellation_terms is null or
     (cancellation_terms=btrim(cancellation_terms) and char_length(cancellation_terms) between 1 and 500)) and
    (make_good_terms is null or
     (make_good_terms=btrim(make_good_terms) and char_length(make_good_terms) between 1 and 500)) and
    (inventory_terms is null or
     (inventory_terms=btrim(inventory_terms) and char_length(inventory_terms) between 1 and 500)) and
    (exclusivity_terms is null or
     (exclusivity_terms=btrim(exclusivity_terms) and char_length(exclusivity_terms) between 1 and 500)) and
    (other_terms is null or
     (other_terms=btrim(other_terms) and char_length(other_terms) between 1 and 1000)) and
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500))),
  constraint hs_offer_confirmation_check check(
    confirmation_reason=btrim(confirmation_reason) and
    char_length(confirmation_reason) between 1 and 500),
  constraint hs_offer_revision_reason_check check(
    revision_reason=btrim(revision_reason) and
    char_length(revision_reason) between 1 and 500),
  constraint hs_offer_revision_unique unique(hs_offer_id,revision_no),
  constraint hs_offer_parent_unique unique(supersedes_id)
);
create unique index hs_offer_one_root_idx
  on biz.hs_offer_revisions(hs_offer_id) where supersedes_id is null;

create table biz.selling_package_link_sets (
  id bigint generated always as identity primary key,
  selling_case_revision_id bigint not null
    references biz.selling_case_revisions(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint
    references biz.selling_package_link_sets(id) on delete restrict,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_link_set_revision_check check(revision_no>0),
  constraint selling_package_link_set_confirmation_check check(
    confirmation_reason=btrim(confirmation_reason) and
    char_length(confirmation_reason) between 1 and 500),
  constraint selling_package_link_set_revision_unique
    unique(selling_case_revision_id,revision_no),
  constraint selling_package_link_set_parent_unique unique(supersedes_id)
);
create unique index selling_package_link_set_one_root_idx
  on biz.selling_package_link_sets(selling_case_revision_id)
  where supersedes_id is null;

create table biz.selling_package_candidate_links (
  id bigint generated always as identity primary key,
  link_set_id bigint not null
    references biz.selling_package_link_sets(id) on delete restrict,
  client_ref text not null,
  hs_offer_revision_id bigint not null
    references biz.hs_offer_revisions(id) on delete restrict,
  ppl_choice_set_revision_id bigint not null
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  ppl_offer_revision_id bigint not null
    references biz.ppl_offer_revisions(id) on delete restrict,
  ppl_deliverable_ids bigint[] not null,
  source_ref text,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_link_ref_check
    check(client_ref~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint selling_package_link_deliverables_check
    check(cardinality(ppl_deliverable_ids)>0),
  constraint selling_package_link_source_check check(
    source_ref is null or
    (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint selling_package_link_ref_unique unique(link_set_id,client_ref)
);

create function biz.enforce_selling_case_revision_chain() returns trigger
language plpgsql set search_path=biz,pg_catalog,pg_temp as $$
declare p biz.selling_case_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no<>1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.selling_case_revisions
     where id=new.supersedes_id for key share;
    if p.selling_case_id<>new.selling_case_id or
       new.revision_no<>p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create function biz.enforce_hs_offer_revision_chain() returns trigger
language plpgsql set search_path=biz,pg_catalog,pg_temp as $$
declare p biz.hs_offer_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no<>1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.hs_offer_revisions
     where id=new.supersedes_id for key share;
    if p.hs_offer_id<>new.hs_offer_id or new.revision_no<>p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create function biz.enforce_selling_package_link_set_chain() returns trigger
language plpgsql set search_path=biz,pg_catalog,pg_temp as $$
declare p biz.selling_package_link_sets%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no<>1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.selling_package_link_sets
     where id=new.supersedes_id for key share;
    if p.selling_case_revision_id<>new.selling_case_revision_id or
       new.revision_no<>p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create trigger selling_case_revision_chain before insert
  on biz.selling_case_revisions for each row
  execute function biz.enforce_selling_case_revision_chain();
create trigger hs_offer_revision_chain before insert
  on biz.hs_offer_revisions for each row
  execute function biz.enforce_hs_offer_revision_chain();
create trigger selling_package_link_set_chain before insert
  on biz.selling_package_link_sets for each row
  execute function biz.enforce_selling_package_link_set_chain();

create view biz.selling_case_heads with (security_invoker=true) as
select r.* from biz.selling_case_revisions r
where not exists(
  select 1 from biz.selling_case_revisions s where s.supersedes_id=r.id);
create view biz.hs_offer_heads with (security_invoker=true) as
select r.* from biz.hs_offer_revisions r
where not exists(
  select 1 from biz.hs_offer_revisions s where s.supersedes_id=r.id);
create view biz.selling_package_link_set_heads with (security_invoker=true) as
select r.* from biz.selling_package_link_sets r
where not exists(
  select 1 from biz.selling_package_link_sets s where s.supersedes_id=r.id);

create function app.validate_selling_case_body(
  p_body jsonb,p_revise boolean
) returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare allowed text[]; v numeric;
begin
  allowed:=case when p_revise then array[
    'selling_case_id','selling_case_revision_id','title','sale_price',
    'unit_or_set_cost','available_units','promotion_description',
    'other_constraints','decision_deadline','source_ref',
    'confirmation_reason','revision_reason'
  ] else array[
    'case_key','product_id','title','sale_price','unit_or_set_cost',
    'available_units','promotion_description','other_constraints',
    'decision_deadline','source_ref','confirmation_reason'
  ] end;
  perform app.ppl_assert_keys(p_body,allowed,'/body');
  if p_revise then
    perform app.ppl_int64(p_body,'selling_case_id','/body',false);
    perform app.ppl_int64(p_body,'selling_case_revision_id','/body',false);
    perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  else
    perform app.ppl_required_text(
      p_body,'case_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_int64(p_body,'product_id','/body',false);
  end if;
  perform app.ppl_required_text(p_body,'title','/body',null,120);
  v:=app.ppl_decimal(p_body,'sale_price','/body',false,0);
  if v<0 then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body/sale_price'); end if;
  v:=app.ppl_decimal(p_body,'unit_or_set_cost','/body',false,0);
  if v<0 then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body/unit_or_set_cost'); end if;
  perform app.ppl_integer(p_body,'available_units','/body',true,1,2147483647);
  perform app.ppl_nullable_text(p_body,'promotion_description','/body',null,500);
  perform app.ppl_nullable_text(p_body,'other_constraints','/body',null,1000);
  perform app.ppl_timestamp(p_body,'decision_deadline','/body',true);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
end $$;

create function app.validate_hs_offer_body(p_body jsonb)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare mode text; starts_at timestamptz; ends_at timestamptz; v numeric;
begin
  perform app.ppl_assert_keys(p_body,array[
    'mode','selling_case_id','hs_offer_id','hs_offer_revision_id','offer_key',
    'channel_id','proposed_start','proposed_end','quote_expiry',
    'commission_model','commission_rate','fixed_fee','per_settled_unit_fee',
    'settlement_days','returns_terms','cancellation_terms','make_good_terms',
    'inventory_terms','exclusivity_terms','other_terms','state',
    'source_document_sha256','source_ref','confirmation_reason',
    'revision_reason'],'/body');
  if jsonb_typeof(p_body->'mode')<>'string' then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','기록 모드는 문자열이어야 합니다.','/body/mode'); end if;
  mode:=p_body->>'mode';
  if mode not in ('create','revise') then perform app.sp_raise_error(
    'PPL_INVALID_ENUM','기록 모드가 올바르지 않습니다.','/body/mode'); end if;
  perform app.ppl_int64(p_body,'selling_case_id','/body',false);
  if mode='create' then
    if p_body->'hs_offer_id'<>'null'::jsonb or
       p_body->'hs_offer_revision_id'<>'null'::jsonb then
      perform app.sp_raise_error(
        'PPL_INVALID_TYPE','새 제안의 ID는 null이어야 합니다.','/body/hs_offer_id');
    end if;
  else
    perform app.ppl_int64(p_body,'hs_offer_id','/body',false);
    perform app.ppl_int64(p_body,'hs_offer_revision_id','/body',false);
  end if;
  perform app.ppl_required_text(
    p_body,'offer_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_int64(p_body,'channel_id','/body',false);
  starts_at:=app.ppl_timestamp(p_body,'proposed_start','/body',false);
  ends_at:=app.ppl_timestamp(p_body,'proposed_end','/body',false);
  if ends_at<=starts_at then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','제안 종료는 시작 뒤여야 합니다.','/body/proposed_end'); end if;
  perform app.ppl_date(p_body,'quote_expiry','/body',true);
  if jsonb_typeof(p_body->'commission_model')<>'string' then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','수수료 모델은 문자열이어야 합니다.','/body/commission_model');
  end if;
  if p_body->>'commission_model' not in
     ('정률','반특','완특','직매입','반반특','정액') then
    perform app.sp_raise_error(
      'PPL_INVALID_ENUM','수수료 모델이 올바르지 않습니다.','/body/commission_model');
  end if;
  v:=app.ppl_decimal(p_body,'commission_rate','/body',true,8);
  if v<0 then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','음수 수수료는 허용되지 않습니다.','/body/commission_rate'); end if;
  v:=app.ppl_decimal(p_body,'fixed_fee','/body',true,0);
  if v<0 then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','음수 수수료는 허용되지 않습니다.','/body/fixed_fee'); end if;
  v:=app.ppl_decimal(p_body,'per_settled_unit_fee','/body',true,0);
  if v<0 then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','음수 수수료는 허용되지 않습니다.','/body/per_settled_unit_fee'); end if;
  perform app.ppl_integer(p_body,'settlement_days','/body',true,0,365);
  perform app.ppl_nullable_text(p_body,'returns_terms','/body',null,500);
  perform app.ppl_nullable_text(p_body,'cancellation_terms','/body',null,500);
  perform app.ppl_nullable_text(p_body,'make_good_terms','/body',null,500);
  perform app.ppl_nullable_text(p_body,'inventory_terms','/body',null,500);
  perform app.ppl_nullable_text(p_body,'exclusivity_terms','/body',null,500);
  perform app.ppl_nullable_text(p_body,'other_terms','/body',null,1000);
  if jsonb_typeof(p_body->'state')<>'string' then perform app.sp_raise_error(
    'PPL_INVALID_TYPE','제안 상태는 문자열이어야 합니다.','/body/state'); end if;
  if p_body->>'state' not in ('draft','confirmed','withdrawn','expired') then
    perform app.sp_raise_error(
      'PPL_INVALID_ENUM','제안 상태가 올바르지 않습니다.','/body/state');
  end if;
  perform app.ppl_nullable_text(
    p_body,'source_document_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
  perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
end $$;

create function app.validate_selling_package_links_body(p_body jsonb)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare item jsonb; item_path text; ref text; seen text[]:='{}';
        deliverable jsonb; deliverable_ids bigint[]; previous bigint;
        i bigint; j bigint; current_id bigint;
begin
  perform app.ppl_assert_keys(p_body,array[
    'selling_case_revision_id','prior_link_set_id','links',
    'confirmation_reason'],'/body');
  perform app.ppl_int64(p_body,'selling_case_revision_id','/body',false);
  perform app.ppl_int64(p_body,'prior_link_set_id','/body',true);
  if jsonb_typeof(p_body->'links')<>'array' or
     jsonb_array_length(p_body->'links')>200 then
    perform app.sp_raise_error(
      'PPL_PAYLOAD_LIMIT','연결 수가 허용 범위를 벗어났습니다.','/body/links');
  end if;
  for item,i in select value,ordinality
    from jsonb_array_elements(p_body->'links') with ordinality
  loop
    item_path:='/body/links/'||(i-1)::text;
    perform app.ppl_assert_keys(item,array[
      'client_ref','hs_offer_revision_id','ppl_choice_set_revision_id',
      'ppl_offer_revision_id','ppl_deliverable_ids','source_ref'],item_path);
    ref:=app.ppl_required_text(
      item,'client_ref',item_path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if ref=any(seen) then perform app.sp_raise_error(
      'PPL_DUPLICATE_KEY','연결 참조가 중복되었습니다.',item_path||'/client_ref');
    end if;
    seen:=array_append(seen,ref);
    perform app.ppl_int64(item,'hs_offer_revision_id',item_path,false);
    perform app.ppl_int64(item,'ppl_choice_set_revision_id',item_path,false);
    perform app.ppl_int64(item,'ppl_offer_revision_id',item_path,false);
    if jsonb_typeof(item->'ppl_deliverable_ids')<>'array' or
       jsonb_array_length(item->'ppl_deliverable_ids') not between 1 and 200 then
      perform app.sp_raise_error(
        'PPL_INVALID_TYPE','제공 항목 ID 배열이 필요합니다.',
        item_path||'/ppl_deliverable_ids');
    end if;
    deliverable_ids:='{}'; previous:=null;
    for deliverable,j in select value,ordinality
      from jsonb_array_elements(item->'ppl_deliverable_ids') with ordinality
    loop
      current_id:=app.ppl_int64(
        jsonb_build_object('id',deliverable),'id',
        item_path||'/ppl_deliverable_ids/'||(j-1)::text,false);
      if previous is not null and current_id<=previous then
        perform app.sp_raise_error(
          'PPL_INVALID_TYPE','제공 항목 ID는 정렬된 고유 배열이어야 합니다.',
          item_path||'/ppl_deliverable_ids/'||(j-1)::text);
      end if;
      deliverable_ids:=array_append(deliverable_ids,current_id);
      previous:=current_id;
    end loop;
    perform app.ppl_nullable_text(item,'source_ref',item_path,null,500);
  end loop;
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
end $$;

create function biz._record_selling_case_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid,p_create boolean
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_case bigint; v_parent bigint; v_revision bigint; v_no integer;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_create then
    if p_expected_head_id is not null then perform app.sp_raise_error(
      'PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id');
    end if;
    perform 1 from biz.products
     where id=app.ppl_int64(p_body,'product_id','/body',false) for key share;
    if not found then perform app.sp_raise_error(
      'PPL_NOT_FOUND','상품을 찾을 수 없습니다.','/body/product_id'); end if;
    insert into biz.selling_cases(case_key,product_id,created_by)
    values(p_body->>'case_key',
      app.ppl_int64(p_body,'product_id','/body',false),p_actor)
    returning id into v_case;
    v_parent:=null; v_no:=1;
  else
    v_case:=app.ppl_int64(p_body,'selling_case_id','/body',false);
    perform 1 from biz.selling_cases where id=v_case for update;
    if not found then perform app.sp_raise_error(
      'PPL_NOT_FOUND','판매 판단을 찾을 수 없습니다.','/body/selling_case_id'); end if;
    select id,revision_no into v_parent,v_no
      from biz.selling_case_revisions r
     where r.selling_case_id=v_case and not exists(
       select 1 from biz.selling_case_revisions s where s.supersedes_id=r.id);
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from app.ppl_int64(
         p_body,'selling_case_revision_id','/body',false) then
      perform app.sp_raise_error(
        'PPL_STALE_HEAD','최신 판매 판단 개정이 바뀌었습니다.',
        '/expected_head_id',
        jsonb_build_object('actual_head_id',v_parent,
                           'expected_head_id',p_expected_head_id));
    end if;
    v_no:=v_no+1;
  end if;
  insert into biz.selling_case_revisions(
    selling_case_id,revision_no,supersedes_id,title,sale_price,
    unit_or_set_cost,available_units,promotion_description,other_constraints,
    decision_deadline,source_ref,confirmation_reason,revision_reason,created_by)
  values(v_case,v_no,v_parent,p_body->>'title',
    app.ppl_decimal(p_body,'sale_price','/body',false,0),
    app.ppl_decimal(p_body,'unit_or_set_cost','/body',false,0),
    app.ppl_integer(p_body,'available_units','/body',true,1,2147483647),
    p_body->>'promotion_description',p_body->>'other_constraints',
    app.ppl_timestamp(p_body,'decision_deadline','/body',true),
    p_body->>'source_ref',p_body->>'confirmation_reason',
    coalesce(p_body->>'revision_reason',p_body->>'confirmation_reason'),p_actor)
  returning id into v_revision;
  return jsonb_build_object(
    'selling_case_id',v_case,'selling_case_revision_id',v_revision);
end $$;

create function biz._record_hs_offer_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_case bigint; v_case_revision bigint; v_offer bigint;
        v_parent bigint; v_revision bigint; v_no integer; v_mode text;
begin
  perform app.ppl_reference_snapshot_lock();
  v_case:=app.ppl_int64(p_body,'selling_case_id','/body',false);
  perform 1 from biz.selling_cases where id=v_case for update;
  if not found then perform app.sp_raise_error(
    'PPL_NOT_FOUND','판매 판단을 찾을 수 없습니다.','/body/selling_case_id'); end if;
  select id into v_case_revision from biz.selling_case_revisions r
   where r.selling_case_id=v_case and not exists(
     select 1 from biz.selling_case_revisions s where s.supersedes_id=r.id);
  if v_case_revision is null then perform app.sp_raise_error(
    'PPL_NOT_FOUND','판매 판단 최신 개정을 찾을 수 없습니다.',
    '/body/selling_case_id'); end if;
  perform 1 from biz.channels
   where id=app.ppl_int64(p_body,'channel_id','/body',false) for key share;
  if not found then perform app.sp_raise_error(
    'PPL_NOT_FOUND','채널을 찾을 수 없습니다.','/body/channel_id'); end if;
  v_mode:=p_body->>'mode';
  if v_mode='create' then
    if p_expected_head_id is not null then perform app.sp_raise_error(
      'PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id');
    end if;
    insert into biz.hs_offers(selling_case_id,offer_key,created_by)
    values(v_case,p_body->>'offer_key',p_actor) returning id into v_offer;
    v_parent:=null; v_no:=1;
  else
    v_offer:=app.ppl_int64(p_body,'hs_offer_id','/body',false);
    perform 1 from biz.hs_offers where id=v_offer and selling_case_id=v_case
      and offer_key=p_body->>'offer_key' for update;
    if not found then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','홈쇼핑 제안이 판매 판단 범위와 다릅니다.',
      '/body/hs_offer_id'); end if;
    select id,revision_no into v_parent,v_no from biz.hs_offer_revisions r
     where r.hs_offer_id=v_offer and not exists(
       select 1 from biz.hs_offer_revisions s where s.supersedes_id=r.id);
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from app.ppl_int64(
         p_body,'hs_offer_revision_id','/body',false) then
      perform app.sp_raise_error(
        'PPL_STALE_HEAD','최신 홈쇼핑 제안 개정이 바뀌었습니다.',
        '/expected_head_id',
        jsonb_build_object('actual_head_id',v_parent,
                           'expected_head_id',p_expected_head_id));
    end if;
    v_no:=v_no+1;
  end if;
  insert into biz.hs_offer_revisions(
    hs_offer_id,revision_no,supersedes_id,selling_case_revision_id,channel_id,
    proposed_start,proposed_end,quote_expiry,commission_model,commission_rate,
    fixed_fee,per_settled_unit_fee,settlement_days,returns_terms,
    cancellation_terms,make_good_terms,inventory_terms,exclusivity_terms,
    other_terms,state,source_document_sha256,source_ref,confirmation_reason,
    revision_reason,created_by)
  values(v_offer,v_no,v_parent,v_case_revision,
    app.ppl_int64(p_body,'channel_id','/body',false),
    app.ppl_timestamp(p_body,'proposed_start','/body',false),
    app.ppl_timestamp(p_body,'proposed_end','/body',false),
    app.ppl_date(p_body,'quote_expiry','/body',true),
    p_body->>'commission_model',
    app.ppl_decimal(p_body,'commission_rate','/body',true,8),
    app.ppl_decimal(p_body,'fixed_fee','/body',true,0),
    app.ppl_decimal(p_body,'per_settled_unit_fee','/body',true,0),
    app.ppl_integer(p_body,'settlement_days','/body',true,0,365),
    p_body->>'returns_terms',p_body->>'cancellation_terms',
    p_body->>'make_good_terms',p_body->>'inventory_terms',
    p_body->>'exclusivity_terms',p_body->>'other_terms',p_body->>'state',
    p_body->>'source_document_sha256',p_body->>'source_ref',
    p_body->>'confirmation_reason',p_body->>'revision_reason',p_actor)
  returning id into v_revision;
  return jsonb_build_object(
    'hs_offer_id',v_offer,'hs_offer_revision_id',v_revision);
end $$;

create function biz._record_selling_package_candidate_links(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_case_revision bigint; v_case bigint; v_product bigint;
        v_parent bigint; v_no integer; v_link_set bigint;
        v_prior bigint; item jsonb; v_hs bigint; v_choice bigint;
        v_offer bigint; deliverable_ids bigint[]; deliverable jsonb;
        v_hs_start timestamptz; v_hs_end timestamptz;
        v_link_count integer:=0; v_no_ppl_count integer;
begin
  perform app.ppl_reference_snapshot_lock();
  v_case_revision:=app.ppl_int64(
    p_body,'selling_case_revision_id','/body',false);
  select c.id,c.product_id into v_case,v_product
    from biz.selling_case_revisions r
    join biz.selling_cases c on c.id=r.selling_case_id
   where r.id=v_case_revision;
  if not found then perform app.sp_raise_error(
    'PPL_NOT_FOUND','판매 판단 개정을 찾을 수 없습니다.',
    '/body/selling_case_revision_id'); end if;
  perform 1 from biz.selling_cases where id=v_case for update;
  if not exists(
    select 1 from biz.selling_case_revisions r
     where r.id=v_case_revision and not exists(
       select 1 from biz.selling_case_revisions s where s.supersedes_id=r.id)
  ) then perform app.sp_raise_error(
    'PPL_STALE_HEAD','판매 판단 개정이 최신이 아닙니다.',
    '/body/selling_case_revision_id'); end if;
  select id,revision_no into v_parent,v_no
    from biz.selling_package_link_sets r
   where r.selling_case_revision_id=v_case_revision and not exists(
     select 1 from biz.selling_package_link_sets s where s.supersedes_id=r.id);
  v_prior:=app.ppl_int64(p_body,'prior_link_set_id','/body',true);
  if v_parent is distinct from v_prior or
     p_expected_head_id is distinct from v_prior then
    perform app.sp_raise_error(
      'PPL_STALE_HEAD','최신 패키지 연결 집합이 바뀌었습니다.',
      '/expected_head_id',
      jsonb_build_object('actual_head_id',v_parent,
                         'expected_head_id',p_expected_head_id));
  end if;
  v_no:=coalesce(v_no,0)+1;
  insert into biz.selling_package_link_sets(
    selling_case_revision_id,revision_no,supersedes_id,
    confirmation_reason,created_by)
  values(v_case_revision,v_no,v_parent,p_body->>'confirmation_reason',p_actor)
  returning id into v_link_set;

  for item in select value from jsonb_array_elements(p_body->'links')
  loop
    v_hs:=app.ppl_int64(item,'hs_offer_revision_id','/body/links',false);
    select r.proposed_start,r.proposed_end into v_hs_start,v_hs_end
      from biz.hs_offer_revisions r
      join biz.hs_offers o on o.id=r.hs_offer_id
     where r.id=v_hs and o.selling_case_id=v_case and
       r.selling_case_revision_id=v_case_revision and r.state='confirmed' and
       not exists(select 1 from biz.hs_offer_revisions s
                   where s.supersedes_id=r.id);
    if not found then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','현재 확정 홈쇼핑 제안이 아닙니다.',
      '/body/links/hs_offer_revision_id'); end if;
    v_choice:=app.ppl_int64(
      item,'ppl_choice_set_revision_id','/body/links',false);
    if not exists(
      select 1 from biz.ppl_choice_set_revisions r
      join biz.ppl_choice_sets c on c.id=r.choice_set_id
      where r.id=v_choice and c.product_id=v_product and not exists(
        select 1 from biz.ppl_choice_set_revisions s where s.supersedes_id=r.id)
    ) then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','현재 상품의 PPL 선택 개정이 아닙니다.',
      '/body/links/ppl_choice_set_revision_id'); end if;
    v_offer:=app.ppl_int64(item,'ppl_offer_revision_id','/body/links',false);
    if not exists(
      select 1 from biz.ppl_offer_revisions r
      join biz.ppl_offer_options o on o.id=r.option_id
      join biz.ppl_choice_set_revisions c on c.choice_set_id=o.choice_set_id
      where r.id=v_offer and c.id=v_choice and r.state='confirmed' and
        not exists(select 1 from biz.ppl_offer_revisions s
                    where s.supersedes_id=r.id)
    ) then perform app.sp_raise_error(
      'PPL_STALE_HEAD','PPL 제안 개정이 현재 범위와 다릅니다.',
      '/body/links/ppl_offer_revision_id'); end if;
    select array_agg((value#>>'{}')::bigint order by ordinality)
      into deliverable_ids
      from jsonb_array_elements(item->'ppl_deliverable_ids') with ordinality;
    if exists(
      select 1 from unnest(deliverable_ids) as u(deliverable_id)
      left join biz.ppl_offer_deliverables d
        on d.id=u.deliverable_id and d.offer_revision_id=v_offer
       and d.proposed_air_start>=v_hs_start and d.proposed_air_end<=v_hs_end
      where d.id is null
    ) then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','PPL 제공 항목이 제안 또는 시간 범위와 다릅니다.',
      '/body/links/ppl_deliverable_ids'); end if;
    insert into biz.selling_package_candidate_links(
      link_set_id,client_ref,hs_offer_revision_id,ppl_choice_set_revision_id,
      ppl_offer_revision_id,ppl_deliverable_ids,source_ref,created_by)
    values(v_link_set,item->>'client_ref',v_hs,v_choice,v_offer,
      deliverable_ids,item->>'source_ref',p_actor);
    v_link_count:=v_link_count+1;
  end loop;
  select count(*) into v_no_ppl_count
    from biz.hs_offer_revisions r join biz.hs_offers o on o.id=r.hs_offer_id
   where o.selling_case_id=v_case and
     r.selling_case_revision_id=v_case_revision and r.state='confirmed' and
     not exists(select 1 from biz.hs_offer_revisions s where s.supersedes_id=r.id);
  return jsonb_build_object(
    'link_set_id',v_link_set,'link_count',v_link_count,
    'generated_no_ppl_count',v_no_ppl_count);
end $$;

create function biz.create_selling_case(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'create_selling_case');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_selling_case_body(p_command->'body',false);
  data:=biz._record_selling_case_revision(
    p_command->'body',c.expected_head_id,c.actor,true);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  if es='23505' and ec='selling_cases_key_unique' then
    perform app.sp_raise_error(
      'PPL_DUPLICATE_KEY','판매 판단 키가 중복되었습니다.','/body/case_key');
  end if;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.revise_selling_case(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'revise_selling_case');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_selling_case_body(p_command->'body',true);
  data:=biz._record_selling_case_revision(
    p_command->'body',c.expected_head_id,c.actor,false);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.record_hs_offer_revision(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'record_hs_offer_revision');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_hs_offer_body(p_command->'body');
  data:=biz._record_hs_offer_revision(
    p_command->'body',c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  if es='23505' and ec='hs_offers_key_unique' then
    perform app.sp_raise_error(
      'PPL_DUPLICATE_KEY','홈쇼핑 제안 키가 중복되었습니다.','/body/offer_key');
  end if;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.record_selling_package_candidate_links(
  p_command jsonb
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'record_selling_package_candidate_links');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_selling_package_links_body(p_command->'body');
  data:=biz._record_selling_package_candidate_links(
    p_command->'body',c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  if es='23505' and ec='selling_package_link_ref_unique' then
    perform app.sp_raise_error(
      'PPL_DUPLICATE_KEY','패키지 연결 참조가 중복되었습니다.','/body/links');
  end if;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

alter table app.command_receipts drop constraint receipt_operation_check;
alter table app.command_receipts add constraint receipt_operation_check
check(operation in (
  'create_ppl_vendor','revise_ppl_vendor','create_ppl_choice_set',
  'revise_ppl_choice_set','record_ppl_offer_revision',
  'record_ppl_manual_scenarios','create_ppl_formula_version',
  'approve_ppl_formula_version','create_ppl_risk_policy',
  'approve_ppl_risk_policy','activate_ppl_policy_pair',
  'record_ppl_initial_format_ruling','seal_ppl_offer_evaluation',
  'record_ppl_owner_decision','approve_ppl_offer_import',
  'create_selling_case','revise_selling_case',
  'record_hs_offer_revision','record_selling_package_candidate_links'
));

do $$
declare t text;
begin
  foreach t in array array[
    'selling_cases','selling_case_revisions','hs_offers','hs_offer_revisions',
    'selling_package_link_sets','selling_package_candidate_links'
  ] loop
    execute format('alter table biz.%I enable row level security',t);
    execute format(
      'revoke all on table biz.%I from public,anon,authenticated',t);
    execute format(
      'revoke all on sequence biz.%I_id_seq from public,anon,authenticated',t);
    execute format(
      'create trigger %I before update or delete on biz.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on biz.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

revoke all on table
  biz.selling_case_heads,biz.hs_offer_heads,
  biz.selling_package_link_set_heads
  from public,anon,authenticated;
revoke execute on function
  app.sp_raise_error(text,text,text,jsonb,text),
  app.sp_rethrow_or_redact(text,text,text,text,text,text),
  app.validate_selling_case_body(jsonb,boolean),
  app.validate_hs_offer_body(jsonb),
  app.validate_selling_package_links_body(jsonb),
  biz.enforce_selling_case_revision_chain(),
  biz.enforce_hs_offer_revision_chain(),
  biz.enforce_selling_package_link_set_chain(),
  biz._record_selling_case_revision(jsonb,bigint,uuid,boolean),
  biz._record_hs_offer_revision(jsonb,bigint,uuid),
  biz._record_selling_package_candidate_links(jsonb,bigint,uuid)
  from public,anon,authenticated;
revoke execute on function
  biz.create_selling_case(jsonb),biz.revise_selling_case(jsonb),
  biz.record_hs_offer_revision(jsonb),
  biz.record_selling_package_candidate_links(jsonb)
  from public,anon;
grant execute on function
  biz.create_selling_case(jsonb),biz.revise_selling_case(jsonb),
  biz.record_hs_offer_revision(jsonb),
  biz.record_selling_package_candidate_links(jsonb)
  to authenticated;
