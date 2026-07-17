create or replace function app.raise_ppl_error(
  p_code text, p_message_ko text, p_path text default null,
  p_detail jsonb default null, p_sqlstate text default 'P0001'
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
    hint='ppl-offer-api-v1',
    schema='app',
    constraint='ppl_contract_error_v1';
end $$;

create function app.ppl_rethrow_or_redact(
  p_sqlstate text,p_message text,p_detail_text text,p_hint text,
  p_schema_name text,p_constraint_name text
) returns void
language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare
  v_detail jsonb;
  v_code text;
  v_valid boolean:=false;
  v_codes constant text[]:=array[
    'PPL_SCHEMA_UNSUPPORTED','PPL_NOT_MEMBER','PPL_NOT_OWNER',
    'PPL_UNKNOWN_FIELD','PPL_FORBIDDEN_FIELD','PPL_INVALID_TYPE',
    'PPL_INVALID_ENUM','PPL_DUPLICATE_KEY','PPL_DIGEST_MISMATCH',
    'PPL_SCOPE_MISMATCH','PPL_INCOMPATIBLE_ACTION','PPL_INVALID_CURSOR',
    'PPL_IDEMPOTENCY_CONFLICT','PPL_STALE_HEAD','PPL_STALE_EVALUATION',
    'PPL_POLICY_INACTIVE','PPL_INVALID_VAT','PPL_INVALID_SCENARIO',
    'PPL_MISSING_INFO','PPL_HARD_CONSTRAINT','PPL_BUDGET_EXCEEDED',
    'PPL_PAYLOAD_LIMIT','PPL_NOT_FOUND','PPL_INVALID_TRANSITION',
    'PPL_IMPORT_NOT_APPROVED','PPL_INTERNAL'
  ];
begin
  begin
    if p_sqlstate in ('P0001','42501') and
       p_hint='ppl-offer-api-v1' and
       p_schema_name='app' and
       p_constraint_name='ppl_contract_error_v1' then
      v_detail:=p_detail_text::jsonb;
      if jsonb_typeof(v_detail)='object' and
         v_detail::text=p_detail_text and
         (select count(*) from jsonb_object_keys(v_detail))=4 and
         v_detail ?& array['code','detail','message_ko','path'] and
         jsonb_typeof(v_detail->'code')='string' and
         jsonb_typeof(v_detail->'message_ko')='string' and
         char_length(v_detail->>'message_ko') between 1 and 500 and
         (v_detail->'detail'='null'::jsonb or
          jsonb_typeof(v_detail->'detail')='object') and
         (v_detail->'path'='null'::jsonb or
          (jsonb_typeof(v_detail->'path')='string' and
           (v_detail->>'path')~'^(/([^/~]|~[01])*)*$')) then
        v_code:=v_detail->>'code';
        v_valid:=v_code=any(v_codes) and p_message=v_code and
          p_sqlstate=case when v_code in ('PPL_NOT_MEMBER','PPL_NOT_OWNER')
                          then '42501' else 'P0001' end and
          (v_code<>'PPL_INTERNAL' or
           (v_detail->'detail'='null'::jsonb and
            v_detail->'path'='null'::jsonb));
      end if;
    end if;
  exception when sqlstate 'P0004' or others then
    v_valid:=false;
  end;
  if not v_valid or v_code='PPL_INTERNAL' then
    raise log using
      message='ppl_offer_public_error_redacted',
      detail=jsonb_build_object(
        'returned_sqlstate',case
          when p_sqlstate~'^[0-9A-Z]{5}$' then p_sqlstate else 'invalid' end,
        'contract_hint',p_hint='ppl-offer-api-v1',
        'private_marker',p_schema_name='app' and
          p_constraint_name='ppl_contract_error_v1',
        'detail_present',p_detail_text is not null
      )::text;
  end if;
  if v_valid then
    perform app.raise_ppl_error(
      v_code,v_detail->>'message_ko',
      case when v_detail->'path'='null'::jsonb
           then null else v_detail->>'path' end,
      case when v_detail->'detail'='null'::jsonb
           then null else v_detail->'detail' end,
      p_sqlstate);
  end if;
  perform app.raise_ppl_error(
    'PPL_INTERNAL','내부 오류가 발생했습니다.',null,null,'P0001');
end $$;

create type app.ppl_command_context as (
  actor uuid, operation text, request_id uuid, expected_head_id bigint,
  payload_sha256 text, replay_response jsonb
);

create function app.ppl_assert_no_forbidden_fields(
  p_value jsonb,p_path text default ''
) returns void language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare k text; child jsonb; child_path text; i bigint;
        forbidden constant text[]:=array[
          'actor','actor_id','user_id','owner_id','created_by','entered_by',
          'approved_by','created_at','entered_at','approved_at','revision_no',
          'payload_sha256','snapshot_sha256','chain_hash','content_sha256',
          'decision_cutoff_at','manual_policy_action','owner_action','booking_id',
          'status','replayed','source','request_hash'
        ];
begin
  if jsonb_typeof(p_value)='object' then
    for k,child in
      select key,value from jsonb_each(p_value) order by key
    loop
      child_path:=p_path||'/'||
        replace(replace(k,'~','~0'),'/','~1');
      if k=any(forbidden) and child_path<>'/body/owner_action' then
        perform app.raise_ppl_error(
          'PPL_FORBIDDEN_FIELD','서버가 관리하는 필드는 입력할 수 없습니다.',
          child_path);
      end if;
      perform app.ppl_assert_no_forbidden_fields(child,child_path);
    end loop;
  elsif jsonb_typeof(p_value)='array' then
    for child,i in
      select value,ordinality
        from jsonb_array_elements(p_value) with ordinality
    loop
      perform app.ppl_assert_no_forbidden_fields(
        child,p_path||'/'||(i-1)::text);
    end loop;
  end if;
end $$;

create function app.ppl_assert_keys(p_value jsonb,p_allowed text[],p_path text)
returns void language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare k text;
begin
  -- Reserved-leaf traversal must precede local unknown-key classification so
  -- a forbidden key buried beneath an otherwise unknown object stays
  -- PPL_FORBIDDEN_FIELD.
  perform app.ppl_assert_no_forbidden_fields(p_value,p_path);
  if jsonb_typeof(p_value) is distinct from 'object' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','객체 형식이 필요합니다.',p_path);
  end if;
  select key into k from jsonb_object_keys(p_value) key
   where not (key=any(p_allowed)) order by key limit 1;
  if k is not null then
    perform app.raise_ppl_error(
      'PPL_UNKNOWN_FIELD','허용되지 않은 필드입니다.',
      p_path||'/'||replace(replace(k,'~','~0'),'/','~1'));
  end if;
  select wanted into k from unnest(p_allowed) wanted
   where not (p_value ? wanted) order by wanted limit 1;
  if k is not null then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','필수 필드가 없습니다.',p_path||'/'||k);
  end if;
end $$;

create function app.ppl_required_text(
  p_value jsonb,p_key text,p_path text,p_pattern text,p_max integer
) returns text language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare
  v text;
  v_boundary_whitespace text[]:=array[
    pg_catalog.chr(9),pg_catalog.chr(10),pg_catalog.chr(11),
    pg_catalog.chr(12),pg_catalog.chr(13),pg_catalog.chr(32),
    pg_catalog.chr(133),pg_catalog.chr(160),pg_catalog.chr(5760),
    pg_catalog.chr(8192),pg_catalog.chr(8193),pg_catalog.chr(8194),
    pg_catalog.chr(8195),pg_catalog.chr(8196),pg_catalog.chr(8197),
    pg_catalog.chr(8198),pg_catalog.chr(8199),pg_catalog.chr(8200),
    pg_catalog.chr(8201),pg_catalog.chr(8202),pg_catalog.chr(8232),
    pg_catalog.chr(8233),pg_catalog.chr(8239),pg_catalog.chr(8287),
    pg_catalog.chr(12288)
  ];
begin
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','문자열 형식이 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=p_value->>p_key;
  if pg_catalog.left(v,1)=any(v_boundary_whitespace) or
     pg_catalog.right(v,1)=any(v_boundary_whitespace) or
     char_length(v)<1 or char_length(v)>p_max or
     (p_pattern is not null and v!~p_pattern) then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','문자열 형식이 올바르지 않습니다.',p_path||'/'||p_key);
  end if;
  return v;
end $$;

create function app.ppl_nullable_text(
  p_value jsonb,p_key text,p_path text,p_pattern text,p_max integer
) returns text language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
begin
  if p_value->p_key='null'::jsonb then return null; end if;
  return app.ppl_required_text(p_value,p_key,p_path,p_pattern,p_max);
end $$;

create function app.ppl_int64(p_value jsonb,p_key text,p_path text,p_nullable boolean)
returns bigint language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare v numeric;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'number' or (p_value->>p_key)!~'^[1-9][0-9]*$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','양의 정수 ID가 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=(p_value->>p_key)::numeric;
  if v>9223372036854775807 then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','ID 범위를 벗어났습니다.',p_path||'/'||p_key);
  end if;
  return v::bigint;
end $$;

create function app.ppl_decimal(
  p_value jsonb,p_key text,p_path text,p_nullable boolean,p_scale integer
) returns numeric language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v numeric;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정규 십진 문자열이 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^-?(0|[1-9][0-9]*)(\.[0-9]+)?$' or s='-0' or
     (position('.' in s)>0 and char_length(split_part(s,'.',2))>p_scale) or
     (p_scale=0 and char_length(ltrim(split_part(s,'.',1),'-'))>18) then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정규 십진 문자열이 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=s::numeric;
  return v;
end $$;

create function app.ppl_boolean(
  p_value jsonb,p_key text,p_path text,p_nullable boolean
) returns boolean language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'boolean' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','불리언 값이 필요합니다.',p_path||'/'||p_key);
  end if;
  return (p_value->>p_key)::boolean;
end $$;

create function app.ppl_integer(
  p_value jsonb,p_key text,p_path text,p_nullable boolean,p_min integer,p_max integer
) returns integer language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v numeric;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'number' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정수가 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^(0|[1-9][0-9]*)$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정수가 필요합니다.',p_path||'/'||p_key);
  end if;
  v:=s::numeric;
  if v<p_min or v>p_max then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','정수 범위를 벗어났습니다.',p_path||'/'||p_key);
  end if;
  return v::integer;
end $$;

create function app.ppl_timestamp(
  p_value jsonb,p_key text,p_path text,p_nullable boolean
) returns timestamptz language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v timestamptz;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','UTC 타임스탬프가 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','UTC 타임스탬프가 필요합니다.',p_path||'/'||p_key);
  end if;
  begin v:=s::timestamptz;
  exception when datetime_field_overflow or invalid_datetime_format then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','UTC 타임스탬프가 필요합니다.',p_path||'/'||p_key);
  end;
  return v;
end $$;

create function app.ppl_date(
  p_value jsonb,p_key text,p_path text,p_nullable boolean
) returns date language plpgsql immutable
set search_path=pg_catalog,app,pg_temp as $$
declare s text; v date;
begin
  if p_value->p_key='null'::jsonb and p_nullable then return null; end if;
  if jsonb_typeof(p_value->p_key)<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','날짜가 필요합니다.',p_path||'/'||p_key);
  end if;
  s:=p_value->>p_key;
  if s!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','날짜가 필요합니다.',p_path||'/'||p_key);
  end if;
  begin v:=s::date;
  exception when datetime_field_overflow or invalid_datetime_format then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','날짜가 필요합니다.',p_path||'/'||p_key);
  end;
  return v;
end $$;

create function app.ppl_begin_command(p_command jsonb,p_operation text)
returns app.ppl_command_context language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare c app.ppl_command_context; stored app.command_receipts%rowtype;
begin
  perform app.ppl_assert_keys(
    p_command,array['schema_version','request_id','expected_head_id','body'],'');
  if jsonb_typeof(p_command->'schema_version') is distinct from 'number' or
     p_command->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error('PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  if jsonb_typeof(p_command->'request_id')<>'string' or
     (p_command->>'request_id')!~'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','소문자 UUID가 필요합니다.','/request_id');
  end if;
  if jsonb_typeof(p_command->'body')<>'object' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','객체 형식이 필요합니다.','/body');
  end if;
  c.actor:=auth.uid(); c.operation:=p_operation;
  c.request_id:=(p_command->>'request_id')::uuid;
  c.expected_head_id:=app.ppl_int64(p_command,'expected_head_id','',true);
  c.payload_sha256:=encode(public.digest(convert_to(p_command::jsonb::text,'UTF8'),'sha256'),'hex');
  perform pg_advisory_xact_lock(hashtextextended(
    c.actor::text||':'||c.operation||':'||c.request_id::text,0));
  select * into stored from app.command_receipts
   where actor=c.actor and operation=c.operation and request_id=c.request_id;
  if found then
    if stored.payload_sha256<>c.payload_sha256 then
      perform app.raise_ppl_error(
        'PPL_IDEMPOTENCY_CONFLICT','같은 요청 ID가 다른 내용에 사용되었습니다.','/request_id');
    end if;
    c.replay_response:=jsonb_set(stored.success_envelope,'{replayed}','true'::jsonb,false);
  end if;
  if c.replay_response is null then
    perform app.ppl_reference_snapshot_lock();
  end if;
  return c;
end $$;

create function app.ppl_finish_command(c app.ppl_command_context,p_data jsonb,p_warnings jsonb)
returns jsonb language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare response jsonb; warning jsonb; sorted_warnings jsonb;
begin
  if jsonb_typeof(p_warnings)<>'array' then
    perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 경고 형식이 올바르지 않습니다.',null);
  end if;
  for warning in select value from jsonb_array_elements(p_warnings)
  loop
    perform app.ppl_assert_keys(
      warning,array['code','field','message_ko'],'/warnings');
    if jsonb_typeof(warning->'code')<>'string' or
       warning->>'code' not in (
         'PPL_WARNING_KEEP_RAW_PROGRAM','PPL_WARNING_MISSING_OPTIONAL_TERM',
         'PPL_WARNING_POLICY_INACTIVE','PPL_WARNING_STALE_DISPLAY_ONLY',
         'PPL_WARNING_UNSUPPORTED_OBJECTIVE') or
       not (
         warning->'field'='null'::jsonb or
         (jsonb_typeof(warning->'field')='string' and
          (warning->>'field')~'^(/([^/~]|~[01])*)*$')
       ) or
       jsonb_typeof(warning->'message_ko')<>'string' or
       char_length(warning->>'message_ko') not between 1 and 500 then
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 경고 형식이 올바르지 않습니다.',null);
    end if;
  end loop;
  select coalesce(
           jsonb_agg(w.value order by
             w.value->>'code',w.value->>'field' nulls first,
             w.value->>'message_ko'),
           '[]'::jsonb)
    into sorted_warnings
    from jsonb_array_elements(p_warnings) as w(value);
  response:=jsonb_build_object(
    'schema_version',1,'request_id',c.request_id::text,'replayed',false,
    'data',p_data,'warnings',sorted_warnings);
  insert into app.command_receipts
    (actor,operation,request_id,hash_contract,payload_sha256,success_envelope)
  values(c.actor,c.operation,c.request_id,'pg-jsonb-text-v1',c.payload_sha256,response);
  return response;
end $$;

revoke all on type app.ppl_command_context from public,anon,authenticated;
revoke execute on function app.ppl_rethrow_or_redact(text,text,text,text,text,text),
  app.ppl_assert_no_forbidden_fields(jsonb,text),
  app.ppl_assert_keys(jsonb,text[],text),
  app.ppl_required_text(jsonb,text,text,text,integer),
  app.ppl_nullable_text(jsonb,text,text,text,integer),
  app.ppl_int64(jsonb,text,text,boolean),
  app.ppl_decimal(jsonb,text,text,boolean,integer),
  app.ppl_boolean(jsonb,text,text,boolean),
  app.ppl_integer(jsonb,text,text,boolean,integer,integer),
  app.ppl_timestamp(jsonb,text,text,boolean),
  app.ppl_date(jsonb,text,text,boolean),
  app.ppl_begin_command(jsonb,text),
  app.ppl_finish_command(app.ppl_command_context,jsonb,jsonb)
  from public,anon,authenticated;
create function app.validate_ppl_vendor_body(p_body jsonb,p_revise boolean)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare allowed text[];
begin
  allowed:=case when p_revise then array[
    'vendor_id','vendor_revision_id','vendor_key','name_ko','vendor_type','contact_note',
    'active','source_ref','confirmation_reason','revision_reason'
  ] else array[
    'vendor_key','name_ko','vendor_type','contact_note','source_ref','confirmation_reason'
  ] end;
  perform app.ppl_assert_keys(p_body,allowed,'/body');
  perform app.ppl_required_text(
    p_body,'vendor_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  if p_revise then
    perform app.ppl_int64(p_body,'vendor_id','/body',false);
    perform app.ppl_int64(p_body,'vendor_revision_id','/body',false);
    if jsonb_typeof(p_body->'active')<>'boolean' then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','불리언 값이 필요합니다.','/body/active');
    end if;
    perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  end if;
  perform app.ppl_required_text(p_body,'name_ko','/body',null,120);
  if jsonb_typeof(p_body->'vendor_type')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','공급자 유형은 문자열이어야 합니다.','/body/vendor_type');
  end if;
  if p_body->>'vendor_type' not in ('broadcaster','producer','agency','other') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','공급자 유형이 올바르지 않습니다.','/body/vendor_type');
  end if;
  perform app.ppl_nullable_text(p_body,'contact_note','/body',null,500);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
end $$;
revoke execute on function app.validate_ppl_vendor_body(jsonb,boolean)
  from public,anon,authenticated;

create function app.validate_ppl_choice_body(p_body jsonb,p_revise boolean)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare allowed text[]; target jsonb; path text; client_ref text;
        slot_id bigint; window_label text; weight numeric; weights integer:=0;
        total numeric:=0; primaries integer:=0; seen text[]:='{}';
        starts_at timestamptz; ends_at timestamptz; deadline timestamptz;
        i bigint;
begin
  allowed:=case when p_revise then array[
    'choice_set_id','choice_set_revision_id','title','objective',
    'target_window_start','target_window_end','decision_deadline',
    'choice_set_budget_amount','downside_limit_amount','experimental_allowed',
    'target_audience_description','source_ref','confirmation_reason','targets',
    'reopen','revision_reason'
  ] else array[
    'choice_set_key','vendor_id','product_id','title','objective',
    'target_window_start','target_window_end','decision_deadline',
    'choice_set_budget_amount','downside_limit_amount','experimental_allowed',
    'target_audience_description','source_ref','confirmation_reason','targets'
  ] end;
  perform app.ppl_assert_keys(p_body,allowed,'/body');
  if p_revise then
    perform app.ppl_int64(p_body,'choice_set_id','/body',false);
    perform app.ppl_int64(p_body,'choice_set_revision_id','/body',false);
    perform app.ppl_boolean(p_body,'reopen','/body',false);
    perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  else
    perform app.ppl_required_text(
      p_body,'choice_set_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_int64(p_body,'vendor_id','/body',false);
    perform app.ppl_int64(p_body,'product_id','/body',false);
  end if;
  perform app.ppl_required_text(p_body,'title','/body',null,120);
  if jsonb_typeof(p_body->'objective')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','목표 유형은 문자열이어야 합니다.','/body/objective');
  end if;
  if p_body->>'objective' not in ('direct_sales','brand_awareness','hybrid') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','목표 유형이 올바르지 않습니다.','/body/objective');
  end if;
  starts_at:=app.ppl_timestamp(p_body,'target_window_start','/body',false);
  ends_at:=app.ppl_timestamp(p_body,'target_window_end','/body',false);
  deadline:=app.ppl_timestamp(p_body,'decision_deadline','/body',true);
  if ends_at<=starts_at or (deadline is not null and deadline>ends_at) then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','시간 범위가 올바르지 않습니다.','/body/target_window_end');
  end if;
  weight:=app.ppl_decimal(p_body,'choice_set_budget_amount','/body',true,0);
  if weight<0 then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body/choice_set_budget_amount'); end if;
  weight:=app.ppl_decimal(p_body,'downside_limit_amount','/body',true,0);
  if weight<0 then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body/downside_limit_amount'); end if;
  perform app.ppl_boolean(p_body,'experimental_allowed','/body',false);
  perform app.ppl_nullable_text(p_body,'target_audience_description','/body',null,1000);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'confirmation_reason','/body',null,500);
  if jsonb_typeof(p_body->'targets')<>'array' or
     jsonb_array_length(p_body->'targets') not between 1 and 20 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','대상 수가 허용 범위를 벗어났습니다.','/body/targets');
  end if;
  for target,i in
    select value,ordinality from jsonb_array_elements(p_body->'targets') with ordinality
  loop
    path:='/body/targets/'||(i-1)::text;
    perform app.ppl_assert_keys(target,array[
      'client_ref','slot_id','window_label','weight','primary_target',
      'commission_model_assumption','source_ref','confirmation_reason'],path);
    client_ref:=app.ppl_required_text(
      target,'client_ref',path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if client_ref=any(seen) then perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','대상 참조가 중복되었습니다.',path||'/client_ref'); end if;
    seen:=array_append(seen,client_ref);
    slot_id:=app.ppl_int64(target,'slot_id',path,true);
    window_label:=app.ppl_nullable_text(target,'window_label',path,null,120);
    if (slot_id is null)=(window_label is null) then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','슬롯 또는 기간 중 하나만 필요합니다.',path||'/slot_id'); end if;
    weight:=app.ppl_decimal(target,'weight',path,true,8);
    if weight is not null then
      if weight<=0 or weight>1 then perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','가중치는 0보다 크고 1 이하여야 합니다.',path||'/weight'); end if;
      weights:=weights+1; total:=total+weight;
    end if;
    if app.ppl_boolean(target,'primary_target',path,false) then
      primaries:=primaries+1;
    end if;
    client_ref:=app.ppl_nullable_text(
      target,'commission_model_assumption',path,null,10);
    if (slot_id is not null and client_ref is not null) or
       (client_ref is not null and client_ref not in
         ('정률','반특','완특','직매입','반반특','정액')) then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','수수료 모델 가정이 올바르지 않습니다.',
        path||'/commission_model_assumption');
    end if;
    perform app.ppl_nullable_text(target,'source_ref',path,null,500);
    perform app.ppl_required_text(target,'confirmation_reason',path,null,500);
  end loop;
  if weights not in (0,jsonb_array_length(p_body->'targets')) or
     (weights>0 and total<>1) then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','가중치는 모두 비우거나 합계가 1이어야 합니다.',
    '/body/targets'); end if;
  if primaries>1 then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','대표 대상은 하나 이하여야 합니다.','/body/targets'); end if;
end $$;

create function app.validate_ppl_offer_body(p_body jsonb)
returns void language plpgsql security definer
set search_path=pg_catalog,app,pg_temp as $$
declare item jsonb; program jsonb; path text; mode text; basis text;
        source_amount numeric; base_amount numeric; vat numeric; nonrecoverable numeric;
        starts_at timestamptz; ends_at timestamptz; ref text; scope text;
        seen_deliverables text[]:='{}'; seen_constraints text[]:='{}';
        target_id bigint; deliverable_ref text; dedupe text; i bigint;
begin
  perform app.ppl_assert_keys(p_body,array[
    'mode','choice_set_id','option_id','offer_revision_id','option_key',
    'quote_expiry','source_quoted_amount','quoted_base_amount','quote_vat_basis',
    'quoted_vat_amount','nonrecoverable_vat_amount','agency_fee','production_cost',
    'other_cost','currency','state','source_document_sha256','source_ref',
    'revision_reason','deliverables','constraint_facts'],'/body');
  mode:=p_body->>'mode';
  if jsonb_typeof(p_body->'mode')<>'string' then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','기록 모드는 문자열이어야 합니다.','/body/mode'); end if;
  if mode not in ('create','revise') then perform app.raise_ppl_error(
    'PPL_INVALID_ENUM','기록 모드가 올바르지 않습니다.','/body/mode'); end if;
  perform app.ppl_int64(p_body,'choice_set_id','/body',false);
  if mode='create' then
    if p_body->'option_id'<>'null'::jsonb or
       p_body->'offer_revision_id'<>'null'::jsonb then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','새 옵션의 ID는 null이어야 합니다.','/body/option_id'); end if;
  else
    perform app.ppl_int64(p_body,'option_id','/body',false);
    perform app.ppl_int64(p_body,'offer_revision_id','/body',false);
  end if;
  perform app.ppl_required_text(
    p_body,'option_key','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_date(p_body,'quote_expiry','/body',true);
  source_amount:=app.ppl_decimal(p_body,'source_quoted_amount','/body',true,0);
  base_amount:=app.ppl_decimal(p_body,'quoted_base_amount','/body',true,0);
  vat:=app.ppl_decimal(p_body,'quoted_vat_amount','/body',true,0);
  nonrecoverable:=app.ppl_decimal(
    p_body,'nonrecoverable_vat_amount','/body',true,0);
  if coalesce(source_amount,0)<0 or coalesce(base_amount,0)<0 or
     coalesce(vat,0)<0 or coalesce(nonrecoverable,0)<0 or
     coalesce(app.ppl_decimal(p_body,'agency_fee','/body',true,0),0)<0 or
     coalesce(app.ppl_decimal(p_body,'production_cost','/body',true,0),0)<0 or
     coalesce(app.ppl_decimal(p_body,'other_cost','/body',true,0),0)<0 then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','음수 금액은 허용되지 않습니다.','/body');
  end if;
  basis:=p_body->>'quote_vat_basis';
  if jsonb_typeof(p_body->'quote_vat_basis')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','VAT 기준은 문자열이어야 합니다.','/body/quote_vat_basis');
  end if;
  if basis not in ('included','excluded','not_applicable','unknown') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','VAT 기준이 올바르지 않습니다.','/body/quote_vat_basis');
  end if;
  if nonrecoverable is not null and vat is not null and nonrecoverable>vat then
    perform app.raise_ppl_error(
      'PPL_INVALID_VAT','회수 불가 VAT가 VAT보다 큽니다.','/body/nonrecoverable_vat_amount');
  end if;
  if basis='included' and (source_amount is null or base_amount is null or
      vat is null or nonrecoverable is null or source_amount<>base_amount+vat) or
     basis='excluded' and (source_amount is null or base_amount is null or
      vat is null or nonrecoverable is null or source_amount<>base_amount) or
     basis='not_applicable' and (source_amount is null or base_amount is null or
      vat is null or nonrecoverable is null or vat<>0 or nonrecoverable<>0 or
      source_amount<>base_amount) then
    perform app.raise_ppl_error(
      'PPL_INVALID_VAT','VAT 금액 구성이 올바르지 않습니다.','/body/quote_vat_basis');
  end if;
  if jsonb_typeof(p_body->'currency')<>'string' then perform app.raise_ppl_error(
    'PPL_INVALID_TYPE','통화는 문자열이어야 합니다.','/body/currency'); end if;
  if p_body->>'currency'<>'KRW' then perform app.raise_ppl_error(
    'PPL_INVALID_ENUM','통화는 KRW여야 합니다.','/body/currency'); end if;
  if jsonb_typeof(p_body->'state')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','제안 상태는 문자열이어야 합니다.','/body/state');
  end if;
  if p_body->>'state' not in ('draft','confirmed','withdrawn','expired') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','제안 상태가 올바르지 않습니다.','/body/state');
  end if;
  perform app.ppl_nullable_text(
    p_body,'source_document_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_nullable_text(p_body,'source_ref','/body',null,500);
  perform app.ppl_required_text(p_body,'revision_reason','/body',null,500);
  if jsonb_typeof(p_body->'deliverables')<>'array' or
     jsonb_array_length(p_body->'deliverables') not between 1 and 20 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','제공 항목 수가 허용 범위를 벗어났습니다.','/body/deliverables');
  end if;
  for item,i in select value,ordinality
    from jsonb_array_elements(p_body->'deliverables') with ordinality
  loop
    path:='/body/deliverables/'||(i-1)::text;
    perform app.ppl_assert_keys(item,array[
      'client_ref','channel_id','program','proposed_air_start','proposed_air_end',
      'placement_mode','integration_level','duration_seconds','exposure_count',
      'product_used_by_cast','brand_name_spoken','close_up_guaranteed',
      'category_exclusivity','replay_included','ott_included','online_clip_included',
      'clip_usage_rights','make_good_terms','cancellation_terms','guarantee_text','notes'],path);
    ref:=app.ppl_required_text(item,'client_ref',path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if ref=any(seen_deliverables) then perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','제공 항목 참조가 중복되었습니다.',path||'/client_ref'); end if;
    seen_deliverables:=array_append(seen_deliverables,ref);
    perform app.ppl_int64(item,'channel_id',path,false);
    program:=item->'program';
    perform app.ppl_assert_keys(
      program,array['mode','program_id','raw_title','reason'],path||'/program');
    if jsonb_typeof(program->'mode')<>'string' then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','프로그램 모드는 문자열이어야 합니다.',path||'/program/mode'); end if;
    if program->>'mode'='canonical' then
      perform app.ppl_int64(program,'program_id',path||'/program',false);
      if program->'raw_title'<>'null'::jsonb or program->'reason'<>'null'::jsonb then
        perform app.raise_ppl_error(
          'PPL_INVALID_TYPE','정규 프로그램에는 원문 필드가 없어야 합니다.',path||'/program');
      end if;
    elsif program->>'mode'='keep_raw' then
      if program->'program_id'<>'null'::jsonb then perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','원문 유지에는 프로그램 ID가 없어야 합니다.',path||'/program/program_id'); end if;
      perform app.ppl_required_text(program,'raw_title',path||'/program',null,120);
      perform app.ppl_required_text(program,'reason',path||'/program',null,500);
    else
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','프로그램 해석 모드가 올바르지 않습니다.',path||'/program/mode');
    end if;
    starts_at:=app.ppl_timestamp(item,'proposed_air_start',path,false);
    ends_at:=app.ppl_timestamp(item,'proposed_air_end',path,false);
    if ends_at<=starts_at then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','방영 종료는 시작 뒤여야 합니다.',path||'/proposed_air_end'); end if;
    if jsonb_typeof(item->'placement_mode')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','배치 유형은 문자열이어야 합니다.',path||'/placement_mode');
    end if;
    if item->>'placement_mode' not in ('studio','prerecorded','live_remote','package','other') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','배치 유형이 올바르지 않습니다.',path||'/placement_mode'); end if;
    if jsonb_typeof(item->'integration_level')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','통합 수준은 문자열이어야 합니다.',path||'/integration_level');
    end if;
    if item->>'integration_level' not in ('mention','close_up','demonstration','storyline','other') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','통합 수준이 올바르지 않습니다.',path||'/integration_level'); end if;
    perform app.ppl_integer(item,'duration_seconds',path,true,1,86400);
    perform app.ppl_integer(item,'exposure_count',path,true,1,1000);
    perform app.ppl_boolean(item,'product_used_by_cast',path,true);
    perform app.ppl_boolean(item,'brand_name_spoken',path,true);
    perform app.ppl_boolean(item,'close_up_guaranteed',path,true);
    perform app.ppl_nullable_text(item,'category_exclusivity',path,null,500);
    perform app.ppl_boolean(item,'replay_included',path,true);
    perform app.ppl_boolean(item,'ott_included',path,true);
    perform app.ppl_boolean(item,'online_clip_included',path,true);
    perform app.ppl_nullable_text(item,'clip_usage_rights',path,null,500);
    perform app.ppl_nullable_text(item,'make_good_terms',path,null,500);
    perform app.ppl_nullable_text(item,'cancellation_terms',path,null,500);
    perform app.ppl_nullable_text(item,'guarantee_text',path,null,500);
    perform app.ppl_nullable_text(item,'notes',path,null,500);
  end loop;
  if jsonb_typeof(p_body->'constraint_facts')<>'array' or
     jsonb_array_length(p_body->'constraint_facts') not between 1 and 200 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','제약 사실 수가 허용 범위를 벗어났습니다.','/body/constraint_facts');
  end if;
  for item,i in select value,ordinality
    from jsonb_array_elements(p_body->'constraint_facts') with ordinality
  loop
    path:='/body/constraint_facts/'||(i-1)::text;
    perform app.ppl_assert_keys(item,array[
      'constraint_code','value','scope_type','target_id','deliverable_client_ref',
      'source_ref','confirmation_reason'],path);
    if jsonb_typeof(item->'constraint_code')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','제약 코드는 문자열이어야 합니다.',path||'/constraint_code');
    end if;
    if item->>'constraint_code' not in
      ('inventory_available','timing_operationally_usable','regulatory_approved',
       'target_audience_fit','price_promotion_compatible','competing_promotion_clear',
       'category_exclusivity_clear','required_deliverables_complete',
       'make_good_refund_adequate','outcome_measurable') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','제약 코드가 올바르지 않습니다.',path||'/constraint_code');
    end if;
    if jsonb_typeof(item->'value')<>'string' then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','제약 값은 문자열이어야 합니다.',path||'/value'); end if;
    if item->>'value' not in ('pass','fail','unknown') then perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','제약 값이 올바르지 않습니다.',path||'/value'); end if;
    if jsonb_typeof(item->'scope_type')<>'string' then perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','제약 범위는 문자열이어야 합니다.',path||'/scope_type'); end if;
    scope:=item->>'scope_type';
    if scope not in ('offer','target','deliverable') then perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','제약 범위가 올바르지 않습니다.',path||'/scope_type'); end if;
    target_id:=app.ppl_int64(item,'target_id',path,true);
    deliverable_ref:=app.ppl_nullable_text(
      item,'deliverable_client_ref',path,'^[a-z][a-z0-9_-]{0,63}$',64);
    if not ((scope='offer' and target_id is null and deliverable_ref is null) or
            (scope='target' and target_id is not null and deliverable_ref is null) or
            (scope='deliverable' and target_id is null and deliverable_ref is not null)) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','제약 범위 참조가 올바르지 않습니다.',path||'/scope_type');
    end if;
    if deliverable_ref is not null and not (deliverable_ref=any(seen_deliverables)) then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','제공 항목 참조가 현재 제안에 속하지 않습니다.',
        path||'/deliverable_client_ref');
    end if;
    dedupe:=(item->>'constraint_code')||':'||scope||':'||
      coalesce(target_id::text,deliverable_ref,'0');
    if dedupe=any(seen_constraints) then perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','제약 범위가 중복되었습니다.',path); end if;
    seen_constraints:=array_append(seen_constraints,dedupe);
    perform app.ppl_nullable_text(item,'source_ref',path,null,500);
    perform app.ppl_required_text(item,'confirmation_reason',path,null,500);
  end loop;
end $$;

revoke execute on function app.validate_ppl_choice_body(jsonb,boolean),
  app.validate_ppl_offer_body(jsonb) from public,anon,authenticated;
create function biz._record_ppl_vendor_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid,p_create boolean
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_vendor bigint; v_parent bigint; v_revision bigint; v_no integer;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_create then
    if p_expected_head_id is not null then
      perform app.raise_ppl_error('PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id');
    end if;
    insert into biz.vendors(vendor_key,created_by)
    values(p_body->>'vendor_key',p_actor) returning id into v_vendor;
    v_parent:=null; v_no:=1;
  else
    v_vendor:=app.ppl_int64(p_body,'vendor_id','/body',false);
    perform 1 from biz.vendors where id=v_vendor for update;
    if not found then perform app.raise_ppl_error('PPL_NOT_FOUND','공급자를 찾을 수 없습니다.','/body/vendor_id'); end if;
    if (select vendor_key from biz.vendors where id=v_vendor) is distinct from
       p_body->>'vendor_key' then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','공급자 키가 ID와 일치하지 않습니다.','/body/vendor_key');
    end if;
    select id,revision_no into v_parent,v_no from biz.vendor_heads where vendor_id=v_vendor;
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from app.ppl_int64(p_body,'vendor_revision_id','/body',false) then
      perform app.raise_ppl_error(
        'PPL_STALE_HEAD','최신 개정본이 바뀌었습니다.','/expected_head_id',
        jsonb_build_object('actual_head_id',v_parent,'expected_head_id',p_expected_head_id));
    end if;
    v_no:=v_no+1;
  end if;
  insert into biz.vendor_revisions(
    vendor_id,revision_no,supersedes_id,name_ko,vendor_type,contact_note,active,
    source_ref,confirmation_reason,revision_reason,created_by)
  values(
    v_vendor,v_no,v_parent,p_body->>'name_ko',p_body->>'vendor_type',
    p_body->>'contact_note',case when p_create then true else (p_body->>'active')::boolean end,
    p_body->>'source_ref',p_body->>'confirmation_reason',
    case when p_create then p_body->>'confirmation_reason'
         else p_body->>'revision_reason' end,p_actor)
  returning id into v_revision;
  return jsonb_build_object(
    'vendor_id',v_vendor,'vendor_revision_id',v_revision,'revision_no',v_no,
    'vendor_key',(select vendor_key from biz.vendors where id=v_vendor),
    'active',case when p_create then true else (p_body->>'active')::boolean end);
end $$;

create function biz.create_ppl_vendor(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'create_ppl_vendor');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_vendor_body(p_command->'body',false);
    data:=biz._record_ppl_vendor_revision(p_command->'body',c.expected_head_id,c.actor,true);
    return app.ppl_finish_command(c,data,'[]'::jsonb);
  exception when unique_violation then
    get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
    if failed_constraint='vendors_key_unique' then
      perform app.raise_ppl_error(
        'PPL_DUPLICATE_KEY','공급자 키가 이미 존재합니다.','/body/vendor_key');
    else
      perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end if;
  end;
exception
when sqlstate 'P0004' or others then
  declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
  begin
    get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
      v_error_schema,v_error_constraint);
    perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  end;
end $$;

create function biz.revise_ppl_vendor(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'revise_ppl_vendor');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_ppl_vendor_body(p_command->'body',true);
  data:=biz._record_ppl_vendor_revision(p_command->'body',c.expected_head_id,c.actor,false);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
create function biz._record_ppl_choice_set_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid,p_create boolean
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_set bigint; v_parent bigint; v_revision bigint; v_no integer;
        v_status text; target jsonb; target_ids jsonb; n integer;
begin
  perform app.ppl_reference_snapshot_lock();
  if jsonb_array_length(p_body->'targets') not between 1 and 20 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','대상 수가 허용 범위를 벗어났습니다.','/body/targets');
  end if;
  if p_create then
    if p_expected_head_id is not null then perform app.raise_ppl_error('PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id'); end if;
    insert into biz.ppl_choice_sets(choice_set_key,vendor_id,product_id,created_by)
    values(p_body->>'choice_set_key',app.ppl_int64(p_body,'vendor_id','/body',false),
           app.ppl_int64(p_body,'product_id','/body',false),p_actor)
    returning id into v_set;
    v_parent:=null; v_no:=1; v_status:='opened';
  else
    v_set:=app.ppl_int64(p_body,'choice_set_id','/body',false);
    perform 1 from biz.ppl_choice_sets where id=v_set for update;
    if not found then perform app.raise_ppl_error('PPL_NOT_FOUND','선택 묶음을 찾을 수 없습니다.','/body/choice_set_id'); end if;
    select id,revision_no into v_parent,v_no from biz.ppl_choice_set_heads where choice_set_id=v_set;
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from app.ppl_int64(p_body,'choice_set_revision_id','/body',false) then
      perform app.raise_ppl_error('PPL_STALE_HEAD','최신 개정본이 바뀌었습니다.','/expected_head_id',jsonb_build_object('actual_head_id',v_parent,'expected_head_id',p_expected_head_id));
    end if;
    select event_type into v_status from biz.ppl_choice_set_events
     where choice_set_id=v_set order by created_at desc,id desc limit 1;
    if v_status='booked' then
      perform app.raise_ppl_error('PPL_INVALID_TRANSITION','예약된 묶음은 재개할 수 없습니다.','/body/reopen');
    elsif v_status in ('declined','expired','cancelled') and
          coalesce((p_body->>'reopen')::boolean,false)=false then
      perform app.raise_ppl_error('PPL_INVALID_TRANSITION','명시적 재개가 필요합니다.','/body/reopen');
    elsif v_status not in ('declined','expired','cancelled') and
          coalesce((p_body->>'reopen')::boolean,false)=true then
      perform app.raise_ppl_error('PPL_INVALID_TRANSITION','종료된 묶음만 명시적으로 재개할 수 있습니다.','/body/reopen');
    end if;
    v_no:=v_no+1;
    v_status:=case when coalesce((p_body->>'reopen')::boolean,false) then 'reopened' else 'revised' end;
  end if;
  insert into biz.ppl_choice_set_revisions(
    choice_set_id,revision_no,supersedes_id,title,objective,target_window_start,
    target_window_end,decision_deadline,choice_set_budget_amount,
    downside_limit_amount,experimental_allowed,target_audience_description,
    source_ref,confirmation_reason,created_by)
  values(v_set,v_no,v_parent,p_body->>'title',p_body->>'objective',
    (p_body->>'target_window_start')::timestamptz,(p_body->>'target_window_end')::timestamptz,
    (p_body->>'decision_deadline')::timestamptz,
    app.ppl_decimal(p_body,'choice_set_budget_amount','/body',true,0),
    app.ppl_decimal(p_body,'downside_limit_amount','/body',true,0),
    (p_body->>'experimental_allowed')::boolean,p_body->>'target_audience_description',
    p_body->>'source_ref',p_body->>'confirmation_reason',p_actor)
  returning id into v_revision;
  for target in select value from jsonb_array_elements(p_body->'targets') loop
    perform app.ppl_assert_keys(target,array[
      'client_ref','slot_id','window_label','weight','primary_target',
      'commission_model_assumption','source_ref','confirmation_reason'],'/body/targets');
    insert into biz.ppl_choice_set_targets(
      choice_set_revision_id,client_ref,slot_id,window_label,weight,primary_target,
      commission_model_assumption,source_ref,confirmation_reason,created_by)
    values(v_revision,target->>'client_ref',app.ppl_int64(target,'slot_id','/body/targets',true),
      target->>'window_label',app.ppl_decimal(target,'weight','/body/targets',true,8),
      (target->>'primary_target')::boolean,target->>'commission_model_assumption',
      target->>'source_ref',target->>'confirmation_reason',p_actor);
  end loop;
  insert into biz.ppl_choice_set_events(
    choice_set_id,choice_set_revision_id,event_type,reason,created_by)
  values(v_set,v_revision,v_status,
    coalesce(p_body->>'revision_reason',p_body->>'confirmation_reason'),p_actor);
  select jsonb_agg(jsonb_build_object('client_ref',client_ref,'target_id',id)
                   order by client_ref) into target_ids
    from biz.ppl_choice_set_targets where choice_set_revision_id=v_revision;
  return jsonb_build_object('choice_set_id',v_set,'choice_set_revision_id',v_revision,
    'revision_no',v_no,'lifecycle_status',v_status,'target_ids',target_ids);
end $$;

create function biz.create_ppl_choice_set(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'create_ppl_choice_set');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_choice_body(p_command->'body',false);
    data:=biz._record_ppl_choice_set_revision(
      p_command->'body',c.expected_head_id,c.actor,true);
    return app.ppl_finish_command(c,data,'[]'::jsonb);
  exception
    when unique_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in ('choice_set_key_unique','target_client_ref_unique') then
        perform app.raise_ppl_error(
          'PPL_DUPLICATE_KEY','선택 묶음 키 또는 대상이 중복되었습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when foreign_key_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in (
        'ppl_choice_sets_vendor_id_fkey','ppl_choice_sets_product_id_fkey',
        'ppl_choice_set_targets_slot_id_fkey') then
        perform app.raise_ppl_error(
          'PPL_NOT_FOUND','연결된 공급자, 상품 또는 슬롯을 찾을 수 없습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
  end;
exception
  when sqlstate 'P0004' or others then
    declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

create function biz.revise_ppl_choice_set(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'revise_ppl_choice_set');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_choice_body(p_command->'body',true);
    data:=biz._record_ppl_choice_set_revision(
      p_command->'body',c.expected_head_id,c.actor,false);
    return app.ppl_finish_command(c,data,'[]'::jsonb);
  exception
    when unique_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint='target_client_ref_unique' then
        perform app.raise_ppl_error(
          'PPL_DUPLICATE_KEY','대상 참조가 중복되었습니다.','/body/targets');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when foreign_key_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint='ppl_choice_set_targets_slot_id_fkey' then
        perform app.raise_ppl_error(
          'PPL_NOT_FOUND','연결된 슬롯을 찾을 수 없습니다.','/body/targets');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
  end;
exception
  when sqlstate 'P0004' or others then
    declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
create function biz._record_ppl_offer_revision(
  p_body jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_choice bigint; v_choice_revision bigint; v_vendor bigint;
        v_option bigint; v_parent bigint; v_revision bigint; v_no integer;
        v_mode text; v_option_key text; v_lifecycle text;
        deliverable jsonb; constraint_fact jsonb;
        program jsonb; deliverable_id bigint; target_id bigint; resolved_id bigint;
        deliverable_map jsonb:='{}'::jsonb; deliverable_ids jsonb;
        constraint_ids jsonb; warnings jsonb:='[]'::jsonb;
        deliverable_ordinality bigint; option_count integer;
begin
  perform app.ppl_reference_snapshot_lock();
  v_mode:=p_body->>'mode';
  v_choice:=app.ppl_int64(p_body,'choice_set_id','/body',false);
  v_option_key:=p_body->>'option_key';

  select vendor_id into v_vendor from biz.ppl_choice_sets
   where id=v_choice for update;
  if not found then perform app.raise_ppl_error(
    'PPL_NOT_FOUND','선택 묶음을 찾을 수 없습니다.','/body/choice_set_id'); end if;
  select id into v_choice_revision from biz.ppl_choice_set_heads
   where choice_set_id=v_choice;
  if v_choice_revision is null then perform app.raise_ppl_error(
    'PPL_NOT_FOUND','선택 묶음 최신 개정본을 찾을 수 없습니다.','/body/choice_set_id'); end if;
  select event_type into v_lifecycle
    from biz.ppl_choice_set_events
   where choice_set_id=v_choice
   order by created_at desc,id desc limit 1;
  if v_lifecycle='booked' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TRANSITION','예약된 묶음에는 제안을 추가하거나 개정할 수 없습니다.',
      '/body/choice_set_id');
  elsif v_lifecycle in ('declined','expired','cancelled') then
    perform app.raise_ppl_error(
      'PPL_INVALID_TRANSITION',
      '종료된 묶음은 revise_ppl_choice_set의 reopen=true 개정으로 먼저 재개해야 합니다.',
      '/body/choice_set_id');
  end if;

  if v_mode='create' then
    if p_expected_head_id is not null then perform app.raise_ppl_error(
      'PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id'); end if;
    select count(*) into option_count from biz.ppl_offer_options
     where choice_set_id=v_choice;
    if option_count>=50 then
      perform app.raise_ppl_error(
        'PPL_PAYLOAD_LIMIT','허용된 항목 수를 초과했습니다.',
        '/body/option_key',
        jsonb_build_object('actual',option_count+1,'limit',50));
    end if;
    insert into biz.ppl_offer_options(
      choice_set_id,vendor_id,option_key,created_by)
    values(v_choice,v_vendor,v_option_key,p_actor)
    returning id into v_option;
    v_parent:=null; v_no:=1;
  else
    v_option:=app.ppl_int64(p_body,'option_id','/body',false);
    perform 1 from biz.ppl_offer_options
     where id=v_option and choice_set_id=v_choice and vendor_id=v_vendor
       and option_key=v_option_key for update;
    if not found then perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','선택 묶음에 연결된 옵션이 아닙니다.','/body/option_id'); end if;
    select id,revision_no into v_parent,v_no from biz.ppl_offer_heads
     where option_id=v_option;
    if v_parent is distinct from p_expected_head_id or
       v_parent is distinct from
         app.ppl_int64(p_body,'offer_revision_id','/body',false) then
      perform app.raise_ppl_error(
        'PPL_STALE_HEAD','최신 제안 개정본이 바뀌었습니다.','/expected_head_id',
        jsonb_build_object(
          'actual_head_id',v_parent,'expected_head_id',p_expected_head_id));
    end if;
    v_no:=v_no+1;
  end if;

  insert into biz.ppl_offer_revisions(
    option_id,revision_no,supersedes_id,quote_expiry,source_quoted_amount,
    quoted_base_amount,quote_vat_basis,quoted_vat_amount,
    nonrecoverable_vat_amount,agency_fee,production_cost,other_cost,currency,
    state,source_document_sha256,source_ref,revision_reason,created_by)
  values(
    v_option,v_no,v_parent,app.ppl_date(p_body,'quote_expiry','/body',true),
    app.ppl_decimal(p_body,'source_quoted_amount','/body',true,0),
    app.ppl_decimal(p_body,'quoted_base_amount','/body',true,0),
    p_body->>'quote_vat_basis',
    app.ppl_decimal(p_body,'quoted_vat_amount','/body',true,0),
    app.ppl_decimal(p_body,'nonrecoverable_vat_amount','/body',true,0),
    app.ppl_decimal(p_body,'agency_fee','/body',true,0),
    app.ppl_decimal(p_body,'production_cost','/body',true,0),
    app.ppl_decimal(p_body,'other_cost','/body',true,0),
    p_body->>'currency',p_body->>'state',p_body->>'source_document_sha256',
    p_body->>'source_ref',p_body->>'revision_reason',p_actor)
  returning id into v_revision;

  for deliverable,deliverable_ordinality in
    select value,ordinality
      from jsonb_array_elements(p_body->'deliverables') with ordinality
  loop
    program:=deliverable->'program';
    insert into biz.ppl_offer_deliverables(
      offer_revision_id,client_ref,channel_id,program_id,program_resolution,
      program_title_raw,program_resolution_reason,proposed_air_start,
      proposed_air_end,placement_mode,integration_level,duration_seconds,
      exposure_count,product_used_by_cast,brand_name_spoken,close_up_guaranteed,
      category_exclusivity,replay_included,ott_included,online_clip_included,
      clip_usage_rights,make_good_terms,cancellation_terms,guarantee_text,notes,
      created_by)
    values(
      v_revision,deliverable->>'client_ref',
      app.ppl_int64(deliverable,'channel_id','/body/deliverables',false),
      app.ppl_int64(program,'program_id','/body/deliverables/program',true),
      program->>'mode',program->>'raw_title',program->>'reason',
      app.ppl_timestamp(
        deliverable,'proposed_air_start','/body/deliverables',false),
      app.ppl_timestamp(
        deliverable,'proposed_air_end','/body/deliverables',false),
      deliverable->>'placement_mode',deliverable->>'integration_level',
      app.ppl_integer(
        deliverable,'duration_seconds','/body/deliverables',true,1,86400),
      app.ppl_integer(
        deliverable,'exposure_count','/body/deliverables',true,1,1000),
      app.ppl_boolean(
        deliverable,'product_used_by_cast','/body/deliverables',true),
      app.ppl_boolean(deliverable,'brand_name_spoken','/body/deliverables',true),
      app.ppl_boolean(
        deliverable,'close_up_guaranteed','/body/deliverables',true),
      deliverable->>'category_exclusivity',
      app.ppl_boolean(deliverable,'replay_included','/body/deliverables',true),
      app.ppl_boolean(deliverable,'ott_included','/body/deliverables',true),
      app.ppl_boolean(
        deliverable,'online_clip_included','/body/deliverables',true),
      deliverable->>'clip_usage_rights',deliverable->>'make_good_terms',
      deliverable->>'cancellation_terms',deliverable->>'guarantee_text',
      deliverable->>'notes',p_actor)
    returning id into deliverable_id;
    deliverable_map:=deliverable_map||
      jsonb_build_object(deliverable->>'client_ref',deliverable_id);
    if program->>'mode'='keep_raw' then
      warnings:=warnings||jsonb_build_array(jsonb_build_object(
        'code','PPL_WARNING_KEEP_RAW_PROGRAM',
        'field','/body/deliverables/'||(deliverable_ordinality-1)::text||'/program',
        'message_ko','프로그램 원문을 유지했습니다.'));
    end if;
  end loop;

  for constraint_fact in
    select value from jsonb_array_elements(p_body->'constraint_facts')
  loop
    target_id:=null; deliverable_id:=null;
    if constraint_fact->>'scope_type'='target' then
      target_id:=app.ppl_int64(
        constraint_fact,'target_id','/body/constraint_facts',false);
      perform 1 from biz.ppl_choice_set_targets
       where id=target_id and choice_set_revision_id=v_choice_revision;
      if not found then perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','현재 선택 묶음의 대상이 아닙니다.',
        '/body/constraint_facts/target_id'); end if;
    elsif constraint_fact->>'scope_type'='deliverable' then
      resolved_id:=(deliverable_map->>
        (constraint_fact->>'deliverable_client_ref'))::bigint;
      if resolved_id is null then perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','현재 제안의 제공 항목이 아닙니다.',
        '/body/constraint_facts/deliverable_client_ref'); end if;
      deliverable_id:=resolved_id;
    end if;
    insert into biz.ppl_offer_constraint_facts(
      offer_revision_id,constraint_code,value,scope_type,target_id,deliverable_id,
      source_ref,confirmation_reason,confirmed_by)
    values(
      v_revision,constraint_fact->>'constraint_code',constraint_fact->>'value',
      constraint_fact->>'scope_type',target_id,deliverable_id,
      constraint_fact->>'source_ref',constraint_fact->>'confirmation_reason',p_actor);
  end loop;

  select coalesce(jsonb_agg(jsonb_build_object(
      'client_ref',client_ref,'deliverable_id',id) order by client_ref),'[]'::jsonb)
    into deliverable_ids from biz.ppl_offer_deliverables
   where offer_revision_id=v_revision;
  select coalesce(jsonb_agg(id order by id),'[]'::jsonb)
    into constraint_ids from biz.ppl_offer_constraint_facts
   where offer_revision_id=v_revision;
  select coalesce(
           jsonb_agg(w.value order by
             w.value->>'code',w.value->>'field' nulls first,
             w.value->>'message_ko'),
           '[]'::jsonb)
    into warnings
    from jsonb_array_elements(warnings) as w(value);
  return jsonb_build_object(
    'data',jsonb_build_object(
      'choice_set_id',v_choice,'option_id',v_option,
      'offer_revision_id',v_revision,'revision_no',v_no,
      'state',p_body->>'state','deliverable_ids',deliverable_ids,
      'constraint_fact_ids',constraint_ids),
    'warnings',warnings);
end $$;

create function biz.record_ppl_offer_revision(p_command jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; result jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
    c:=app.ppl_begin_command(p_command,'record_ppl_offer_revision');
    if c.replay_response is not null then return c.replay_response; end if;
    perform app.validate_ppl_offer_body(p_command->'body');
    if (p_command->'body'->>'mode')='create' and
       c.expected_head_id is not null then perform app.raise_ppl_error(
      'PPL_STALE_HEAD','새 기록에는 최신 ID가 없어야 합니다.','/expected_head_id');
    elsif (p_command->'body'->>'mode')='revise' and
          c.expected_head_id is distinct from
            app.ppl_int64(p_command->'body','offer_revision_id','/body',false) then
      perform app.raise_ppl_error(
        'PPL_STALE_HEAD','요청 본문과 최신 ID가 다릅니다.','/expected_head_id');
    end if;
    result:=biz._record_ppl_offer_revision(
      p_command->'body',c.expected_head_id,c.actor);
    return app.ppl_finish_command(c,result->'data',result->'warnings');
  exception
    when unique_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in (
        'option_key_unique','deliverable_client_ref_unique',
        'offer_constraint_scope_unique_idx') then
        perform app.raise_ppl_error(
          'PPL_DUPLICATE_KEY','옵션 또는 범위 참조가 중복되었습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when foreign_key_violation then
      get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
      if failed_constraint in (
        'option_choice_vendor_fk','ppl_offer_deliverables_channel_id_fkey',
        'ppl_offer_deliverables_program_id_fkey') then
        perform app.raise_ppl_error(
          'PPL_NOT_FOUND','연결된 선택 묶음, 채널 또는 프로그램을 찾을 수 없습니다.','/body');
      else
        perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
    when check_violation then perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 무결성 검증에 실패했습니다.',null);
  end;
exception
  when sqlstate 'P0004' or others then
    declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke execute on function biz._record_ppl_vendor_revision(jsonb,bigint,uuid,boolean),
  biz._record_ppl_choice_set_revision(jsonb,bigint,uuid,boolean),
  biz._record_ppl_offer_revision(jsonb,bigint,uuid)
  from public,anon,authenticated;
revoke execute on function biz.create_ppl_vendor(jsonb),biz.revise_ppl_vendor(jsonb),
  biz.create_ppl_choice_set(jsonb),biz.revise_ppl_choice_set(jsonb),
  biz.record_ppl_offer_revision(jsonb) from public,anon;
grant execute on function biz.create_ppl_vendor(jsonb),biz.revise_ppl_vendor(jsonb),
  biz.create_ppl_choice_set(jsonb),biz.revise_ppl_choice_set(jsonb),
  biz.record_ppl_offer_revision(jsonb) to authenticated;
create function biz.get_ppl_command_result(p_request jsonb) returns jsonb
language plpgsql security definer set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_actor uuid; op text; rid uuid; stored jsonb;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array['schema_version','operation','request_id'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error('PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  v_actor:=auth.uid();
  if jsonb_typeof(p_request->'operation')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','작업 코드 문자열이 필요합니다.','/operation');
  end if;
  op:=p_request->>'operation';
  if op not in ('create_ppl_vendor','revise_ppl_vendor','create_ppl_choice_set',
    'revise_ppl_choice_set','record_ppl_offer_revision','record_ppl_manual_scenarios',
    'create_ppl_formula_version','approve_ppl_formula_version','create_ppl_risk_policy',
    'approve_ppl_risk_policy','activate_ppl_policy_pair',
    'record_ppl_initial_format_ruling','seal_ppl_offer_evaluation',
    'record_ppl_owner_decision','approve_ppl_offer_import') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','작업 코드가 올바르지 않습니다.','/operation');
  end if;
  if jsonb_typeof(p_request->'request_id')<>'string' or
     (p_request->>'request_id')!~'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','소문자 UUID가 필요합니다.','/request_id');
  end if;
  rid:=(p_request->>'request_id')::uuid;
  perform pg_advisory_xact_lock(hashtextextended(v_actor::text||':'||op||':'||rid::text,0));
  select jsonb_set(success_envelope,'{replayed}','true'::jsonb,false) into stored
    from app.command_receipts where app.command_receipts.actor=v_actor
      and operation=op and request_id=rid;
  return jsonb_build_object('schema_version',1,'data',
    case when stored is null then jsonb_build_object('state','confirmed_absent','response',null)
         else jsonb_build_object('state','applied','response',stored) end,
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;
revoke execute on function biz.get_ppl_command_result(jsonb) from public,anon;
grant execute on function biz.get_ppl_command_result(jsonb) to authenticated;
create function biz.list_ppl_reference_data(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare
  v_kind text; v_filters jsonb; v_query text; v_channel_id bigint;
  v_limit integer; v_after text; v_surface text; v_filter_sha256 text;
  v_snapshot_at timestamptz; v_last_created_at timestamptz; v_last_id bigint;
  v_parts text[]; v_cursor_text text; v_cursor jsonb; v_cursor_count integer;
  v_padding integer; v_rows jsonb; v_items jsonb; v_last jsonb;
  v_cursor_body jsonb; v_cursor_body_text text; v_next_cursor text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','kind','filters','limit','after'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.',
      '/schema_version');
  end if;
  if jsonb_typeof(p_request->'kind')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','참조 종류 문자열이 필요합니다.','/kind');
  end if;
  v_kind:=p_request->>'kind';
  if v_kind not in ('product','eligible_slot','vendor','channel','tv_show') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','참조 종류가 올바르지 않습니다.','/kind');
  end if;
  v_filters:=p_request->'filters';
  perform app.ppl_assert_keys(v_filters,array['query','channel_id'],'/filters');
  v_query:=app.ppl_nullable_text(v_filters,'query','/filters',null,100);
  v_channel_id:=app.ppl_int64(v_filters,'channel_id','/filters',true);
  if v_channel_id is not null and v_kind not in ('eligible_slot','tv_show') then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','이 참조 종류에는 채널 필터를 사용할 수 없습니다.',
      '/filters/channel_id');
  end if;
  v_limit:=app.ppl_integer(p_request,'limit','',false,1,50);
  if p_request->'after'='null'::jsonb then
    v_after:=null;
  elsif jsonb_typeof(p_request->'after')='string' then
    v_after:=p_request->>'after';
  else
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','커서는 문자열 또는 null이어야 합니다.','/after');
  end if;

  v_surface:='list_ppl_reference_data:'||v_kind;
  v_filter_sha256:=encode(
    public.digest(convert_to(v_filters::text,'UTF8'),'sha256'),'hex');

  if v_after is null then
    v_snapshot_at:=app.ppl_reference_created_at();
    v_last_created_at:=null;
    v_last_id:=null;
  else
    begin
      v_parts:=string_to_array(v_after,'.');
      if cardinality(v_parts)<>3 or v_parts[1]<>'ppl1' or
         v_parts[2] !~ '^[A-Za-z0-9_-]+$' or
         char_length(v_parts[2])%4=1 or
         v_parts[3] !~ '^[0-9a-f]{64}$' then
        raise exception 'invalid cursor framing';
      end if;
      v_padding:=(4-(char_length(v_parts[2])%4))%4;
      v_cursor_text:=convert_from(
        decode(
          translate(v_parts[2],'-_','+/')||repeat('=',v_padding),
          'base64'),
        'UTF8');
      if rtrim(translate(
           replace(encode(convert_to(v_cursor_text,'UTF8'),'base64'),E'\n',''),
           '+/','-_'),'=')<>v_parts[2] then
        raise exception 'noncanonical base64url cursor';
      end if;
      if encode(
           public.digest(convert_to(v_cursor_text,'UTF8'),'sha256'),'hex'
         )<>v_parts[3] then
        raise exception 'invalid cursor digest';
      end if;
      v_cursor:=v_cursor_text::jsonb;
      if v_cursor::text<>v_cursor_text or jsonb_typeof(v_cursor)<>'object' then
        raise exception 'noncanonical cursor body';
      end if;
      select count(*) into v_cursor_count from jsonb_object_keys(v_cursor);
      if v_cursor_count<>6 or not (
        v_cursor ?& array[
          'filter_sha256','last_created_at','last_id',
          'snapshot_at','surface','v'
        ]) then
        raise exception 'invalid cursor keys';
      end if;
      if v_cursor->'v'<>'1'::jsonb or
         jsonb_typeof(v_cursor->'filter_sha256')<>'string' or
         (v_cursor->>'filter_sha256')!~'^[0-9a-f]{64}$' or
         jsonb_typeof(v_cursor->'surface')<>'string' or
         v_cursor->>'surface'<>v_surface or
         v_cursor->>'filter_sha256'<>v_filter_sha256 then
        raise exception 'invalid cursor binding';
      end if;
      v_snapshot_at:=app.ppl_timestamp(
        v_cursor,'snapshot_at','/after',false);
      v_last_created_at:=app.ppl_timestamp(
        v_cursor,'last_created_at','/after',false);
      v_last_id:=app.ppl_int64(v_cursor,'last_id','/after',false);
      if v_snapshot_at>transaction_timestamp() or
         v_last_created_at>v_snapshot_at then
        raise exception 'invalid cursor timestamp';
      end if;
    exception when others then
      perform app.raise_ppl_error(
        'PPL_INVALID_CURSOR','커서가 올바르지 않습니다.','/after');
    end;
  end if;

  case v_kind
  when 'product' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select p.id,p.created_at as sort_created_at,
               jsonb_build_object(
                 'id',p.id,'revision_id',null,'key',null,
                 'label_ko',left(btrim(p.name_ko),120),
                 'channel_id',null,'product_id',null,'slot_at',null,
                 'commission_model',null) as item
          from biz.products p
         where p.created_at<=v_snapshot_at
           and char_length(btrim(p.name_ko)) between 1 and 120
           and (v_query is null or
                strpos(lower(p.name_ko),lower(v_query))>0)
           and (v_last_created_at is null or
                (p.created_at,p.id)<(v_last_created_at,v_last_id))
         order by p.created_at desc,p.id desc
         limit v_limit+1
      ) q;
  when 'channel' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select c.id,c.created_at as sort_created_at,
               jsonb_build_object(
                 'id',c.id,'revision_id',null,'key',c.code,
                 'label_ko',left(btrim(c.name_ko),120),
                 'channel_id',null,'product_id',null,'slot_at',null,
                 'commission_model',null) as item
          from biz.channels c
         where c.created_at<=v_snapshot_at
           and char_length(btrim(c.name_ko)) between 1 and 120
           and (v_query is null or
                strpos(lower(c.name_ko),lower(v_query))>0 or
                strpos(lower(c.code),lower(v_query))>0)
           and (v_last_created_at is null or
                (c.created_at,c.id)<(v_last_created_at,v_last_id))
         order by c.created_at desc,c.id desc
         limit v_limit+1
      ) q;
  when 'vendor' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select v.id,r.created_at as sort_created_at,
               jsonb_build_object(
                 'id',v.id,'revision_id',r.id,'key',v.vendor_key,
                 'label_ko',r.name_ko,'channel_id',null,'product_id',null,
                 'slot_at',null,'commission_model',null) as item
          from biz.vendors v
          join biz.vendor_revisions r on r.vendor_id=v.id
         where v.created_at<=v_snapshot_at
           and r.created_at<=v_snapshot_at and r.active
           and not exists (
             select 1 from biz.vendor_revisions newer
              where newer.supersedes_id=r.id
                and newer.created_at<=v_snapshot_at
           )
           and (v_query is null or
                strpos(lower(r.name_ko),lower(v_query))>0 or
                strpos(lower(v.vendor_key),lower(v_query))>0)
           and (v_last_created_at is null or
                (r.created_at,v.id)<(v_last_created_at,v_last_id))
         order by r.created_at desc,v.id desc
         limit v_limit+1
      ) q;
  when 'eligible_slot' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select s.id,s.created_at as sort_created_at,
               jsonb_build_object(
                 'id',s.id,'revision_id',null,'key',null,
                 'label_ko',left(
                   c.name_ko||' · '||p.name_ko||' · '||
                   to_char(s.broadcast_date,'YYYY-MM-DD')||
                   case when s.start_time is null then ''
                        else ' '||to_char(s.start_time,'HH24:MI') end,
                   120),
                 'channel_id',s.channel_id,'product_id',s.product_id,
                 'slot_at',case when s.start_time is null then null else
                   to_char(
                     ((s.broadcast_date+s.start_time)
                       at time zone 'Asia/Seoul') at time zone 'UTC',
                     'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') end,
                 'commission_model',s.commission_model) as item
          from biz.broadcast_slots s
          join biz.channels c on c.id=s.channel_id
          join biz.products p on p.id=s.product_id
         where s.created_at<=v_snapshot_at
           and s.commission_model is not null
           and (v_channel_id is null or s.channel_id=v_channel_id)
           and (v_query is null or
                strpos(lower(c.name_ko),lower(v_query))>0 or
                strpos(lower(p.name_ko),lower(v_query))>0)
           and (v_last_created_at is null or
                (s.created_at,s.id)<(v_last_created_at,v_last_id))
         order by s.created_at desc,s.id desc
         limit v_limit+1
      ) q;
  when 'tv_show' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'item',q.item,
             'sort_created_at',to_char(
               q.sort_created_at at time zone 'UTC',
               'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
             'sort_id',q.id)
             order by q.sort_created_at desc,q.id desc),'[]'::jsonb)
      into v_rows
      from (
        select t.id,t.created_at as sort_created_at,
               jsonb_build_object(
                 'id',t.id,'revision_id',null,'key',null,
                 'label_ko',left(btrim(t.name_ko),120),
                 'channel_id',matched_channel.id,'product_id',null,
                 'slot_at',null,'commission_model',null) as item
          from biz.tv_shows t
          left join lateral (
            select c.id
              from biz.channels c
             where c.created_at<=v_snapshot_at
               and (c.name_ko=t.broadcaster_ko or c.code=t.broadcaster_ko)
             order by c.id limit 1
          ) matched_channel on true
         where t.created_at<=v_snapshot_at
           and char_length(btrim(t.name_ko)) between 1 and 120
           and (v_channel_id is null or matched_channel.id=v_channel_id)
           and (v_query is null or
                strpos(lower(t.name_ko),lower(v_query))>0)
           and (v_last_created_at is null or
                (t.created_at,t.id)<(v_last_created_at,v_last_id))
         order by t.created_at desc,t.id desc
         limit v_limit+1
      ) q;
  end case;

  select coalesce(
           jsonb_agg(e.value->'item' order by e.ordinality),
           '[]'::jsonb)
    into v_items
    from jsonb_array_elements(v_rows) with ordinality as e(value,ordinality)
   where e.ordinality<=v_limit;

  v_next_cursor:=null;
  if jsonb_array_length(v_rows)>v_limit then
    v_last:=v_rows->(v_limit-1);
    v_cursor_body:=jsonb_build_object(
      'filter_sha256',v_filter_sha256,
      'last_created_at',v_last->>'sort_created_at',
      'last_id',(v_last->>'sort_id')::bigint,
      'snapshot_at',to_char(
        v_snapshot_at at time zone 'UTC',
        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
      'surface',v_surface,'v',1);
    v_cursor_body_text:=v_cursor_body::text;
    v_next_cursor:='ppl1.'||
      rtrim(translate(
        replace(encode(convert_to(v_cursor_body_text,'UTF8'),'base64'),E'\n',''),
        '+/','-_'),'=')||'.'||
      encode(
        public.digest(convert_to(v_cursor_body_text,'UTF8'),'sha256'),'hex');
  end if;

  return jsonb_build_object(
    'schema_version',1,
    'data',jsonb_build_object(
      'kind',v_kind,
      'snapshot_at',to_char(
        v_snapshot_at at time zone 'UTC',
        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
      'items',v_items,'next_cursor',v_next_cursor),
    'warnings','[]'::jsonb);
exception
  when sqlstate 'P0004' or others then
    declare
    v_error_sqlstate text; v_error_message text;
    v_error_detail text; v_error_hint text;
    v_error_schema text; v_error_constraint text;
    begin
      get stacked diagnostics
      v_error_sqlstate=RETURNED_SQLSTATE,v_error_message=MESSAGE_TEXT,
      v_error_detail=PG_EXCEPTION_DETAIL,v_error_hint=PG_EXCEPTION_HINT,
      v_error_schema=SCHEMA_NAME,v_error_constraint=CONSTRAINT_NAME;
    perform app.ppl_rethrow_or_redact(
      v_error_sqlstate,v_error_message,v_error_detail,v_error_hint,
        v_error_schema,v_error_constraint);
      perform app.raise_ppl_error(
        'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end;
end $$;

revoke execute on function biz.list_ppl_reference_data(jsonb) from public,anon;
grant execute on function biz.list_ppl_reference_data(jsonb) to authenticated;
