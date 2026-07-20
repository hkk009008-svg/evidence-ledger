-- Private one-user owner settings facade. This migration is additive and does
-- not widen either ordinary client contract.

create function app.owner_settings_raise_error(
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
      'code',p_code,'detail',p_detail,'message_ko',p_message_ko,'path',p_path
    )::text,
    hint='owner-settings-api-v1';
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
  'create_selling_case','revise_selling_case','record_hs_offer_revision',
  'record_selling_package_candidate_links',
  'record_selling_package_manual_scenarios',
  'seal_selling_package_evaluation','record_selling_package_owner_decision',
  'save_owner_settings_field','review_owner_settings_draft',
  'activate_owner_settings_draft','restore_owner_settings_version'
));

create function app.owner_settings_rethrow_or_redact(
  p_sqlstate text,p_message text,p_detail_text text,p_hint text,
  p_schema_name text,p_constraint_name text
) returns void
language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare
  v_detail jsonb;
  v_valid boolean:=false;
  v_message text;
  v_codes constant text[]:=array[
    'PPL_NOT_MEMBER','PPL_NOT_OWNER','PPL_SCHEMA_UNSUPPORTED',
    'PPL_UNKNOWN_FIELD','PPL_INVALID_TYPE','PPL_INVALID_ENUM',
    'PPL_DUPLICATE_KEY','PPL_MISSING_INFO','PPL_DIGEST_MISMATCH',
    'PPL_STALE_HEAD','PPL_IDEMPOTENCY_CONFLICT','PPL_INVALID_CURSOR',
    'PPL_NOT_FOUND','PPL_POLICY_INACTIVE','PPL_INTERNAL'
  ];
begin
  begin
    if p_message=any(v_codes) and p_sqlstate in ('P0001','42501') and
       p_hint in ('owner-settings-api-v1','ppl-offer-api-v1',
                  'selling-package-api-v1') then
      v_detail:=p_detail_text::jsonb;
      v_valid:=jsonb_typeof(v_detail)='object' and
        v_detail->>'code'=p_message;
    end if;
  exception when others then
    v_valid:=false;
  end;
  if v_valid then
    v_message:=case p_message
      when 'PPL_NOT_MEMBER' then '활성 사용자만 이용할 수 있습니다.'
      when 'PPL_NOT_OWNER' then '현재 소유자만 이용할 수 있습니다.'
      when 'PPL_SCHEMA_UNSUPPORTED' then '지원하지 않는 설정 스키마 버전입니다.'
      when 'PPL_UNKNOWN_FIELD' then '허용되지 않은 설정 필드입니다.'
      when 'PPL_INVALID_TYPE' then '설정 값 형식이 올바르지 않습니다.'
      when 'PPL_INVALID_ENUM' then '설정 선택값이 올바르지 않습니다.'
      when 'PPL_DUPLICATE_KEY' then '설정 필드가 중복되었습니다.'
      when 'PPL_MISSING_INFO' then '설정 필요: 모든 필수 값을 입력해야 합니다.'
      when 'PPL_DIGEST_MISMATCH' then '검토한 설정과 현재 설정이 일치하지 않습니다.'
      when 'PPL_STALE_HEAD' then '설정이 변경되었습니다. 다시 읽어 주세요.'
      when 'PPL_IDEMPOTENCY_CONFLICT' then '같은 요청 ID가 다른 설정 명령에 사용되었습니다.'
      when 'PPL_INVALID_CURSOR' then '설정 이력 커서가 올바르지 않습니다.'
      when 'PPL_NOT_FOUND' then '요청한 설정 기록을 찾을 수 없습니다.'
      when 'PPL_POLICY_INACTIVE' then '현재 정책을 복원할 수 없습니다.'
      else '설정을 처리할 수 없습니다.' end;
    perform app.owner_settings_raise_error(
      p_message,v_message,
      case when v_detail->'path'='null'::jsonb then null
           else v_detail->>'path' end,
      case when v_detail->'detail'='null'::jsonb then null
           else v_detail->'detail' end,
      case when p_message in ('PPL_NOT_MEMBER','PPL_NOT_OWNER')
           then '42501' else 'P0001' end);
  end if;
  perform app.owner_settings_raise_error(
    'PPL_INTERNAL','설정을 처리할 수 없습니다.',null,null,'P0001');
end $$;

create function decision.owner_settings_empty_fields() returns jsonb
language sql immutable
set search_path=pg_catalog,pg_temp as $$
  select jsonb_build_array(
    jsonb_build_object('code','linear_rate_regular','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','linear_rate_half_special','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','linear_rate_full_special','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','linear_rate_direct_purchase','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','linear_rate_half_split','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','choice_set_budget_krw','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','monthly_budget_krw','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','downside_limit_krw','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','experimental_budget_krw','state','unanswered',
      'value',null,'required_for_activation',true),
    jsonb_build_object('code','risk_reserve_krw','state','unanswered',
      'value',null,'required_for_activation',true)
  )
$$;

create function decision.owner_settings_validate_fields(p_fields jsonb)
returns jsonb
language plpgsql immutable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare
  v_expected constant text[]:=array[
    'linear_rate_regular','linear_rate_half_special',
    'linear_rate_full_special','linear_rate_direct_purchase',
    'linear_rate_half_split','choice_set_budget_krw','monthly_budget_krw',
    'downside_limit_krw','experimental_budget_krw','risk_reserve_krw'
  ];
  v_item jsonb;
  v_keys text[];
  v_code text;
  v_state text;
  v_value text;
  v_position integer;
begin
  if jsonb_typeof(p_fields) is distinct from 'array' or
     jsonb_array_length(p_fields)<>10 then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/fields');
  end if;
  for v_item,v_position in
    select value,ordinality::integer
      from jsonb_array_elements(p_fields) with ordinality
  loop
    if jsonb_typeof(v_item) is distinct from 'object' then
      perform app.owner_settings_raise_error(
        'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/fields');
    end if;
    select array_agg(key order by key) into v_keys
      from jsonb_object_keys(v_item) key;
    if v_keys is distinct from
       array['code','required_for_activation','state','value']::text[] then
      perform app.owner_settings_raise_error(
        'PPL_UNKNOWN_FIELD','허용되지 않은 설정 필드입니다.','/fields');
    end if;
    if jsonb_typeof(v_item->'code') is distinct from 'string' or
       v_item->>'code' is distinct from v_expected[v_position] then
      perform app.owner_settings_raise_error(
        'PPL_INVALID_ENUM','설정 선택값이 올바르지 않습니다.','/fields/code');
    end if;
    if v_item->'required_for_activation' is distinct from 'true'::jsonb then
      perform app.owner_settings_raise_error(
        'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.',
        '/fields/required_for_activation');
    end if;
    if jsonb_typeof(v_item->'state') is distinct from 'string' or
       v_item->>'state' not in ('unanswered','unknown','value') then
      perform app.owner_settings_raise_error(
        'PPL_INVALID_ENUM','설정 선택값이 올바르지 않습니다.','/fields/state');
    end if;
    v_code:=v_item->>'code'; v_state:=v_item->>'state';
    if v_state in ('unanswered','unknown') then
      if v_item->'value' is distinct from 'null'::jsonb then
        perform app.owner_settings_raise_error(
          'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/fields/value');
      end if;
    else
      if jsonb_typeof(v_item->'value') is distinct from 'string' then
        perform app.owner_settings_raise_error(
          'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/fields/value');
      end if;
      v_value:=v_item->>'value';
      if v_position<=5 then
        if v_value!~'^(0|[1-9][0-9]{0,17})(\.[0-9]{1,6})?$' or
           v_value::numeric<=0 then
          perform app.owner_settings_raise_error(
            'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/fields/value');
        end if;
      elsif v_value!~'^(0|[1-9][0-9]{0,17})$' then
        perform app.owner_settings_raise_error(
          'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/fields/value');
      end if;
    end if;
  end loop;
  return p_fields;
end $$;

create function decision.owner_settings_fields_digest(p_fields jsonb)
returns text language sql immutable strict
set search_path=decision,pg_catalog,pg_temp as $$
  select encode(public.digest(convert_to(
    decision.owner_settings_validate_fields(p_fields)::text,'UTF8'),'sha256'),'hex')
$$;

create table decision.owner_settings_draft_revisions (
  id bigint generated always as identity primary key,
  supersedes_id bigint unique references decision.owner_settings_draft_revisions(id)
    on delete restrict,
  base_activation_id bigint references decision.policy_pair_activation_events(id)
    on delete restrict,
  revision_no bigint not null,
  fields jsonb not null,
  fields_sha256 text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint owner_settings_draft_revision_positive check(revision_no>0),
  constraint owner_settings_draft_hash_check check(fields_sha256~'^[0-9a-f]{64}$')
);

create table decision.owner_settings_reviews (
  id bigint generated always as identity primary key,
  draft_revision_id bigint not null unique
    references decision.owner_settings_draft_revisions(id) on delete restrict,
  fields_sha256 text not null,
  reviewed_by uuid not null,
  review_reason text not null,
  reviewed_at timestamptz not null default app.ppl_reference_created_at(),
  constraint owner_settings_review_hash_check check(fields_sha256~'^[0-9a-f]{64}$'),
  constraint owner_settings_review_reason_check check(
    review_reason=btrim(review_reason) and
    char_length(review_reason) between 1 and 500)
);

create function decision.owner_settings_enforce_draft_insert()
returns trigger language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare v_parent decision.owner_settings_draft_revisions%rowtype;
begin
  new.fields:=decision.owner_settings_validate_fields(new.fields);
  if new.fields_sha256<>decision.owner_settings_fields_digest(new.fields) then
    perform app.owner_settings_raise_error(
      'PPL_DIGEST_MISMATCH','검토한 설정과 현재 설정이 일치하지 않습니다.',
      '/fields_sha256');
  end if;
  if new.supersedes_id is null then
    if new.revision_no<>1 or exists(
      select 1 from decision.owner_settings_draft_revisions) then
      perform app.owner_settings_raise_error(
        'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
        '/expected_head_id');
    end if;
  else
    select * into v_parent from decision.owner_settings_draft_revisions
     where id=new.supersedes_id for key share;
    if not found or new.revision_no<>v_parent.revision_no+1 or exists(
      select 1 from decision.owner_settings_draft_revisions
       where supersedes_id=v_parent.id) then
      perform app.owner_settings_raise_error(
        'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
        '/expected_head_id');
    end if;
  end if;
  return new;
end $$;

create function decision.owner_settings_enforce_review_insert()
returns trigger language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare v_hash text;
begin
  select fields_sha256 into v_hash
    from decision.owner_settings_draft_revisions
   where id=new.draft_revision_id for key share;
  if v_hash is null then
    perform app.owner_settings_raise_error(
      'PPL_NOT_FOUND','요청한 설정 기록을 찾을 수 없습니다.',
      '/body/draft_revision_id');
  end if;
  if new.fields_sha256<>v_hash then
    perform app.owner_settings_raise_error(
      'PPL_DIGEST_MISMATCH','검토한 설정과 현재 설정이 일치하지 않습니다.',
      '/body/fields_sha256');
  end if;
  return new;
end $$;

create trigger owner_settings_draft_insert_valid
before insert on decision.owner_settings_draft_revisions
for each row execute function decision.owner_settings_enforce_draft_insert();
create trigger owner_settings_review_insert_valid
before insert on decision.owner_settings_reviews
for each row execute function decision.owner_settings_enforce_review_insert();

do $$
declare v_table text;
begin
  foreach v_table in array array[
    'owner_settings_draft_revisions','owner_settings_reviews'
  ] loop
    execute format('alter table decision.%I enable row level security',v_table);
    execute format(
      'revoke all on table decision.%I from public,anon,authenticated',v_table);
    execute format(
      'revoke all on sequence decision.%I_id_seq from public,anon,authenticated',
      v_table);
    execute format(
      'create trigger %I before update or delete on decision.%I for each row execute function biz.ppl_block_mutation()',
      v_table||'_immutable',v_table);
    execute format(
      'create trigger %I before truncate on decision.%I for each statement execute function biz.ppl_block_mutation()',
      v_table||'_no_truncate',v_table);
  end loop;
end $$;

create function decision.owner_settings_current_draft()
returns setof decision.owner_settings_draft_revisions
language sql stable security definer
set search_path=decision,pg_catalog,pg_temp as $$
  select d.* from decision.owner_settings_draft_revisions d
   where not exists(
     select 1 from decision.owner_settings_draft_revisions s
      where s.supersedes_id=d.id)
   order by d.revision_no desc,d.id desc limit 1
$$;

create function decision.owner_settings_lock_single_owner() returns uuid
language plpgsql volatile security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare v_actor uuid:=auth.uid(); v_count integer; v_member app.members%rowtype;
begin
  perform pg_advisory_xact_lock(
    hashtextextended('app.members.active_limit',0));
  perform 1 from app.members where active order by user_id for update;
  select count(*) into v_count from app.members
   where active and role='owner';
  select * into v_member from app.members where user_id=v_actor for update;
  if v_count<>1 or not found or not v_member.active or v_member.role<>'owner' then
    perform app.owner_settings_raise_error(
      'PPL_NOT_OWNER','현재 소유자만 이용할 수 있습니다.',null,null,'42501');
  end if;
  return v_actor;
end $$;

create function decision.owner_settings_append_draft(
  p_fields jsonb,p_expected_head bigint,p_actor uuid,p_base_activation bigint
) returns jsonb
language plpgsql volatile security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare
  v_current decision.owner_settings_draft_revisions%rowtype;
  v_fields jsonb; v_hash text; v_id bigint; v_revision bigint;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_actor is distinct from decision.owner_settings_lock_single_owner() then
    perform app.owner_settings_raise_error(
      'PPL_NOT_OWNER','현재 소유자만 이용할 수 있습니다.',null,null,'42501');
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('decision.owner_settings.draft_chain',0));
  select * into v_current from decision.owner_settings_current_draft() for update;
  if p_expected_head is distinct from v_current.id then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/expected_head_id');
  end if;
  v_fields:=decision.owner_settings_validate_fields(p_fields);
  v_hash:=decision.owner_settings_fields_digest(v_fields);
  v_revision:=coalesce(v_current.revision_no,0)+1;
  insert into decision.owner_settings_draft_revisions(
    supersedes_id,base_activation_id,revision_no,fields,fields_sha256,created_by)
  values(v_current.id,p_base_activation,v_revision,v_fields,v_hash,p_actor)
  returning id into v_id;
  return jsonb_build_object(
    'draft_revision_id',v_id,
    'supersedes_draft_revision_id',v_current.id,
    'base_activation_id',p_base_activation,
    'draft_revision',v_revision,
    'fields_sha256',v_hash,
    'draft_state',case when exists(
      select 1 from jsonb_array_elements(v_fields) item
       where item->>'state'<>'value') then 'incomplete' else 'complete' end);
end $$;

create function biz.get_owner_settings_status() returns jsonb
language plpgsql stable security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  v_actor uuid:=auth.uid(); v_member app.members%rowtype;
  v_active decision.policy_pair_activation_events%rowtype;
  v_draft decision.owner_settings_draft_revisions%rowtype;
  v_review decision.owner_settings_reviews%rowtype;
  v_member_state text; v_read boolean:=false; v_mutate boolean:=false;
  v_owner_count integer:=0; v_fields jsonb:='[]'::jsonb;
  v_draft_state text:='incomplete'; v_format text;
  v_complete boolean:=false; v_reviewed boolean:=false; v_already_active boolean:=false;
begin
  select * into v_member from app.members where user_id=v_actor;
  if not found then v_member_state:='nonmember';
  elsif not v_member.active then v_member_state:='revoked';
  else
    v_member_state:=v_member.role;
    v_read:=v_member.role='owner';
  end if;
  if v_read then
    select count(*) into v_owner_count from app.members
     where active and role='owner';
    v_mutate:=v_owner_count=1;
    select * into v_active from decision._active_ppl_policy();
    v_format:=decision._ppl_effective_format_status();
    select * into v_draft from decision.owner_settings_current_draft();
    if v_draft.id is null then
      v_fields:=decision.owner_settings_empty_fields();
    else
      v_fields:=v_draft.fields;
      select * into v_review from decision.owner_settings_reviews
       where draft_revision_id=v_draft.id;
      v_complete:=not exists(
        select 1 from jsonb_array_elements(v_fields) item
         where item->>'state'<>'value');
      v_reviewed:=v_review.id is not null and
        v_review.fields_sha256=v_draft.fields_sha256;
      v_already_active:=exists(
        select 1 from decision.formula_versions f
         where f.version_label='owner_settings_formula_'||v_draft.id::text);
      v_draft_state:=case when v_reviewed then 'reviewed'
        when v_complete then 'complete' else 'incomplete' end;
    end if;
  end if;
  return jsonb_build_object(
    'schema_version',1,
    'data',jsonb_build_object(
      'contract_id','owner-settings-api-v1',
      'member_state',v_member_state,'can_read',v_read,'can_mutate',v_mutate,
      'active_formula_version_id',case when v_read then v_active.formula_version_id else null end,
      'active_risk_policy_id',case when v_read then v_active.risk_policy_id else null end,
      'active_policy_activation_id',case when v_read then v_active.id else null end,
      'active_format_status',case when v_read then coalesce(v_format,'owner_ruling_required')
        else 'owner_ruling_required' end,
      'draft_revision_id',case when v_read then v_draft.id else null end,
      'draft_revision',case when v_read then coalesce(v_draft.revision_no,0) else 0 end,
      'draft_state',case when v_read then v_draft_state else 'incomplete' end,
      'review_digest',case when v_read and v_reviewed then v_review.fields_sha256 else null end,
      'activation_ready',v_read and v_mutate and v_reviewed and v_complete and not v_already_active,
      'fields',case when v_read then v_fields else '[]'::jsonb end),
    'warnings','[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

create function biz.get_owner_settings_draft(p_request jsonb) returns jsonb
language plpgsql stable security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  v_id bigint; v_draft decision.owner_settings_draft_revisions%rowtype;
  v_review decision.owner_settings_reviews%rowtype;
  v_fields jsonb; v_complete boolean; v_state text;
begin
  perform app.require_active_owner();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','draft_revision_id'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.owner_settings_raise_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 설정 스키마 버전입니다.',
      '/schema_version');
  end if;
  v_id:=app.ppl_int64(p_request,'draft_revision_id','',true);
  if v_id is null then
    select * into v_draft from decision.owner_settings_current_draft();
  else
    select * into v_draft from decision.owner_settings_draft_revisions
     where id=v_id;
    if not found then
      perform app.owner_settings_raise_error(
        'PPL_NOT_FOUND','요청한 설정 기록을 찾을 수 없습니다.',
        '/draft_revision_id');
    end if;
  end if;
  if v_draft.id is null then
    v_fields:=decision.owner_settings_empty_fields();
    v_state:='incomplete';
  else
    v_fields:=v_draft.fields;
    select * into v_review from decision.owner_settings_reviews
     where draft_revision_id=v_draft.id;
    v_complete:=not exists(
      select 1 from jsonb_array_elements(v_fields) item
       where item->>'state'<>'value');
    v_state:=case when v_review.id is not null and
      v_review.fields_sha256=v_draft.fields_sha256 then 'reviewed'
      when v_complete then 'complete' else 'incomplete' end;
  end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'draft_revision_id',v_draft.id,
    'supersedes_draft_revision_id',v_draft.supersedes_id,
    'base_activation_id',v_draft.base_activation_id,
    'draft_revision',coalesce(v_draft.revision_no,0),
    'draft_state',v_state,'fields_sha256',v_draft.fields_sha256,
    'fields',v_fields,
    'created_at',case when v_draft.created_at is null then null
      else decision._ppl_utc(v_draft.created_at) end,
    'review_id',v_review.id,
    'review_digest',v_review.fields_sha256,
    'reviewed_at',case when v_review.reviewed_at is null then null
      else decision._ppl_utc(v_review.reviewed_at) end),
    'warnings','[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

create function biz.save_owner_settings_field(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  c app.ppl_command_context; v_actor uuid; v_body jsonb;
  v_current decision.owner_settings_draft_revisions%rowtype;
  v_code text; v_state text; v_value jsonb; v_fields jsonb; v_result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'save_owner_settings_field');
  v_actor:=decision.owner_settings_lock_single_owner();
  if c.replay_response is not null then return c.replay_response; end if;
  v_body:=p_command->'body';
  perform app.ppl_assert_keys(v_body,array['field_code','state','value'],'/body');
  if jsonb_typeof(v_body->'field_code') is distinct from 'string' or
     v_body->>'field_code' not in (
       'linear_rate_regular','linear_rate_half_special',
       'linear_rate_full_special','linear_rate_direct_purchase',
       'linear_rate_half_split','choice_set_budget_krw','monthly_budget_krw',
       'downside_limit_krw','experimental_budget_krw','risk_reserve_krw') then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_ENUM','설정 선택값이 올바르지 않습니다.','/body/field_code');
  end if;
  if jsonb_typeof(v_body->'state') is distinct from 'string' or
     v_body->>'state' not in ('unknown','value') then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_ENUM','설정 선택값이 올바르지 않습니다.','/body/state');
  end if;
  v_code:=v_body->>'field_code'; v_state:=v_body->>'state';
  if v_state='unknown' and v_body->'value' is distinct from 'null'::jsonb then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/body/value');
  elsif v_state='value' and
        jsonb_typeof(v_body->'value') is distinct from 'string' then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/body/value');
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('decision.owner_settings.draft_chain',0));
  select * into v_current from decision.owner_settings_current_draft() for update;
  if c.expected_head_id is distinct from v_current.id then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/expected_head_id');
  end if;
  select jsonb_agg(
    case when item->>'code'=v_code then jsonb_build_object(
      'code',v_code,'state',v_state,'value',v_body->'value',
      'required_for_activation',true) else item end order by ordinality)
    into v_fields
    from jsonb_array_elements(coalesce(v_current.fields,
      decision.owner_settings_empty_fields())) with ordinality
      as source(item,ordinality);
  v_fields:=decision.owner_settings_validate_fields(v_fields);
  v_result:=decision.owner_settings_append_draft(
    v_fields,v_current.id,v_actor,null)-'base_activation_id';
  return app.ppl_finish_command(c,v_result,'[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

create function biz.review_owner_settings_draft(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  c app.ppl_command_context; v_actor uuid; v_body jsonb;
  v_current decision.owner_settings_draft_revisions%rowtype;
  v_draft_id bigint; v_hash text; v_reason text;
  v_review_id bigint; v_reviewed_at timestamptz; v_result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'review_owner_settings_draft');
  v_actor:=decision.owner_settings_lock_single_owner();
  if c.replay_response is not null then return c.replay_response; end if;
  v_body:=p_command->'body';
  perform app.ppl_assert_keys(
    v_body,array['draft_revision_id','fields_sha256','review_reason'],'/body');
  v_draft_id:=app.ppl_int64(v_body,'draft_revision_id','/body',false);
  v_hash:=app.ppl_required_text(
    v_body,'fields_sha256','/body','^[0-9a-f]{64}$',64);
  v_reason:=app.ppl_required_text(v_body,'review_reason','/body',null,500);
  perform pg_advisory_xact_lock(
    hashtextextended('decision.owner_settings.draft_chain',0));
  select * into v_current from decision.owner_settings_current_draft();
  perform 1 from decision.owner_settings_draft_revisions
   where id=v_current.id for update;
  if v_current.id is null or
     c.expected_head_id is distinct from v_current.id or
     v_draft_id is distinct from v_current.id then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/expected_head_id');
  end if;
  if v_hash<>v_current.fields_sha256 then
    perform app.owner_settings_raise_error(
      'PPL_DIGEST_MISMATCH','검토한 설정과 현재 설정이 일치하지 않습니다.',
      '/body/fields_sha256');
  end if;
  if exists(
    select 1 from jsonb_array_elements(v_current.fields) item
     where item->>'state'<>'value') then
    perform app.owner_settings_raise_error(
      'PPL_MISSING_INFO','설정 필요: 모든 필수 값을 입력해야 합니다.',
      '/body/draft_revision_id');
  end if;
  insert into decision.owner_settings_reviews(
    draft_revision_id,fields_sha256,reviewed_by,review_reason)
  values(v_current.id,v_current.fields_sha256,v_actor,v_reason)
  returning id,reviewed_at into v_review_id,v_reviewed_at;
  v_result:=jsonb_build_object(
    'review_id',v_review_id,'draft_revision_id',v_current.id,
    'review_digest',v_current.fields_sha256,
    'reviewed_at',decision._ppl_utc(v_reviewed_at));
  return app.ppl_finish_command(c,v_result,'[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    if v_es='23505' and v_ec='owner_settings_reviews_draft_revision_id_key' then
      perform app.owner_settings_raise_error(
        'PPL_DUPLICATE_KEY','설정 필드가 중복되었습니다.',
        '/body/draft_revision_id');
    end if;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

create function biz.get_owner_settings_command_result(p_request jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_actor uuid; v_operation text; v_request_id uuid; v_stored jsonb;
begin
  perform app.require_active_owner();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','operation','request_id'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.owner_settings_raise_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 설정 스키마 버전입니다.',
      '/schema_version');
  end if;
  if jsonb_typeof(p_request->'operation') is distinct from 'string' or
     p_request->>'operation' not in (
       'save_owner_settings_field','review_owner_settings_draft',
       'activate_owner_settings_draft','restore_owner_settings_version') then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_ENUM','설정 선택값이 올바르지 않습니다.','/operation');
  end if;
  if jsonb_typeof(p_request->'request_id') is distinct from 'string' or
     p_request->>'request_id'!~
       '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_TYPE','설정 값 형식이 올바르지 않습니다.','/request_id');
  end if;
  v_actor:=auth.uid(); v_operation:=p_request->>'operation';
  v_request_id:=(p_request->>'request_id')::uuid;
  perform pg_advisory_xact_lock(hashtextextended(
    v_actor::text||':'||v_operation||':'||v_request_id::text,0));
  select jsonb_set(success_envelope,'{replayed}','true'::jsonb,false)
    into v_stored from app.command_receipts
   where actor=v_actor and operation=v_operation and request_id=v_request_id;
  return jsonb_build_object('schema_version',1,'data',
    case when v_stored is null then
      jsonb_build_object('state','confirmed_absent','response',null)
    else jsonb_build_object('state','applied','response',v_stored) end,
    'warnings','[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

-- The legacy raw operation still permits one two-owner-v1 vote per owner.
-- Owner-settings activation needs a fresh single-owner-v1 ruling per immutable
-- policy version, so only the legacy quorum keeps the original uniqueness.
alter table decision.initial_format_rulings
  drop constraint initial_format_one_vote_per_owner;
create unique index initial_format_one_vote_per_owner
  on decision.initial_format_rulings(approved_by)
  where approval_quorum='two_owner_v1';

create function decision.owner_settings_policy_fields(p_activation_id bigint)
returns jsonb language plpgsql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare
  v_activation decision.policy_pair_activation_events%rowtype;
  v_formula decision.formula_versions%rowtype;
  v_risk decision.risk_policies%rowtype;
  v_rule_count integer; v_fields jsonb;
begin
  select * into v_activation from decision.policy_pair_activation_events
   where id=p_activation_id;
  if not found then return null; end if;
  select * into v_formula from decision.formula_versions
   where id=v_activation.formula_version_id
     and rule_set_sha256=v_activation.formula_rule_set_sha256;
  select * into v_risk from decision.risk_policies
   where id=v_activation.risk_policy_id
     and policy_sha256=v_activation.risk_policy_sha256;
  if v_formula.id is null or v_risk.id is null or
     v_formula.target_metric_code<>'incremental_campaign_contribution_krw' or
     not v_formula.scenario_input_net_of_returns or
     v_formula.package_allocation_mode<>
       'campaign_level_action_no_target_break_even' or
     v_formula.timing_basis<>
       'target_slot_with_booked_at_budget_commitment' or
     v_formula.scenario_mode<>'target_lines' or
     v_formula.counterfactual_method<>'owner_manual_without_ppl' or
     v_formula.scenario_input_scale<>6 or
     v_risk.choice_set_budget_amount is null or
     v_risk.monthly_budget_amount is null or
     v_risk.downside_limit_amount is null or
     v_risk.experimental_budget_amount is null or
     v_risk.risk_reserve_amount is null then
    return null;
  end if;
  select count(*) into v_rule_count
    from decision.formula_commission_rules r
   where r.formula_version_id=v_formula.id
     and r.commission_model in ('정률','반특','완특','직매입','반반특')
     and r.formula_kind='linear_rate' and r.rate is not null;
  if v_rule_count<>5 then return null; end if;
  v_fields:=jsonb_build_array(
    jsonb_build_object('code','linear_rate_regular','state','value','value',
      (select decision._ppl_decimal(rate)
         from decision.formula_commission_rules
        where formula_version_id=v_formula.id and commission_model='정률'),
      'required_for_activation',true),
    jsonb_build_object('code','linear_rate_half_special','state','value','value',
      (select decision._ppl_decimal(rate)
         from decision.formula_commission_rules
        where formula_version_id=v_formula.id and commission_model='반특'),
      'required_for_activation',true),
    jsonb_build_object('code','linear_rate_full_special','state','value','value',
      (select decision._ppl_decimal(rate)
         from decision.formula_commission_rules
        where formula_version_id=v_formula.id and commission_model='완특'),
      'required_for_activation',true),
    jsonb_build_object('code','linear_rate_direct_purchase','state','value','value',
      (select decision._ppl_decimal(rate)
         from decision.formula_commission_rules
        where formula_version_id=v_formula.id and commission_model='직매입'),
      'required_for_activation',true),
    jsonb_build_object('code','linear_rate_half_split','state','value','value',
      (select decision._ppl_decimal(rate)
         from decision.formula_commission_rules
        where formula_version_id=v_formula.id and commission_model='반반특'),
      'required_for_activation',true),
    jsonb_build_object('code','choice_set_budget_krw','state','value','value',
      decision._ppl_decimal(v_risk.choice_set_budget_amount),
      'required_for_activation',true),
    jsonb_build_object('code','monthly_budget_krw','state','value','value',
      decision._ppl_decimal(v_risk.monthly_budget_amount),
      'required_for_activation',true),
    jsonb_build_object('code','downside_limit_krw','state','value','value',
      decision._ppl_decimal(v_risk.downside_limit_amount),
      'required_for_activation',true),
    jsonb_build_object('code','experimental_budget_krw','state','value','value',
      decision._ppl_decimal(v_risk.experimental_budget_amount),
      'required_for_activation',true),
    jsonb_build_object('code','risk_reserve_krw','state','value','value',
      decision._ppl_decimal(v_risk.risk_reserve_amount),
      'required_for_activation',true));
  return decision.owner_settings_validate_fields(v_fields);
end $$;

-- Foundation already allows these server-owned composite eligibility facts in
-- risk_action_rules. Keep the shared body validator symmetric with that closed
-- table constraint so the approved six-row policy is validated, not bypassed.
create or replace function decision._validate_risk_body(b jsonb) returns void
language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r jsonb; expected integer:=1;
begin
  perform app.ppl_assert_keys(b,array[
    'version_label','choice_set_budget_amount','monthly_budget_amount',
    'downside_limit_amount','experimental_budget_amount','risk_reserve_amount',
    'manual_buy_allowed','pilot_booking_allowed','business_timezone',
    'monthly_budget_basis','action_truth_table','owner_ruling_ref'],'/body');
  perform app.ppl_required_text(
    b,'version_label','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  foreach r in array array[
    b->'choice_set_budget_amount',b->'monthly_budget_amount',
    b->'downside_limit_amount',b->'experimental_budget_amount',
    b->'risk_reserve_amount']
  loop
    if r<>'null'::jsonb and (jsonb_typeof(r)<>'string' or
       (r #>> '{}')!~'^(0|[1-9][0-9]*)$' or
       char_length(r #>> '{}')>18) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','예산은 음이 아닌 원화 문자열이어야 합니다.','/body');
    end if;
  end loop;
  perform app.ppl_boolean(b,'manual_buy_allowed','/body',false);
  perform app.ppl_boolean(b,'pilot_booking_allowed','/body',false);
  perform app.ppl_required_text(
    b,'business_timezone','/body','^[A-Za-z_]+(/[A-Za-z0-9_+\-]+)*$',64);
  if not exists(
    select 1 from pg_timezone_names where name=b->>'business_timezone') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','IANA 시간대가 올바르지 않습니다.',
      '/body/business_timezone');
  end if;
  if jsonb_typeof(b->'monthly_budget_basis')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','월 예산 기준은 문자열이어야 합니다.',
      '/body/monthly_budget_basis');
  end if;
  if b->>'monthly_budget_basis'<>'booked_at_calendar_month' then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','월 예산 기준이 올바르지 않습니다.',
      '/body/monthly_budget_basis');
  end if;
  perform app.ppl_required_text(b,'owner_ruling_ref','/body',null,500);
  if jsonb_typeof(b->'action_truth_table')<>'array' or
     jsonb_array_length(b->'action_truth_table') not between 1 and 50 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','행동 규칙은 1~50개여야 합니다.',
      '/body/action_truth_table');
  end if;
  for r in select value from jsonb_array_elements(b->'action_truth_table')
  loop
    perform app.ppl_assert_keys(r,array[
      'precedence','condition_code','comparison','threshold_source','action'],
      '/body/action_truth_table');
    if app.ppl_integer(
      r,'precedence','/body/action_truth_table',false,1,50)<>expected then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','행동 우선순위는 1부터 연속이어야 합니다.',
        '/body/action_truth_table/precedence');
    end if;
    expected:=expected+1;
    perform app.ppl_required_text(
      r,'condition_code','/body/action_truth_table',
      '^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_nullable_text(
      r,'threshold_source','/body/action_truth_table',
      '^[a-z][a-z0-9_-]{0,63}$',64);
    if r->>'condition_code' not in (
      'calculation_available','hard_constraint_failed','hard_constraint_unknown',
      'missing_critical_term','offer_expired','offer_withdrawn',
      'unsupported_objective','invalid_vat','invalid_scenario',
      'mixed_denominators','denominator_unavailable','choice_budget_exceeded',
      'monthly_budget_exceeded','experimental_budget_unavailable',
      'experimental_budget_exceeded','downside_cap_exceeded',
      'quote_above_ceiling','manual_buy_disabled','no_quote_curable_path',
      'all_in_cost','downside_loss','effective_downside_limit',
      'candidate_commitment','choice_spend','choice_budget','monthly_spend',
      'monthly_budget','experimental_spend','experimental_budget',
      'quoted_base_amount','scenario_based_quote_ceiling',
      'needs_info_required','hard_skip_required','buy_eligible','test_eligible',
      'negotiate_eligible','experimental_allowed','always') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','닫힌 위험 조건 키가 아닙니다.',
        '/body/action_truth_table/condition_code');
    end if;
    if r->'threshold_source'<>'null'::jsonb and
       r->>'threshold_source' not in (
      'all_in_cost','downside_loss','effective_downside_limit',
      'candidate_commitment','choice_spend','choice_budget','monthly_spend',
      'monthly_budget','experimental_spend','experimental_budget',
      'quoted_base_amount','scenario_based_quote_ceiling') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','닫힌 위험 임계값 키가 아닙니다.',
        '/body/action_truth_table/threshold_source');
    end if;
    if jsonb_typeof(r->'comparison')<>'string' or
       jsonb_typeof(r->'action')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','행동 규칙 열거 필드는 문자열이어야 합니다.',
        '/body/action_truth_table');
    end if;
    if r->>'comparison' not in (
       'lt','lte','eq','gte','gt','is_true','is_false','is_null','is_not_null') or
       r->>'action' not in ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','행동 규칙 열거값이 올바르지 않습니다.',
        '/body/action_truth_table');
    end if;
    if (r->>'comparison' in ('lt','lte','eq','gte','gt')) <>
       (r->'threshold_source'<>'null'::jsonb) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','숫자 비교에만 임계값 키가 필요합니다.',
        '/body/action_truth_table/threshold_source');
    end if;
  end loop;
end $$;

create function biz.activate_owner_settings_draft(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  c app.ppl_command_context; v_actor uuid; v_body jsonb;
  v_draft decision.owner_settings_draft_revisions%rowtype;
  v_review decision.owner_settings_reviews%rowtype;
  v_current_activation decision.policy_pair_activation_events%rowtype;
  v_draft_id bigint; v_review_id bigint; v_review_digest text; v_reason text;
  v_formula_body jsonb; v_risk_body jsonb; v_rule jsonb;
  v_formula_digest text; v_risk_digest text; v_format_digest text;
  v_formula_id bigint; v_risk_id bigint; v_formula_approval_id bigint;
  v_risk_approval_id bigint; v_ruling_id bigint; v_activation_id bigint;
  v_activated_at timestamptz; v_result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'activate_owner_settings_draft');
  v_actor:=decision.owner_settings_lock_single_owner();
  if c.replay_response is not null then return c.replay_response; end if;
  v_body:=p_command->'body';
  perform app.ppl_assert_keys(v_body,array[
    'draft_revision_id','review_id','review_digest','activation_reason'],'/body');
  v_draft_id:=app.ppl_int64(v_body,'draft_revision_id','/body',false);
  v_review_id:=app.ppl_int64(v_body,'review_id','/body',false);
  v_review_digest:=app.ppl_required_text(
    v_body,'review_digest','/body','^[0-9a-f]{64}$',64);
  v_reason:=app.ppl_required_text(
    v_body,'activation_reason','/body',null,500);

  perform pg_advisory_xact_lock(
    hashtextextended('decision.owner_settings.draft_chain',0));
  select * into v_draft from decision.owner_settings_current_draft();
  perform 1 from decision.owner_settings_draft_revisions
   where id=v_draft.id for update;
  if v_draft.id is null or v_draft.id<>v_draft_id then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/body/draft_revision_id');
  end if;
  select * into v_review from decision.owner_settings_reviews
   where id=v_review_id and draft_revision_id=v_draft.id for update;
  if v_review.id is null then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/body/review_id');
  end if;
  if v_review_digest<>v_review.fields_sha256 or
     v_review.fields_sha256<>v_draft.fields_sha256 then
    perform app.owner_settings_raise_error(
      'PPL_DIGEST_MISMATCH','검토한 설정과 현재 설정이 일치하지 않습니다.',
      '/body/review_digest');
  end if;
  if exists(select 1 from jsonb_array_elements(v_draft.fields) item
            where item->>'state'<>'value') then
    perform app.owner_settings_raise_error(
      'PPL_MISSING_INFO','설정 필요: 모든 필수 값을 입력해야 합니다.',
      '/body/draft_revision_id');
  end if;
  if exists(select 1 from decision.formula_versions
            where version_label='owner_settings_formula_'||v_draft.id::text) then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/body/draft_revision_id');
  end if;

  perform pg_advisory_xact_lock(
    hashtextextended('decision.policy_pair_activation',0));
  select * into v_current_activation
    from decision.policy_pair_activation_events a
   where not exists(
     select 1 from decision.policy_pair_activation_events s
      where s.supersedes_id=a.id)
   order by a.activated_at desc,a.id desc limit 1 for update;
  if c.expected_head_id is distinct from v_current_activation.id then
    perform app.owner_settings_raise_error(
      'PPL_STALE_HEAD','설정이 변경되었습니다. 다시 읽어 주세요.',
      '/expected_head_id');
  end if;

  v_formula_body:=jsonb_build_object(
    'version_label','owner_settings_formula_'||v_draft.id::text,
    'formula_doc_sha256',encode(public.digest(convert_to(
      'owner-settings-api-v1:formula-v1','UTF8'),'sha256'),'hex'),
    'target_metric_code','incremental_campaign_contribution_krw',
    'scenario_input_net_of_returns',true,
    'package_allocation_mode','campaign_level_action_no_target_break_even',
    'timing_basis','target_slot_with_booked_at_budget_commitment',
    'scenario_mode','target_lines',
    'counterfactual_method','owner_manual_without_ppl',
    'scenario_input_scale',6,
    'rules',(select jsonb_agg(jsonb_build_object(
      'rule_key',item->>'code',
      'commission_model',case item->>'code'
        when 'linear_rate_regular' then '정률'
        when 'linear_rate_half_special' then '반특'
        when 'linear_rate_full_special' then '완특'
        when 'linear_rate_direct_purchase' then '직매입'
        when 'linear_rate_half_split' then '반반특' end,
      'formula_kind','linear_rate','metric_code','incremental_settled_sales',
      'unit_code','krw','rate',item->>'value','contribution_per_unit',null,
      'scale',6,'rounding_mode','half_up','rounding_point','final_only',
      'final_money_scale',0,'threshold_basis','post_round',
      'break_even_unit_rounding','not_applicable') order by ordinality)
      from jsonb_array_elements(v_draft.fields) with ordinality as x(item,ordinality)
      where ordinality<=5),
    'owner_ruling_ref','owner-settings-api-v1:draft:'||v_draft.id::text);
  perform decision._validate_formula_body(v_formula_body);
  v_formula_digest:=decision._formula_contract_digest(v_formula_body);
  insert into decision.formula_versions(
    version_label,formula_doc_sha256,rule_set_sha256,target_metric_code,
    scenario_input_net_of_returns,package_allocation_mode,timing_basis,
    scenario_mode,counterfactual_method,scenario_input_scale,
    owner_ruling_ref,created_by)
  values(v_formula_body->>'version_label',v_formula_body->>'formula_doc_sha256',
    v_formula_digest,v_formula_body->>'target_metric_code',true,
    v_formula_body->>'package_allocation_mode',v_formula_body->>'timing_basis',
    v_formula_body->>'scenario_mode',v_formula_body->>'counterfactual_method',6,
    v_formula_body->>'owner_ruling_ref',v_actor)
  returning id into v_formula_id;
  for v_rule in select value from jsonb_array_elements(v_formula_body->'rules')
                order by value->>'rule_key' loop
    insert into decision.formula_commission_rules(
      formula_version_id,rule_key,commission_model,formula_kind,metric_code,
      unit_code,rate,contribution_per_unit,scale,rounding_mode,rounding_point,
      final_money_scale,threshold_basis,break_even_unit_rounding)
    values(v_formula_id,v_rule->>'rule_key',v_rule->>'commission_model',
      'linear_rate','incremental_settled_sales','krw',(v_rule->>'rate')::numeric,
      null,6,'half_up','final_only',0,'post_round','not_applicable');
  end loop;
  insert into decision.formula_approvals(
    formula_version_id,rule_set_sha256,approved_by,approval_reason)
  values(v_formula_id,v_formula_digest,v_actor,v_reason)
  returning id into v_formula_approval_id;

  v_risk_body:=jsonb_build_object(
    'version_label','owner_settings_risk_'||v_draft.id::text,
    'choice_set_budget_amount',v_draft.fields->5->>'value',
    'monthly_budget_amount',v_draft.fields->6->>'value',
    'downside_limit_amount',v_draft.fields->7->>'value',
    'experimental_budget_amount',v_draft.fields->8->>'value',
    'risk_reserve_amount',v_draft.fields->9->>'value',
    'manual_buy_allowed',true,'pilot_booking_allowed',true,
    'business_timezone','Asia/Seoul',
    'monthly_budget_basis','booked_at_calendar_month',
    'action_truth_table',jsonb_build_array(
      jsonb_build_object('precedence',1,'condition_code','needs_info_required',
        'comparison','is_true','threshold_source',null,'action','NEEDS_INFO'),
      jsonb_build_object('precedence',2,'condition_code','hard_skip_required',
        'comparison','is_true','threshold_source',null,'action','SKIP'),
      jsonb_build_object('precedence',3,'condition_code','buy_eligible',
        'comparison','is_true','threshold_source',null,'action','BUY'),
      jsonb_build_object('precedence',4,'condition_code','test_eligible',
        'comparison','is_true','threshold_source',null,'action','TEST'),
      jsonb_build_object('precedence',5,'condition_code','negotiate_eligible',
        'comparison','is_true','threshold_source',null,'action','NEGOTIATE'),
      jsonb_build_object('precedence',6,'condition_code','always',
        'comparison','is_true','threshold_source',null,'action','SKIP')),
    'owner_ruling_ref','owner-settings-api-v1:draft:'||v_draft.id::text);
  perform decision._validate_risk_body(v_risk_body);
  v_risk_digest:=decision._risk_policy_digest(v_risk_body);
  insert into decision.risk_policies(
    version_label,choice_set_budget_amount,monthly_budget_amount,
    downside_limit_amount,experimental_budget_amount,risk_reserve_amount,
    manual_buy_allowed,pilot_booking_allowed,business_timezone,
    monthly_budget_basis,action_truth_table,policy_sha256,owner_ruling_ref,
    created_by)
  values(v_risk_body->>'version_label',
    (v_risk_body->>'choice_set_budget_amount')::numeric,
    (v_risk_body->>'monthly_budget_amount')::numeric,
    (v_risk_body->>'downside_limit_amount')::numeric,
    (v_risk_body->>'experimental_budget_amount')::numeric,
    (v_risk_body->>'risk_reserve_amount')::numeric,true,true,'Asia/Seoul',
    'booked_at_calendar_month',v_risk_body->'action_truth_table',v_risk_digest,
    v_risk_body->>'owner_ruling_ref',v_actor)
  returning id into v_risk_id;
  for v_rule in select value from jsonb_array_elements(
    v_risk_body->'action_truth_table') order by (value->>'precedence')::integer
  loop
    insert into decision.risk_action_rules(
      risk_policy_id,precedence,condition_code,comparison,threshold_source,action)
    values(v_risk_id,(v_rule->>'precedence')::smallint,
      v_rule->>'condition_code',v_rule->>'comparison',
      v_rule->>'threshold_source',v_rule->>'action');
  end loop;
  insert into decision.risk_policy_approvals(
    risk_policy_id,policy_sha256,approved_by,approval_reason)
  values(v_risk_id,v_risk_digest,v_actor,v_reason)
  returning id into v_risk_approval_id;

  v_format_digest:=encode(public.digest(convert_to(
    jsonb_build_object('approval_quorum','single_owner_v1',
      'format_status','manual_only')::text,'UTF8'),'sha256'),'hex');
  insert into decision.initial_format_rulings(
    format_status,ruling_sha256,ruling_ref,approved_by,approval_quorum)
  values('manual_only',v_format_digest,
    'owner-settings-api-v1:draft:'||v_draft.id::text,v_actor,'single_owner_v1')
  returning id into v_ruling_id;
  insert into decision.policy_pair_activation_events(
    supersedes_id,formula_version_id,risk_policy_id,
    formula_rule_set_sha256,risk_policy_sha256,activation_reason,
    activated_by,approval_quorum)
  values(v_current_activation.id,v_formula_id,v_risk_id,v_formula_digest,
    v_risk_digest,v_reason,v_actor,'single_owner_v1')
  returning id,activated_at into v_activation_id,v_activated_at;
  v_result:=jsonb_build_object(
    'formula_version_id',v_formula_id,'risk_policy_id',v_risk_id,
    'formula_approval_id',v_formula_approval_id,
    'risk_policy_approval_id',v_risk_approval_id,
    'initial_format_ruling_id',v_ruling_id,
    'policy_activation_id',v_activation_id,
    'supersedes_activation_id',v_current_activation.id,
    'approval_quorum','single_owner_v1','format_status','manual_only',
    'activated_at',decision._ppl_utc(v_activated_at));
  return app.ppl_finish_command(c,v_result,'[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

create function biz.restore_owner_settings_version(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  c app.ppl_command_context; v_actor uuid; v_body jsonb;
  v_activation_id bigint; v_reason text; v_fields jsonb; v_result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'restore_owner_settings_version');
  v_actor:=decision.owner_settings_lock_single_owner();
  if c.replay_response is not null then return c.replay_response; end if;
  v_body:=p_command->'body';
  perform app.ppl_assert_keys(
    v_body,array['policy_activation_id','restore_reason'],'/body');
  v_activation_id:=app.ppl_int64(
    v_body,'policy_activation_id','/body',false);
  v_reason:=app.ppl_required_text(v_body,'restore_reason','/body',null,500);
  perform 1 from decision.policy_pair_activation_events
   where id=v_activation_id for key share;
  if not found then
    perform app.owner_settings_raise_error(
      'PPL_NOT_FOUND','요청한 설정 기록을 찾을 수 없습니다.',
      '/body/policy_activation_id');
  end if;
  v_fields:=decision.owner_settings_policy_fields(v_activation_id);
  if v_fields is null then
    perform app.owner_settings_raise_error(
      'PPL_POLICY_INACTIVE','현재 정책을 복원할 수 없습니다.',
      '/body/policy_activation_id');
  end if;
  v_result:=decision.owner_settings_append_draft(
    v_fields,c.expected_head_id,v_actor,v_activation_id);
  return app.ppl_finish_command(c,v_result,'[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

create function decision.owner_settings_cursor_encode(
  p_actor uuid,p_surface text,p_filters jsonb,p_snapshot timestamptz,
  p_last_created timestamptz,p_last_id bigint
) returns text language plpgsql immutable strict
set search_path=pg_catalog,pg_temp as $$
declare v_body jsonb; v_raw bytea; v_encoded text;
begin
  v_body:=jsonb_build_object(
    'actor',p_actor::text,
    'filter_sha256',encode(public.digest(
      convert_to(p_filters::text,'UTF8'),'sha256'),'hex'),
    'last_created_at',to_char(p_last_created at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'last_id',p_last_id,
    'snapshot_at',to_char(p_snapshot at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'surface',p_surface,'v',1);
  v_raw:=convert_to(v_body::text,'UTF8');
  v_encoded:=replace(translate(
    replace(encode(v_raw,'base64'),E'\n',''),'+/','-_'),'=','');
  return 'ppl1.'||v_encoded||'.'||
    encode(public.digest(v_raw,'sha256'),'hex');
end $$;

create function decision.owner_settings_cursor_decode(
  p_cursor text,p_actor uuid,p_surface text,p_filters jsonb
) returns jsonb language plpgsql stable strict security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare
  v_parts text[]; v_encoded text; v_raw bytea; v_body jsonb;
  v_snapshot timestamptz; v_last_created timestamptz;
begin
  v_parts:=string_to_array(p_cursor,'.');
  if cardinality(v_parts)<>3 or v_parts[1]<>'ppl1' or
     v_parts[2]!~'^[A-Za-z0-9_-]+$' or v_parts[3]!~'^[0-9a-f]{64}$' then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_CURSOR','설정 이력 커서가 올바르지 않습니다.','/after');
  end if;
  v_encoded:=translate(v_parts[2],'-_','+/')||
    repeat('=',(4-length(v_parts[2])%4)%4);
  begin
    v_raw:=decode(v_encoded,'base64');
    v_body:=convert_from(v_raw,'UTF8')::jsonb;
  exception when others then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_CURSOR','설정 이력 커서가 올바르지 않습니다.','/after');
  end;
  if replace(translate(replace(encode(v_raw,'base64'),E'\n',''),'+/','-_'),'=','')<>
       v_parts[2] or
     encode(public.digest(v_raw,'sha256'),'hex')<>v_parts[3] or
     convert_to(v_body::text,'UTF8')<>v_raw or
     jsonb_typeof(v_body)<>'object' or
     (select array_agg(key order by key) from jsonb_object_keys(v_body) key)<>
       array['actor','filter_sha256','last_created_at','last_id','snapshot_at',
             'surface','v']::text[] or
     v_body->'v'<>'1'::jsonb or v_body->>'actor'<>p_actor::text or
     v_body->>'surface'<>p_surface or
     v_body->>'filter_sha256'<>encode(public.digest(
       convert_to(p_filters::text,'UTF8'),'sha256'),'hex') or
     jsonb_typeof(v_body->'last_id')<>'number' or
     jsonb_typeof(v_body->'last_created_at')<>'string' or
     jsonb_typeof(v_body->'snapshot_at')<>'string' then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_CURSOR','설정 이력 커서가 올바르지 않습니다.','/after');
  end if;
  begin
    perform app.ppl_int64(v_body,'last_id','/after',false);
    v_snapshot:=app.ppl_timestamp(v_body,'snapshot_at','/after',false);
    v_last_created:=app.ppl_timestamp(
      v_body,'last_created_at','/after',false);
    if v_snapshot>transaction_timestamp() or v_last_created>v_snapshot then
      raise exception 'invalid owner settings cursor timestamp';
    end if;
  exception when others then
    perform app.owner_settings_raise_error(
      'PPL_INVALID_CURSOR','설정 이력 커서가 올바르지 않습니다.','/after');
  end;
  return v_body;
end $$;

create function biz.list_owner_policy_versions(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare
  v_actor uuid:=auth.uid(); v_after text; v_decoded jsonb;
  v_filters jsonb:='{}'::jsonb; v_snapshot timestamptz;
  v_last_created timestamptz; v_last_id bigint; v_limit integer;
  v_row record; v_items jsonb:='[]'::jsonb; v_changed jsonb;
  v_count integer:=0; v_boundary_at timestamptz; v_boundary_id bigint;
  v_next text;
begin
  perform app.require_active_owner();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','limit','after'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.owner_settings_raise_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 설정 스키마 버전입니다.',
      '/schema_version');
  end if;
  v_limit:=app.ppl_integer(p_request,'limit','',false,1,50);
  v_after:=app.ppl_nullable_text(p_request,'after','',null,4096);
  if v_after is null then
    v_snapshot:=app.ppl_reference_created_at();
  else
    v_decoded:=decision.owner_settings_cursor_decode(
      v_after,v_actor,'list_owner_policy_versions',v_filters);
    v_snapshot:=(v_decoded->>'snapshot_at')::timestamptz;
    v_last_created:=(v_decoded->>'last_created_at')::timestamptz;
    v_last_id:=(v_decoded->>'last_id')::bigint;
  end if;
  for v_row in
    select a.id,a.formula_version_id,a.risk_policy_id,a.activated_by,
           a.activated_at,a.approval_quorum,a.supersedes_id,
           decision.owner_settings_policy_fields(a.id) as current_fields,
           decision.owner_settings_policy_fields(a.supersedes_id) as prior_fields,
           coalesce((select r.format_status
             from decision.initial_format_rulings r
            where r.approved_by=a.activated_by
              and r.approval_quorum=a.approval_quorum
              and r.approved_at<=a.activated_at
            order by r.approved_at desc,r.id desc limit 1),
             'owner_ruling_required') as format_status
      from decision.policy_pair_activation_events a
     where a.activated_at<=v_snapshot
       and (v_last_id is null or
            (a.activated_at,a.id)<(v_last_created,v_last_id))
     order by a.activated_at desc,a.id desc limit v_limit+1
  loop
    v_count:=v_count+1;
    exit when v_count>v_limit;
    if v_row.current_fields is null then
      v_changed:='[]'::jsonb;
    elsif v_row.prior_fields is null then
      select jsonb_agg(item->>'code' order by ordinality) into v_changed
        from jsonb_array_elements(v_row.current_fields)
          with ordinality as x(item,ordinality);
    else
      select coalesce(jsonb_agg(cur.item->>'code' order by cur.ordinality),
                      '[]'::jsonb)
        into v_changed
        from jsonb_array_elements(v_row.current_fields)
          with ordinality as cur(item,ordinality)
        join jsonb_array_elements(v_row.prior_fields)
          with ordinality as prior(item,ordinality)
          on prior.ordinality=cur.ordinality
       where cur.item->'state' is distinct from prior.item->'state'
          or cur.item->'value' is distinct from prior.item->'value';
    end if;
    v_items:=v_items||jsonb_build_array(jsonb_build_object(
      'policy_activation_id',v_row.id,
      'formula_version_id',v_row.formula_version_id,
      'risk_policy_id',v_row.risk_policy_id,
      'activated_by',v_row.activated_by,
      'activated_at',decision._ppl_utc(v_row.activated_at),
      'approval_quorum',v_row.approval_quorum,
      'format_status',v_row.format_status,
      'changed_field_codes',v_changed));
    v_boundary_at:=v_row.activated_at; v_boundary_id:=v_row.id;
  end loop;
  if v_count>v_limit then
    v_next:=decision.owner_settings_cursor_encode(
      v_actor,'list_owner_policy_versions',v_filters,v_snapshot,
      v_boundary_at,v_boundary_id);
  end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'snapshot_at',decision._ppl_utc(v_snapshot),
    'items',v_items,'next_cursor',v_next),'warnings','[]'::jsonb);
exception when others then
  declare v_es text;v_em text;v_ed text;v_eh text;v_ens text;v_ec text;
  begin
    get stacked diagnostics v_es=RETURNED_SQLSTATE,v_em=MESSAGE_TEXT,
      v_ed=PG_EXCEPTION_DETAIL,v_eh=PG_EXCEPTION_HINT,
      v_ens=SCHEMA_NAME,v_ec=CONSTRAINT_NAME;
    perform app.owner_settings_rethrow_or_redact(
      v_es,v_em,v_ed,v_eh,v_ens,v_ec);
  end;
end $$;

revoke all on function
  app.owner_settings_raise_error(text,text,text,jsonb,text),
  app.owner_settings_rethrow_or_redact(text,text,text,text,text,text)
from public,anon,authenticated;
revoke all on function
  decision.owner_settings_empty_fields(),
  decision.owner_settings_validate_fields(jsonb),
  decision.owner_settings_fields_digest(jsonb),
  decision.owner_settings_enforce_draft_insert(),
  decision.owner_settings_enforce_review_insert(),
  decision.owner_settings_current_draft(),
  decision.owner_settings_lock_single_owner(),
  decision.owner_settings_append_draft(jsonb,bigint,uuid,bigint),
  decision.owner_settings_policy_fields(bigint),
  decision.owner_settings_cursor_encode(
    uuid,text,jsonb,timestamp with time zone,timestamp with time zone,bigint),
  decision.owner_settings_cursor_decode(text,uuid,text,jsonb)
from public,anon,authenticated;

revoke all on function
  biz.get_owner_settings_status(),
  biz.get_owner_settings_draft(jsonb),
  biz.list_owner_policy_versions(jsonb),
  biz.get_owner_settings_command_result(jsonb),
  biz.save_owner_settings_field(jsonb),
  biz.review_owner_settings_draft(jsonb),
  biz.activate_owner_settings_draft(jsonb),
  biz.restore_owner_settings_version(jsonb)
from public,anon;
grant execute on function
  biz.get_owner_settings_status(),
  biz.get_owner_settings_draft(jsonb),
  biz.list_owner_policy_versions(jsonb),
  biz.get_owner_settings_command_result(jsonb),
  biz.save_owner_settings_field(jsonb),
  biz.review_owner_settings_draft(jsonb),
  biz.activate_owner_settings_draft(jsonb),
  biz.restore_owner_settings_version(jsonb)
to authenticated;
