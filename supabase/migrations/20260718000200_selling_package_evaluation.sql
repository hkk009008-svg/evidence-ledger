-- Product-first Selling Package Task 3P / Task 2.
-- The server alone builds the joint candidate set, applies approved formula
-- and risk policy primitives, persists deterministic ranking, and seals the
-- winner (or an explicit null abstention). Owner decisions are intent only.

create table decision.selling_package_scenario_sets (
  id bigint generated always as identity primary key,
  selling_case_revision_id bigint not null
    references biz.selling_case_revisions(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint
    references decision.selling_package_scenario_sets(id) on delete restrict,
  formula_version_id bigint not null
    references decision.formula_versions(id) on delete restrict,
  scenario_mode text not null,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_scenario_set_revision_check check(revision_no>0),
  constraint selling_package_scenario_set_mode_check
    check(scenario_mode='owner_manual_package'),
  constraint selling_package_scenario_set_confirmation_check check(
    confirmation_reason=btrim(confirmation_reason) and
    char_length(confirmation_reason) between 1 and 500),
  constraint selling_package_scenario_set_revision_unique
    unique(selling_case_revision_id,revision_no),
  constraint selling_package_scenario_set_parent_unique unique(supersedes_id)
);
create unique index selling_package_scenario_set_one_root_idx
  on decision.selling_package_scenario_sets(selling_case_revision_id)
  where supersedes_id is null;

create table decision.selling_package_scenario_baselines (
  id bigint generated always as identity primary key,
  scenario_set_id bigint not null
    references decision.selling_package_scenario_sets(id) on delete restrict,
  client_ref text not null,
  hs_offer_revision_id bigint not null
    references biz.hs_offer_revisions(id) on delete restrict,
  ppl_offer_revision_id bigint
    references biz.ppl_offer_revisions(id) on delete restrict,
  ppl_mode text not null,
  formula_rule_id bigint not null
    references decision.formula_commission_rules(id) on delete restrict,
  metric_code text not null,
  unit_code text not null,
  source_ref text,
  assumption_rationale text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_scenario_baseline_ref_check
    check(client_ref~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint selling_package_scenario_baseline_mode_check check(
    (ppl_mode='ppl' and ppl_offer_revision_id is not null) or
    (ppl_mode='no_ppl' and ppl_offer_revision_id is null)),
  constraint selling_package_scenario_baseline_codes_check check(
    metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    unit_code~'^[a-z][a-z0-9_-]{0,31}$'),
  constraint selling_package_scenario_baseline_text_check check(
    (source_ref is null or
      (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)) and
    assumption_rationale=btrim(assumption_rationale) and
    char_length(assumption_rationale) between 1 and 500),
  constraint selling_package_scenario_baseline_ref_unique
    unique(scenario_set_id,client_ref),
  constraint selling_package_scenario_baseline_candidate_unique
    unique(scenario_set_id,hs_offer_revision_id,ppl_mode,ppl_offer_revision_id)
);

create table decision.selling_package_scenario_values (
  id bigint generated always as identity primary key,
  scenario_baseline_id bigint not null
    references decision.selling_package_scenario_baselines(id) on delete restrict,
  scenario text not null,
  value numeric(30,12) not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_scenario_value_name_check
    check(scenario in ('downside','base','upside')),
  constraint selling_package_scenario_value_unique
    unique(scenario_baseline_id,scenario)
);

create table decision.selling_package_evaluation_batches (
  id bigint generated always as identity primary key,
  selling_case_id bigint not null references biz.selling_cases(id) on delete restrict,
  selling_case_revision_id bigint not null
    references biz.selling_case_revisions(id) on delete restrict,
  scenario_set_id bigint not null
    references decision.selling_package_scenario_sets(id) on delete restrict,
  formula_version_id bigint not null
    references decision.formula_versions(id) on delete restrict,
  risk_policy_id bigint not null
    references decision.risk_policies(id) on delete restrict,
  policy_activation_id bigint not null
    references decision.policy_pair_activation_events(id) on delete restrict,
  cutoff_at timestamptz not null,
  input_snapshot jsonb not null,
  snapshot_format text not null,
  snapshot_sha256 text not null,
  winner_package_evaluation_id bigint,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_evaluation_snapshot_object_check
    check(jsonb_typeof(input_snapshot)='object'),
  constraint selling_package_evaluation_snapshot_format_check
    check(snapshot_format='pg-jsonb-text-v1'),
  constraint selling_package_evaluation_snapshot_hash_check
    check(snapshot_sha256~'^[0-9a-f]{64}$')
);

create table decision.selling_package_evaluations (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null
    references decision.selling_package_evaluation_batches(id) on delete restrict,
  scenario_baseline_id bigint not null
    references decision.selling_package_scenario_baselines(id) on delete restrict,
  rank integer not null,
  hs_offer_revision_id bigint not null
    references biz.hs_offer_revisions(id) on delete restrict,
  ppl_offer_revision_id bigint
    references biz.ppl_offer_revisions(id) on delete restrict,
  ppl_mode text not null,
  hs_channel_id bigint not null references biz.channels(id) on delete restrict,
  hs_start timestamptz not null,
  hs_end timestamptz not null,
  ppl_channel_id bigint references biz.channels(id) on delete restrict,
  ppl_program_id bigint references biz.tv_shows(id) on delete restrict,
  ppl_start timestamptz,
  ppl_end timestamptz,
  ppl_timing_hours numeric(30,12),
  hs_commission_amount numeric(30,12),
  hs_fixed_fee numeric(30,12),
  ppl_all_in_cost numeric(30,12),
  total_committed_cost numeric(30,12),
  downside_contribution numeric(30,12),
  base_contribution numeric(30,12),
  upside_contribution numeric(30,12),
  downside_profit numeric(30,12),
  base_profit numeric(30,12),
  upside_profit numeric(30,12),
  required_contribution_to_break_even numeric(30,12),
  scenario_based_quote_ceiling numeric(30,12),
  manual_policy_action text not null,
  reason_codes text[] not null,
  missing_fields jsonb not null,
  winner boolean not null default false,
  evidence_grade text not null,
  tie_break jsonb not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_evaluation_rank_check check(rank>0),
  constraint selling_package_evaluation_mode_check check(
    (ppl_mode='ppl' and ppl_offer_revision_id is not null and
      ppl_channel_id is not null and ppl_start is not null and
      ppl_end is not null and ppl_timing_hours is not null) or
    (ppl_mode='no_ppl' and ppl_offer_revision_id is null and
      ppl_channel_id is null and ppl_program_id is null and
      ppl_start is null and ppl_end is null and ppl_timing_hours is null)),
  constraint selling_package_evaluation_action_check check(
    manual_policy_action in ('BUY','NEGOTIATE','TEST','NEEDS_INFO','SKIP')),
  constraint selling_package_evaluation_evidence_grade_check check(
    evidence_grade in ('verified_source','owner_confirmed','descriptive_only','incomplete')),
  constraint selling_package_evaluation_json_check check(
    jsonb_typeof(missing_fields)='array' and jsonb_typeof(tie_break)='object' and
    tie_break ?& array[
      'action_precedence','base_profit','downside_profit',
      'total_committed_cost','hs_start','hs_offer_revision_id',
      'ppl_offer_revision_id_or_zero'] and
    tie_break-array[
      'action_precedence','base_profit','downside_profit',
      'total_committed_cost','hs_start','hs_offer_revision_id',
      'ppl_offer_revision_id_or_zero']='{}'::jsonb),
  constraint selling_package_evaluation_batch_rank_unique
    unique(evaluation_batch_id,rank),
  constraint selling_package_evaluation_batch_candidate_unique
    unique(evaluation_batch_id,scenario_baseline_id),
  constraint selling_package_evaluation_id_batch_unique
    unique(id,evaluation_batch_id)
);
create unique index selling_package_one_winner_per_batch_idx
  on decision.selling_package_evaluations(evaluation_batch_id) where winner;

alter table decision.selling_package_evaluation_batches
  add constraint selling_package_batch_winner_scope_fk
  foreign key(winner_package_evaluation_id,id)
  references decision.selling_package_evaluations(id,evaluation_batch_id)
  deferrable initially deferred;

create table decision.selling_package_evaluation_evidence (
  id bigint generated always as identity primary key,
  package_evaluation_id bigint not null
    references decision.selling_package_evaluations(id) on delete restrict,
  evidence_kind text not null,
  source_ref text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_evaluation_evidence_kind_check
    check(evidence_kind in ('scenario_baseline','hs_offer','ppl_offer')),
  constraint selling_package_evaluation_evidence_ref_check check(
    source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500),
  constraint selling_package_evaluation_evidence_unique
    unique(package_evaluation_id,evidence_kind,source_ref)
);

create table biz.selling_package_owner_decisions (
  id bigint generated always as identity primary key,
  selling_case_id bigint not null references biz.selling_cases(id) on delete restrict,
  selling_case_revision_id bigint not null
    references biz.selling_case_revisions(id) on delete restrict,
  evaluation_batch_id bigint not null
    references decision.selling_package_evaluation_batches(id) on delete restrict,
  package_evaluation_id bigint
    references decision.selling_package_evaluations(id) on delete restrict,
  owner_action text not null,
  reason text not null,
  decided_by uuid not null,
  decided_at timestamptz not null default app.ppl_reference_created_at(),
  constraint selling_package_owner_action_check check(
    owner_action in ('accept','negotiate','test','skip','request_info')),
  constraint selling_package_owner_reason_check check(
    reason=btrim(reason) and char_length(reason) between 1 and 500),
  constraint selling_package_owner_evaluation_check check(
    package_evaluation_id is not null or
    owner_action in ('skip','request_info'))
);

create function decision.enforce_selling_package_scenario_set_chain()
returns trigger language plpgsql
set search_path=decision,pg_catalog,pg_temp as $$
declare parent decision.selling_package_scenario_sets%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no<>1 then raise exception 'scenario root must be revision 1'; end if;
  else
    select * into parent from decision.selling_package_scenario_sets
     where id=new.supersedes_id for key share;
    if parent.id is null or
       parent.selling_case_revision_id<>new.selling_case_revision_id or
       new.revision_no<>parent.revision_no+1 then
      raise exception 'invalid selling package scenario chain';
    end if;
  end if;
  return new;
end $$;
create trigger selling_package_scenario_set_chain
before insert on decision.selling_package_scenario_sets
for each row execute function decision.enforce_selling_package_scenario_set_chain();

create function app.validate_selling_package_scenarios_body(b jsonb)
returns void language plpgsql security definer
set search_path=app,pg_catalog,pg_temp as $$
declare item jsonb; allowed text[];
begin
  perform app.ppl_assert_keys(b,array[
    'selling_case_revision_id','prior_scenario_set_id','formula_version_id',
    'scenario_mode','baselines','values','confirmation_reason'],'/body');
  perform app.ppl_int64(b,'selling_case_revision_id','/body',false);
  perform app.ppl_int64(b,'prior_scenario_set_id','/body',true);
  perform app.ppl_int64(b,'formula_version_id','/body',false);
  if jsonb_typeof(b->'scenario_mode')<>'string' or
     b->>'scenario_mode'<>'owner_manual_package' then
    perform app.sp_raise_error(
      'PPL_INVALID_ENUM','패키지 수동 시나리오 모드가 필요합니다.',
      '/body/scenario_mode');
  end if;
  if jsonb_typeof(b->'confirmation_reason')<>'string' or
     char_length(btrim(b->>'confirmation_reason')) not between 1 and 500 then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','확인 사유가 필요합니다.',
      '/body/confirmation_reason');
  end if;
  if jsonb_typeof(b->'baselines')<>'array' or
     jsonb_array_length(b->'baselines') not between 1 and 400 then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','패키지 기준선 배열이 필요합니다.','/body/baselines');
  end if;
  if jsonb_typeof(b->'values')<>'array' or
     jsonb_array_length(b->'values') not between 3 and 1200 then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','패키지 시나리오 값 배열이 필요합니다.','/body/values');
  end if;
  for item in select value from jsonb_array_elements(b->'baselines') loop
    perform app.ppl_assert_keys(item,array[
      'client_ref','hs_offer_revision_id','ppl_offer_revision_id','ppl_mode',
      'formula_rule_id','metric_code','unit_code','source_ref',
      'assumption_rationale'],'/body/baselines');
    perform app.ppl_int64(item,'hs_offer_revision_id','/body/baselines',false);
    perform app.ppl_int64(item,'ppl_offer_revision_id','/body/baselines',true);
    perform app.ppl_int64(item,'formula_rule_id','/body/baselines',false);
    if jsonb_typeof(item->'client_ref')<>'string' or
       (item->>'client_ref')!~'^[a-z][a-z0-9_-]{0,63}$' or
       jsonb_typeof(item->'ppl_mode')<>'string' or
       item->>'ppl_mode' not in ('ppl','no_ppl') or
       ((item->>'ppl_mode')='ppl')<>(item->'ppl_offer_revision_id'<>'null'::jsonb) or
       jsonb_typeof(item->'metric_code')<>'string' or
       (item->>'metric_code')!~'^[a-z][a-z0-9_-]{0,63}$' or
       jsonb_typeof(item->'unit_code')<>'string' or
       (item->>'unit_code')!~'^[a-z][a-z0-9_-]{0,31}$' or
       jsonb_typeof(item->'assumption_rationale')<>'string' or
       char_length(btrim(item->>'assumption_rationale')) not between 1 and 500 or
       not (item->'source_ref'='null'::jsonb or
            (jsonb_typeof(item->'source_ref')='string' and
             char_length(btrim(item->>'source_ref')) between 1 and 500)) then
      perform app.sp_raise_error(
        'PPL_INVALID_TYPE','패키지 기준선 형식이 올바르지 않습니다.',
        '/body/baselines');
    end if;
  end loop;
  for item in select value from jsonb_array_elements(b->'values') loop
    perform app.ppl_assert_keys(item,array[
      'baseline_client_ref','scenario','value'],'/body/values');
    if jsonb_typeof(item->'baseline_client_ref')<>'string' or
       jsonb_typeof(item->'scenario')<>'string' or
       item->>'scenario' not in ('downside','base','upside') or
       jsonb_typeof(item->'value')<>'string' or
       (item->>'value')!~'^-?(0|[1-9][0-9]*)(\.[0-9]+)?$' or
       ((item->>'value')::numeric=0 and left(item->>'value',1)='-') then
      perform app.sp_raise_error(
        'PPL_INVALID_TYPE','패키지 시나리오 값 형식이 올바르지 않습니다.',
        '/body/values');
    end if;
    perform app.ppl_decimal(item,'value','/body/values',false,12);
  end loop;
end $$;

create function app.validate_selling_package_owner_decision_body(b jsonb)
returns void language plpgsql security definer
set search_path=app,pg_catalog,pg_temp as $$
begin
  perform app.ppl_assert_keys(b,array[
    'selling_case_id','selling_case_revision_id','evaluation_batch_id',
    'package_evaluation_id','owner_action','reason'],'/body');
  perform app.ppl_int64(b,'selling_case_id','/body',false);
  perform app.ppl_int64(b,'selling_case_revision_id','/body',false);
  perform app.ppl_int64(b,'evaluation_batch_id','/body',false);
  perform app.ppl_int64(b,'package_evaluation_id','/body',true);
  if jsonb_typeof(b->'owner_action')<>'string' or
     b->>'owner_action' not in ('accept','negotiate','test','skip','request_info') then
    perform app.sp_raise_error(
      'PPL_INVALID_ENUM','패키지 소유자 행동이 올바르지 않습니다.',
      '/body/owner_action');
  end if;
  if b->'package_evaluation_id'='null'::jsonb and
     b->>'owner_action' not in ('skip','request_info') then
    perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','선택 행동에는 패키지 평가가 필요합니다.',
      '/body/package_evaluation_id');
  end if;
  if jsonb_typeof(b->'reason')<>'string' or
     char_length(btrim(b->>'reason')) not between 1 and 500 then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','패키지 판단 사유가 필요합니다.','/body/reason');
  end if;
end $$;

create function decision._record_selling_package_manual_scenarios(
  b jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare case_revision bigint; prior_id bigint; formula_id bigint;
        current_head bigint; scenario_id bigint; revision_no integer;
        baseline jsonb; value_row jsonb; baseline_id bigint;
        baseline_map jsonb:='{}'::jsonb; candidate_count integer;
begin
  case_revision:=app.ppl_int64(b,'selling_case_revision_id','/body',false);
  prior_id:=app.ppl_int64(b,'prior_scenario_set_id','/body',true);
  formula_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  select s.id into current_head
    from decision.selling_package_scenario_sets s
   where s.selling_case_revision_id=case_revision and not exists(
     select 1 from decision.selling_package_scenario_sets n
      where n.supersedes_id=s.id)
   order by s.id desc limit 1;
  if current_head is distinct from prior_id or
     p_expected_head_id is distinct from prior_id then
    perform app.sp_raise_error(
      'PPL_STALE_HEAD','패키지 시나리오 기준점이 최신이 아닙니다.',
      '/expected_head_id');
  end if;
  if not exists(
    select 1 from biz.selling_case_revisions r
     where r.id=case_revision and not exists(
       select 1 from biz.selling_case_revisions n where n.supersedes_id=r.id)
  ) then perform app.sp_raise_error(
    'PPL_STALE_HEAD','판매 판단 개정이 최신이 아닙니다.',
    '/body/selling_case_revision_id'); end if;
  if not exists(select 1 from decision.formula_versions f where f.id=formula_id)
  then perform app.sp_raise_error(
    'PPL_SCOPE_MISMATCH','수식 버전이 존재하지 않습니다.',
    '/body/formula_version_id'); end if;
  revision_no:=case when prior_id is null then 1 else
    (select s.revision_no+1 from decision.selling_package_scenario_sets s
      where s.id=prior_id) end;
  insert into decision.selling_package_scenario_sets(
    selling_case_revision_id,revision_no,supersedes_id,formula_version_id,
    scenario_mode,confirmation_reason,created_by)
  values(case_revision,revision_no,prior_id,formula_id,
    b->>'scenario_mode',b->>'confirmation_reason',p_actor)
  returning id into scenario_id;

  for baseline in select value from jsonb_array_elements(b->'baselines') loop
    if not exists(
      select 1 from biz.hs_offer_revisions h
      join biz.hs_offers o on o.id=h.hs_offer_id
      join biz.selling_case_revisions c on c.id=case_revision
      where h.id=(baseline->>'hs_offer_revision_id')::bigint
        and o.selling_case_id=c.selling_case_id
        and h.selling_case_revision_id=case_revision
        and h.state='confirmed'
        and not exists(select 1 from biz.hs_offer_revisions n
                        where n.supersedes_id=h.id)
    ) then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','홈쇼핑 제안이 현재 판매 판단 범위와 다릅니다.',
      '/body/baselines/hs_offer_revision_id'); end if;
    if not exists(
      select 1 from decision.formula_commission_rules r
       where r.id=(baseline->>'formula_rule_id')::bigint
         and r.formula_version_id=formula_id
    ) then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','수식 규칙이 수식 버전과 다릅니다.',
      '/body/baselines/formula_rule_id'); end if;
    if baseline->>'ppl_mode'='ppl' and not exists(
      select 1 from biz.selling_package_link_sets s
      join biz.selling_package_candidate_links l on l.link_set_id=s.id
      where s.selling_case_revision_id=case_revision
        and not exists(select 1 from biz.selling_package_link_sets n
                        where n.supersedes_id=s.id)
        and l.hs_offer_revision_id=(baseline->>'hs_offer_revision_id')::bigint
        and l.ppl_offer_revision_id=(baseline->>'ppl_offer_revision_id')::bigint
    ) then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','PPL 기준선이 현재 후보 연결과 다릅니다.',
      '/body/baselines/ppl_offer_revision_id'); end if;
    insert into decision.selling_package_scenario_baselines(
      scenario_set_id,client_ref,hs_offer_revision_id,ppl_offer_revision_id,
      ppl_mode,formula_rule_id,metric_code,unit_code,source_ref,
      assumption_rationale)
    values(scenario_id,baseline->>'client_ref',
      (baseline->>'hs_offer_revision_id')::bigint,
      case when baseline->'ppl_offer_revision_id'='null'::jsonb then null
           else (baseline->>'ppl_offer_revision_id')::bigint end,
      baseline->>'ppl_mode',(baseline->>'formula_rule_id')::bigint,
      baseline->>'metric_code',baseline->>'unit_code',
      case when baseline->'source_ref'='null'::jsonb then null
           else baseline->>'source_ref' end,
      baseline->>'assumption_rationale') returning id into baseline_id;
    baseline_map:=baseline_map||jsonb_build_object(
      baseline->>'client_ref',baseline_id);
  end loop;
  for value_row in select value from jsonb_array_elements(b->'values') loop
    baseline_id:=(baseline_map->>(value_row->>'baseline_client_ref'))::bigint;
    if baseline_id is null then perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','시나리오 값의 기준선이 없습니다.',
      '/body/values/baseline_client_ref'); end if;
    insert into decision.selling_package_scenario_values(
      scenario_baseline_id,scenario,value)
    values(baseline_id,value_row->>'scenario',(value_row->>'value')::numeric);
  end loop;
  if exists(
    select 1 from decision.selling_package_scenario_baselines x
     where x.scenario_set_id=scenario_id and
       (select count(*) from decision.selling_package_scenario_values v
         where v.scenario_baseline_id=x.id)<>3
  ) then perform app.sp_raise_error(
    'PPL_SCOPE_MISMATCH','각 기준선에는 세 시나리오 값이 필요합니다.',
    '/body/values'); end if;
  if exists(
    select 1 from decision.selling_package_scenario_baselines x
    join decision.selling_package_scenario_values d
      on d.scenario_baseline_id=x.id and d.scenario='downside'
    join decision.selling_package_scenario_values m
      on m.scenario_baseline_id=x.id and m.scenario='base'
    join decision.selling_package_scenario_values u
      on u.scenario_baseline_id=x.id and u.scenario='upside'
    where x.scenario_set_id=scenario_id and (d.value>m.value or m.value>u.value)
  ) then perform app.sp_raise_error(
    'PPL_SCOPE_MISMATCH','시나리오 순서는 downside, base, upside여야 합니다.',
    '/body/values'); end if;
  select count(*) into candidate_count
    from decision.selling_package_scenario_baselines
   where scenario_set_id=scenario_id;
  return jsonb_build_object(
    'scenario_set_id',scenario_id,'candidate_count',candidate_count,
    'value_count',(select count(*)
      from decision.selling_package_scenario_values v
      join decision.selling_package_scenario_baselines x
        on x.id=v.scenario_baseline_id where x.scenario_set_id=scenario_id));
end $$;

create function decision._seal_selling_package_evaluation(
  b jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=decision,biz,app,public,pg_catalog,pg_temp as $$
declare v_case bigint; v_case_revision bigint; active record;
        v_policy decision.risk_policies%rowtype;
        v_choice biz.ppl_choice_set_revisions%rowtype;
        v_scenario_set bigint; v_batch bigint; v_snapshot jsonb;
        v_snapshot_sha text; v_candidate record; v_winner bigint;
        v_down numeric; v_base numeric; v_up numeric; v_rate numeric;
        v_scale integer; v_rounding text; v_hs_comm numeric;
        v_formula_kind text; v_contribution_per_unit numeric;
        v_rounding_point text; v_money_scale integer;
        v_hs_fixed numeric; v_ppl_cost numeric; v_total numeric;
        v_down_contribution numeric; v_base_contribution numeric;
        v_up_contribution numeric; v_down_profit numeric;
        v_base_profit numeric; v_up_profit numeric;
        v_hard_fail boolean; v_hard_unknown boolean;
        v_action text; v_reasons text[]; v_missing jsonb;
        v_facts jsonb; v_precedence integer; v_count integer;
        v_cutoff timestamptz; v_non_quote numeric; v_quote_ceiling numeric;
        v_required_contribution numeric; v_downside_loss numeric;
        v_choice_spend numeric:=0; v_month_spend numeric:=0;
        v_experimental_spend numeric:=0; v_effective_choice_cap numeric;
        v_effective_downside_cap numeric; v_choice_exceeded boolean;
        v_month_exceeded boolean; v_experimental_exceeded boolean;
        v_downside_exceeded boolean; v_quote_exceeded boolean;
        v_evidence_grade text;
begin
  perform app.ppl_assert_keys(
    b,array['selling_case_id','selling_case_revision_id'],'/body');
  v_case:=app.ppl_int64(b,'selling_case_id','/body',false);
  v_case_revision:=app.ppl_int64(b,'selling_case_revision_id','/body',false);
  if p_expected_head_id is distinct from v_case_revision then
    perform app.sp_raise_error(
      'PPL_STALE_HEAD','판매 판단 개정 기준점이 다릅니다.','/expected_head_id');
  end if;
  if not exists(
    select 1 from biz.selling_case_revisions r
     where r.id=v_case_revision and r.selling_case_id=v_case and
       not exists(select 1 from biz.selling_case_revisions n
                   where n.supersedes_id=r.id)
  ) then perform app.sp_raise_error(
    'PPL_STALE_HEAD','판매 판단 개정이 최신이 아닙니다.',
    '/body/selling_case_revision_id'); end if;
  select * into active from decision._active_ppl_policy();
  if active.id is null then perform app.sp_raise_error(
    'PPL_POLICY_INACTIVE','활성 승인 정책이 없습니다.',null); end if;
  select * into v_policy from decision.risk_policies
   where id=active.risk_policy_id;
  v_cutoff:=app.ppl_reference_created_at();
  select s.id into v_scenario_set
    from decision.selling_package_scenario_sets s
   where s.selling_case_revision_id=v_case_revision
     and s.formula_version_id=active.formula_version_id
     and not exists(select 1 from decision.selling_package_scenario_sets n
                     where n.supersedes_id=s.id)
   order by s.id desc limit 1;
  if v_scenario_set is null then perform app.sp_raise_error(
    'PPL_SCOPE_MISMATCH','활성 수식에 맞는 패키지 시나리오가 없습니다.',
    '/body/selling_case_revision_id'); end if;

  create temporary table pg_temp.package_candidates on commit drop as
  with current_hs as (
    select h.* from biz.hs_offer_revisions h
    join biz.hs_offers o on o.id=h.hs_offer_id
    where o.selling_case_id=v_case and
      h.selling_case_revision_id=v_case_revision and h.state='confirmed' and
      (h.quote_expiry is null or
       h.quote_expiry>=(v_cutoff at time zone 'UTC')::date) and
      not exists(select 1 from biz.hs_offer_revisions n where n.supersedes_id=h.id)
  ), current_links as (
    select l.* from biz.selling_package_link_sets s
    join biz.selling_package_candidate_links l on l.link_set_id=s.id
    join biz.ppl_choice_set_revisions cr
      on cr.id=l.ppl_choice_set_revision_id
    where s.selling_case_revision_id=v_case_revision and
      not exists(select 1 from biz.selling_package_link_sets n
                  where n.supersedes_id=s.id) and
      not exists(select 1 from biz.ppl_choice_set_revisions n
                  where n.supersedes_id=cr.id)
  ), candidates as (
    select h.id hs_offer_revision_id,null::bigint ppl_offer_revision_id,
           null::bigint ppl_choice_set_revision_id,null::bigint[] ppl_deliverable_ids,
           'no_ppl'::text ppl_mode
      from current_hs h
    union all
    select h.id,l.ppl_offer_revision_id,l.ppl_choice_set_revision_id,
           l.ppl_deliverable_ids,'ppl'::text
      from current_hs h join current_links l on l.hs_offer_revision_id=h.id
      join biz.ppl_offer_revisions p on p.id=l.ppl_offer_revision_id
      join biz.ppl_offer_options o on o.id=p.option_id
      join biz.ppl_choice_set_revisions cr
        on cr.id=l.ppl_choice_set_revision_id and cr.choice_set_id=o.choice_set_id
     where p.state='confirmed' and
       (p.quote_expiry is null or
        p.quote_expiry>=(v_cutoff at time zone 'UTC')::date) and
       not exists(select 1 from biz.ppl_offer_revisions n where n.supersedes_id=p.id) and
       not exists(
         select 1 from unnest(l.ppl_deliverable_ids) u(deliverable_id)
         left join biz.ppl_offer_deliverables d
           on d.id=u.deliverable_id and d.offer_revision_id=p.id
          and d.proposed_air_start>=h.proposed_start
          and d.proposed_air_end<=h.proposed_end
         where d.id is null)
  )
  select c.*,x.id scenario_baseline_id,x.formula_rule_id,
         h.channel_id hs_channel_id,h.proposed_start,h.proposed_end,
         h.commission_rate,h.fixed_fee,h.per_settled_unit_fee,
         scr.available_units,
         d.channel_id ppl_channel_id,d.program_id ppl_program_id,
         d.ppl_start,d.ppl_end,
         extract(epoch from (d.ppl_start-h.proposed_start))/3600 ppl_timing_hours,
         h.source_ref hs_source_ref,x.source_ref baseline_source_ref,
         p.source_ref ppl_source_ref
    from candidates c
    left join decision.selling_package_scenario_baselines x
      on x.scenario_set_id=v_scenario_set
     and x.hs_offer_revision_id=c.hs_offer_revision_id
     and x.ppl_mode=c.ppl_mode
     and x.ppl_offer_revision_id is not distinct from c.ppl_offer_revision_id
    join biz.hs_offer_revisions h on h.id=c.hs_offer_revision_id
    join biz.selling_case_revisions scr on scr.id=h.selling_case_revision_id
    left join biz.ppl_offer_revisions p on p.id=c.ppl_offer_revision_id
    left join lateral(
      select min(pd.channel_id) channel_id,min(pd.program_id) program_id,
             min(pd.proposed_air_start) ppl_start,
             max(pd.proposed_air_end) ppl_end
        from biz.ppl_offer_deliverables pd
       where pd.id=any(c.ppl_deliverable_ids)
    ) d on c.ppl_mode='ppl';

  select count(*) into v_count from pg_temp.package_candidates
   where scenario_baseline_id is not null;
  select jsonb_build_object(
    'candidates',coalesce(jsonb_agg(jsonb_build_object(
      'hs_offer_revision_id',q.hs_offer_revision_id,
      'ppl_mode',q.ppl_mode,
      'ppl_offer_revision_id',q.ppl_offer_revision_id,
      'scenario_baseline_id',q.scenario_baseline_id)
      order by q.ppl_mode,q.hs_offer_revision_id,
               coalesce(q.ppl_offer_revision_id,0)) filter(
                 where q.scenario_baseline_id is not null),'[]'::jsonb),
    'formula_version_id',active.formula_version_id,
    'policy_activation_id',active.id,
    'risk_policy_id',active.risk_policy_id,
    'scenario_set_id',v_scenario_set,
    'selling_case_revision_id',v_case_revision)||
    case when count(*) filter(where q.scenario_baseline_id is null)>0 then
      jsonb_build_object('excluded_candidates',jsonb_agg(jsonb_build_object(
        'hs_offer_revision_id',q.hs_offer_revision_id,
        'ppl_mode',q.ppl_mode,
        'ppl_offer_revision_id',q.ppl_offer_revision_id,
        'missing_fields',jsonb_build_array(jsonb_build_object(
          'code','missing_package_scenario','path','/scenarios','scope_id',
          coalesce(q.ppl_offer_revision_id,q.hs_offer_revision_id))))
        order by q.ppl_mode,q.hs_offer_revision_id,
                 coalesce(q.ppl_offer_revision_id,0)) filter(
                   where q.scenario_baseline_id is null))
    else '{}'::jsonb end
    into v_snapshot from pg_temp.package_candidates q;
  v_snapshot_sha:=encode(
    public.digest(convert_to(v_snapshot::text,'UTF8'),'sha256'),'hex');
  create temporary table pg_temp.package_results(
    scenario_baseline_id bigint not null,
    hs_offer_revision_id bigint not null,
    ppl_offer_revision_id bigint,
    ppl_mode text not null,
    hs_channel_id bigint not null,
    proposed_start timestamptz not null,
    proposed_end timestamptz not null,
    ppl_channel_id bigint,
    ppl_program_id bigint,
    ppl_start timestamptz,
    ppl_end timestamptz,
    ppl_timing_hours numeric,
    hs_commission_amount numeric,
    hs_fixed_fee numeric,
    ppl_all_in_cost numeric,
    total_committed_cost numeric,
    downside_contribution numeric,
    base_contribution numeric,
    upside_contribution numeric,
    downside_profit numeric,
    base_profit numeric,
    upside_profit numeric,
    required_contribution_to_break_even numeric,
    scenario_based_quote_ceiling numeric,
    manual_policy_action text not null,
    reason_codes text[] not null,
    missing_fields jsonb not null,
    evidence_grade text not null,
    tie_break jsonb not null,
    baseline_source_ref text,
    hs_source_ref text,
    ppl_source_ref text
  ) on commit drop;

  for v_candidate in select * from pg_temp.package_candidates
           where scenario_baseline_id is not null
           order by ppl_mode,hs_offer_revision_id,coalesce(ppl_offer_revision_id,0)
  loop
    v_required_contribution:=null; v_quote_ceiling:=null;
    v_downside_loss:=null; v_non_quote:=null;
    select max(value) filter(where scenario='downside'),
           max(value) filter(where scenario='base'),
           max(value) filter(where scenario='upside')
      into v_down,v_base,v_up
      from decision.selling_package_scenario_values
     where scenario_baseline_id=v_candidate.scenario_baseline_id;
    select r.rate,r.scale,r.rounding_mode,r.formula_kind,
           r.contribution_per_unit,r.rounding_point,r.final_money_scale
      into v_rate,v_scale,v_rounding,v_formula_kind,
           v_contribution_per_unit,v_rounding_point,v_money_scale
      from decision.formula_commission_rules r
     where r.id=v_candidate.formula_rule_id
       and r.formula_version_id=active.formula_version_id;
    v_reasons:='{}'; v_missing:='[]'::jsonb;
    v_hard_fail:=false; v_hard_unknown:=false;
    if v_candidate.ppl_mode='ppl' then
      select exists(select 1 from biz.ppl_offer_constraint_facts f
                     where f.offer_revision_id=v_candidate.ppl_offer_revision_id
                       and f.value='fail'),
             exists(select 1 from biz.ppl_offer_constraint_facts f
                     where f.offer_revision_id=v_candidate.ppl_offer_revision_id
                       and f.value='unknown') or
             exists(
               select 1 from unnest(array[
                 'inventory_available','timing_operationally_usable',
                 'regulatory_approved','target_audience_fit',
                 'price_promotion_compatible','competing_promotion_clear',
                 'category_exclusivity_clear','required_deliverables_complete',
                 'make_good_refund_adequate','outcome_measurable'])
                   as required(constraint_code)
               where not exists(
                 select 1 from biz.ppl_offer_constraint_facts f
                  where f.offer_revision_id=v_candidate.ppl_offer_revision_id
                    and f.constraint_code=required.constraint_code))
        into v_hard_fail,v_hard_unknown;
    end if;
    if v_candidate.commission_rate is null then
      v_missing:=v_missing||jsonb_build_array(jsonb_build_object(
        'code','missing_hs_commission_rate','path','/hs_offer/commission_rate'));
    end if;
    if v_candidate.fixed_fee is null then
      v_missing:=v_missing||jsonb_build_array(jsonb_build_object(
        'code','missing_hs_fixed_fee','path','/hs_offer/fixed_fee'));
    end if;
    if v_candidate.per_settled_unit_fee is not null and
       v_candidate.available_units is null then
      v_missing:=v_missing||jsonb_build_array(jsonb_build_object(
        'code','missing_available_units','path','/selling_case/available_units'));
    end if;
    if v_formula_kind is null or
       (v_formula_kind='linear_rate' and v_rate is null) or
       (v_formula_kind='per_settled_unit' and v_contribution_per_unit is null) or
       v_down is null or v_base is null or v_up is null then
      v_missing:=v_missing||jsonb_build_array(jsonb_build_object(
        'code','missing_formula_operand','path','/scenario'));
    end if;
    if v_hard_fail then v_reasons:=array_append(v_reasons,'hard_constraint_failed'); end if;
    if v_hard_unknown then v_reasons:=array_append(v_reasons,'hard_constraint_unknown'); end if;

    if jsonb_array_length(v_missing)>0 or v_hard_fail or v_hard_unknown then
      v_hs_comm:=null; v_hs_fixed:=null; v_ppl_cost:=null; v_total:=null;
      v_down_contribution:=null; v_base_contribution:=null;
      v_up_contribution:=null; v_down_profit:=null; v_base_profit:=null;
      v_up_profit:=null;
      if v_hard_fail then v_action:='SKIP';
      else v_action:='NEEDS_INFO'; end if;
    else
      v_down_contribution:=case v_formula_kind
        when 'linear_rate' then v_down*v_rate
        when 'per_settled_unit' then v_down*v_contribution_per_unit
        when 'direct_campaign_contribution' then v_down end;
      v_base_contribution:=case v_formula_kind
        when 'linear_rate' then v_base*v_rate
        when 'per_settled_unit' then v_base*v_contribution_per_unit
        when 'direct_campaign_contribution' then v_base end;
      v_up_contribution:=case v_formula_kind
        when 'linear_rate' then v_up*v_rate
        when 'per_settled_unit' then v_up*v_contribution_per_unit
        when 'direct_campaign_contribution' then v_up end;
      if v_rounding_point='per_line' then
        v_down_contribution:=decision._ppl_round(
          v_down_contribution,v_scale,v_rounding);
        v_base_contribution:=decision._ppl_round(
          v_base_contribution,v_scale,v_rounding);
        v_up_contribution:=decision._ppl_round(
          v_up_contribution,v_scale,v_rounding);
      end if;
      v_down_contribution:=decision._ppl_round(
        v_down_contribution,v_money_scale,v_rounding);
      v_base_contribution:=decision._ppl_round(
        v_base_contribution,v_money_scale,v_rounding);
      v_up_contribution:=decision._ppl_round(
        v_up_contribution,v_money_scale,v_rounding);
      v_hs_comm:=decision._ppl_round(
        v_base*v_candidate.commission_rate,0,v_rounding);
      v_hs_fixed:=v_candidate.fixed_fee+coalesce(
        v_candidate.per_settled_unit_fee*v_candidate.available_units,0);
      if v_candidate.ppl_mode='no_ppl' then v_ppl_cost:=0;
      else
        select quoted_base_amount+nonrecoverable_vat_amount+agency_fee+
               production_cost+other_cost into v_ppl_cost
          from biz.ppl_offer_revisions
         where id=v_candidate.ppl_offer_revision_id;
      end if;
      if v_ppl_cost is null then
        v_total:=null; v_down_profit:=null; v_base_profit:=null; v_up_profit:=null;
        v_missing:=jsonb_build_array(jsonb_build_object(
          'code','missing_ppl_cost','path','/ppl_offer/cost'));
        v_action:='NEEDS_INFO';
      else
        v_total:=v_hs_comm+v_hs_fixed+v_ppl_cost;
        v_down_profit:=v_down_contribution-v_total;
        v_base_profit:=v_base_contribution-v_total;
        v_up_profit:=v_up_contribution-v_total;
        v_required_contribution:=v_total;
        select nonrecoverable_vat_amount+agency_fee+production_cost+other_cost,
               quoted_base_amount
          into v_non_quote,v_rate
          from biz.ppl_offer_revisions
         where id=v_candidate.ppl_offer_revision_id;
        if v_candidate.ppl_mode='no_ppl' then
          v_non_quote:=0; v_rate:=0;
        end if;
        v_quote_ceiling:=greatest(0,v_down_contribution-v_hs_comm-v_hs_fixed-
          v_non_quote-coalesce(v_policy.risk_reserve_amount,0));
        v_downside_loss:=greatest(0,-v_down_profit);
        v_choice_spend:=0; v_month_spend:=0; v_experimental_spend:=0;
        v_effective_choice_cap:=v_policy.choice_set_budget_amount;
        v_effective_downside_cap:=v_policy.downside_limit_amount;
        if v_candidate.ppl_choice_set_revision_id is not null then
          select * into v_choice from biz.ppl_choice_set_revisions
           where id=v_candidate.ppl_choice_set_revision_id;
          select min(cap) into v_effective_choice_cap from unnest(array[
            v_choice.choice_set_budget_amount,
            v_policy.choice_set_budget_amount]) cap where cap is not null;
          select min(cap) into v_effective_downside_cap from unnest(array[
            v_choice.downside_limit_amount,
            v_policy.downside_limit_amount]) cap where cap is not null;
          select * into v_choice_spend,v_month_spend,v_experimental_spend
            from decision.booking_spend_as_of(
              v_choice.choice_set_id,v_policy.business_timezone,v_cutoff);
        end if;
        v_choice_exceeded:=v_effective_choice_cap is not null and
          v_choice_spend+v_ppl_cost>v_effective_choice_cap;
        v_month_exceeded:=v_policy.monthly_budget_amount is not null and
          v_month_spend+v_ppl_cost>v_policy.monthly_budget_amount;
        v_experimental_exceeded:=v_policy.experimental_budget_amount is not null and
          v_experimental_spend+v_ppl_cost>v_policy.experimental_budget_amount;
        v_downside_exceeded:=v_effective_downside_cap is not null and
          v_downside_loss>v_effective_downside_cap;
        v_quote_exceeded:=v_candidate.ppl_mode='ppl' and v_rate>v_quote_ceiling;
        if v_choice_exceeded then v_reasons:=array_append(
          v_reasons,'choice_budget_exceeded'); end if;
        if v_month_exceeded then v_reasons:=array_append(
          v_reasons,'monthly_budget_exceeded'); end if;
        if v_policy.experimental_budget_amount is null then
          v_reasons:=array_append(v_reasons,'experimental_budget_unavailable');
        elsif v_experimental_exceeded then v_reasons:=array_append(
          v_reasons,'experimental_budget_exceeded'); end if;
        if v_downside_exceeded then v_reasons:=array_append(
          v_reasons,'downside_cap_exceeded'); end if;
        if v_quote_exceeded then v_reasons:=array_append(
          v_reasons,'quote_above_ceiling'); end if;
        if not v_policy.manual_buy_allowed then v_reasons:=array_append(
          v_reasons,'manual_buy_disabled'); end if;
        v_reasons:=array_append(v_reasons,'calculation_available');
        v_facts:=jsonb_build_object(
          'calculation_available',true,
          'hard_constraint_failed',false,'hard_constraint_unknown',false,
          'missing_critical_term',false,'offer_expired',false,
          'offer_withdrawn',false,'unsupported_objective',false,
          'invalid_vat',false,'invalid_scenario',false,
          'mixed_denominators',false,'denominator_unavailable',false,
          'choice_budget_exceeded',v_choice_exceeded,
          'monthly_budget_exceeded',v_month_exceeded,
          'experimental_budget_unavailable',
            v_policy.experimental_budget_amount is null,
          'experimental_budget_exceeded',v_experimental_exceeded,
          'downside_cap_exceeded',v_downside_exceeded,
          'quote_above_ceiling',v_quote_exceeded,
          'manual_buy_disabled',not v_policy.manual_buy_allowed,
          'no_quote_curable_path',v_quote_ceiling<=0,
          'all_in_cost',v_total,'downside_loss',v_downside_loss,
          'effective_downside_limit',v_effective_downside_cap,
          'candidate_commitment',v_ppl_cost,
          'choice_spend',v_choice_spend,'choice_budget',v_effective_choice_cap,
          'monthly_spend',v_month_spend,
          'monthly_budget',v_policy.monthly_budget_amount,
          'experimental_spend',v_experimental_spend,
          'experimental_budget',v_policy.experimental_budget_amount,
          'quoted_base_amount',v_rate,
          'scenario_based_quote_ceiling',v_quote_ceiling);
        v_action:=decision._ppl_select_action(active.risk_policy_id,v_facts);
        if v_action='BUY' and (not v_policy.manual_buy_allowed or
             v_choice_exceeded or v_month_exceeded or v_downside_exceeded) then
          perform app.sp_raise_error(
            'PPL_POLICY_INACTIVE','BUY 규칙이 고정 안전 조건과 충돌합니다.',null);
        end if;
        if v_action='TEST' and (not v_policy.pilot_booking_allowed or
             v_policy.experimental_budget_amount is null or
             v_choice_exceeded or v_month_exceeded or
             v_experimental_exceeded or v_downside_exceeded) then
          perform app.sp_raise_error(
            'PPL_POLICY_INACTIVE','TEST 규칙이 고정 안전 조건과 충돌합니다.',null);
        end if;
        if v_action='NEGOTIATE' and v_quote_ceiling<=0 then
          perform app.sp_raise_error(
            'PPL_POLICY_INACTIVE','NEGOTIATE에는 양수 견적 상한이 필요합니다.',null);
        end if;
      end if;
    end if;
    v_evidence_grade:=case when jsonb_array_length(v_missing)>0 or
      v_hard_unknown then 'incomplete' else 'owner_confirmed' end;
    v_precedence:=case v_action when 'BUY' then 1 when 'NEGOTIATE' then 2
      when 'TEST' then 3 when 'NEEDS_INFO' then 4 else 5 end;
    insert into pg_temp.package_results(
      scenario_baseline_id,hs_offer_revision_id,ppl_offer_revision_id,ppl_mode,
      hs_channel_id,proposed_start,proposed_end,ppl_channel_id,ppl_program_id,
      ppl_start,ppl_end,ppl_timing_hours,
      hs_commission_amount,hs_fixed_fee,ppl_all_in_cost,
      total_committed_cost,downside_contribution,base_contribution,
      upside_contribution,downside_profit,base_profit,upside_profit,
      required_contribution_to_break_even,scenario_based_quote_ceiling,
      manual_policy_action,reason_codes,missing_fields,evidence_grade,tie_break,
      baseline_source_ref,hs_source_ref,ppl_source_ref)
    values(v_candidate.scenario_baseline_id,
      v_candidate.hs_offer_revision_id,v_candidate.ppl_offer_revision_id,
      v_candidate.ppl_mode,v_candidate.hs_channel_id,
      v_candidate.proposed_start,v_candidate.proposed_end,
      v_candidate.ppl_channel_id,v_candidate.ppl_program_id,
      v_candidate.ppl_start,v_candidate.ppl_end,v_candidate.ppl_timing_hours,
      v_hs_comm,v_hs_fixed,v_ppl_cost,
      v_total,v_down_contribution,v_base_contribution,v_up_contribution,
      v_down_profit,v_base_profit,v_up_profit,
      v_required_contribution,v_quote_ceiling,v_action,
      decision.sorted_unique_text_array(v_reasons),v_missing,v_evidence_grade,
      jsonb_build_object(
        'action_precedence',v_precedence,'base_profit',v_base_profit,
        'downside_profit',v_down_profit,'total_committed_cost',v_total,
        'hs_start',v_candidate.proposed_start,
        'hs_offer_revision_id',v_candidate.hs_offer_revision_id,
        'ppl_offer_revision_id_or_zero',
          coalesce(v_candidate.ppl_offer_revision_id,0)),
      v_candidate.baseline_source_ref,v_candidate.hs_source_ref,
      v_candidate.ppl_source_ref);
  end loop;

  create temporary table pg_temp.package_ranked on commit drop as
  select nextval(pg_get_serial_sequence(
           'decision.selling_package_evaluations','id'))::bigint evaluation_id,
         row_number() over(order by
           (r.tie_break->>'action_precedence')::integer,
           r.base_profit desc nulls last,r.downside_profit desc nulls last,
           r.total_committed_cost asc nulls last,r.proposed_start,
           r.hs_offer_revision_id,coalesce(r.ppl_offer_revision_id,0))::integer rank,
         r.*
    from pg_temp.package_results r
   order by (r.tie_break->>'action_precedence')::integer,
            r.base_profit desc nulls last,r.downside_profit desc nulls last,
            r.total_committed_cost asc nulls last,r.proposed_start,
            r.hs_offer_revision_id,coalesce(r.ppl_offer_revision_id,0);
  select evaluation_id into v_winner from pg_temp.package_ranked
   where manual_policy_action in ('BUY','NEGOTIATE','TEST')
     and base_profit is not null order by rank limit 1;
  v_batch:=nextval(pg_get_serial_sequence(
    'decision.selling_package_evaluation_batches','id'));
  insert into decision.selling_package_evaluation_batches(
    id,selling_case_id,selling_case_revision_id,scenario_set_id,
    formula_version_id,risk_policy_id,policy_activation_id,cutoff_at,input_snapshot,
    snapshot_format,snapshot_sha256,winner_package_evaluation_id,created_by)
  overriding system value
  values(v_batch,v_case,v_case_revision,v_scenario_set,
    active.formula_version_id,active.risk_policy_id,active.id,v_cutoff,v_snapshot,
    'pg-jsonb-text-v1',v_snapshot_sha,v_winner,p_actor);
  insert into decision.selling_package_evaluations(
    id,evaluation_batch_id,scenario_baseline_id,rank,hs_offer_revision_id,
    ppl_offer_revision_id,ppl_mode,hs_channel_id,hs_start,hs_end,
    ppl_channel_id,ppl_program_id,ppl_start,ppl_end,ppl_timing_hours,
    hs_commission_amount,hs_fixed_fee,
    ppl_all_in_cost,total_committed_cost,downside_contribution,
    base_contribution,upside_contribution,downside_profit,base_profit,
    upside_profit,required_contribution_to_break_even,
    scenario_based_quote_ceiling,manual_policy_action,reason_codes,
    missing_fields,winner,evidence_grade,tie_break)
  overriding system value
  select evaluation_id,v_batch,scenario_baseline_id,rank,
    hs_offer_revision_id,ppl_offer_revision_id,ppl_mode,hs_channel_id,
    proposed_start,proposed_end,ppl_channel_id,ppl_program_id,ppl_start,ppl_end,
    ppl_timing_hours,hs_commission_amount,
    hs_fixed_fee,ppl_all_in_cost,total_committed_cost,downside_contribution,
    base_contribution,upside_contribution,downside_profit,base_profit,
    upside_profit,required_contribution_to_break_even,
    scenario_based_quote_ceiling,manual_policy_action,reason_codes,missing_fields,
    coalesce(evaluation_id=v_winner,false),evidence_grade,tie_break
  from pg_temp.package_ranked order by rank;
  insert into decision.selling_package_evaluation_evidence(
    package_evaluation_id,evidence_kind,source_ref)
  select evaluation_id,'scenario_baseline',baseline_source_ref
    from pg_temp.package_ranked where baseline_source_ref is not null
  union all
  select evaluation_id,'hs_offer',hs_source_ref
    from pg_temp.package_ranked where hs_source_ref is not null
  union all
  select evaluation_id,'ppl_offer',ppl_source_ref
    from pg_temp.package_ranked where ppl_source_ref is not null;
  return jsonb_build_object(
    'evaluation_batch_id',v_batch,
    'winner_package_evaluation_id',v_winner,'candidate_count',v_count);
end $$;

create function decision._record_selling_package_owner_decision(
  b jsonb,p_expected_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare v_case bigint; v_revision bigint; v_batch bigint; v_eval bigint;
        v_id bigint;
begin
  v_case:=app.ppl_int64(b,'selling_case_id','/body',false);
  v_revision:=app.ppl_int64(b,'selling_case_revision_id','/body',false);
  v_batch:=app.ppl_int64(b,'evaluation_batch_id','/body',false);
  v_eval:=app.ppl_int64(b,'package_evaluation_id','/body',true);
  if p_expected_head_id is distinct from v_batch then
    perform app.sp_raise_error(
      'PPL_STALE_HEAD','패키지 평가 기준점이 다릅니다.','/expected_head_id');
  end if;
  if not exists(
    select 1 from decision.selling_package_evaluation_batches x
     where x.id=v_batch and x.selling_case_id=v_case
       and x.selling_case_revision_id=v_revision
  ) or (v_eval is not null and not exists(
    select 1 from decision.selling_package_evaluations x
     where x.id=v_eval and x.evaluation_batch_id=v_batch)) then
    perform app.sp_raise_error(
      'PPL_SCOPE_MISMATCH','패키지 판단 범위가 평가와 다릅니다.',
      '/body/evaluation_batch_id');
  end if;
  insert into biz.selling_package_owner_decisions(
    selling_case_id,selling_case_revision_id,evaluation_batch_id,
    package_evaluation_id,owner_action,reason,decided_by)
  values(v_case,v_revision,v_batch,v_eval,b->>'owner_action',b->>'reason',p_actor)
  returning id into v_id;
  return jsonb_build_object(
    'owner_decision_id',v_id,'evaluation_batch_id',v_batch,
    'package_evaluation_id',v_eval);
end $$;

create function biz.record_selling_package_manual_scenarios(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,decision,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'record_selling_package_manual_scenarios');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_selling_package_scenarios_body(p_command->'body');
  data:=decision._record_selling_package_manual_scenarios(
    p_command->'body',c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  if em='PPL_POLICY_INACTIVE' and eh='selling-package-api-v1' then raise; end if;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.seal_selling_package_evaluation(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,decision,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'seal_selling_package_evaluation');
  if c.replay_response is not null then return c.replay_response; end if;
  data:=decision._seal_selling_package_evaluation(
    p_command->'body',c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  if em='PPL_POLICY_INACTIVE' and eh='selling-package-api-v1' then raise; end if;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.record_selling_package_owner_decision(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,decision,app,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; data jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'record_selling_package_owner_decision');
  if c.replay_response is not null then return c.replay_response; end if;
  perform app.validate_selling_package_owner_decision_body(p_command->'body');
  data:=decision._record_selling_package_owner_decision(
    p_command->'body',c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,data,'[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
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
  'create_selling_case','revise_selling_case','record_hs_offer_revision',
  'record_selling_package_candidate_links',
  'record_selling_package_manual_scenarios',
  'seal_selling_package_evaluation','record_selling_package_owner_decision'
));

do $$
declare t text;
begin
  foreach t in array array[
    'selling_package_scenario_sets','selling_package_scenario_baselines',
    'selling_package_scenario_values','selling_package_evaluation_batches',
    'selling_package_evaluations','selling_package_evaluation_evidence'
  ] loop
    execute format('alter table decision.%I enable row level security',t);
    execute format(
      'revoke all on table decision.%I from public,anon,authenticated',t);
    execute format(
      'revoke all on sequence decision.%I_id_seq from public,anon,authenticated',t);
    execute format(
      'create trigger %I before update or delete on decision.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on decision.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

alter table biz.selling_package_owner_decisions enable row level security;
revoke all on table biz.selling_package_owner_decisions
  from public,anon,authenticated;
revoke all on sequence biz.selling_package_owner_decisions_id_seq
  from public,anon,authenticated;
create policy selling_package_owner_decisions_member_read
  on biz.selling_package_owner_decisions for select to authenticated
  using(app.is_active_member());
grant select on table biz.selling_package_owner_decisions to authenticated;
create trigger selling_package_owner_decisions_immutable
before update or delete on biz.selling_package_owner_decisions
for each row execute function biz.ppl_block_mutation();
create trigger selling_package_owner_decisions_no_truncate
before truncate on biz.selling_package_owner_decisions
for each statement execute function biz.ppl_block_mutation();

revoke execute on function
  app.validate_selling_package_scenarios_body(jsonb),
  app.validate_selling_package_owner_decision_body(jsonb),
  decision.enforce_selling_package_scenario_set_chain(),
  decision._record_selling_package_manual_scenarios(jsonb,bigint,uuid),
  decision._seal_selling_package_evaluation(jsonb,bigint,uuid),
  decision._record_selling_package_owner_decision(jsonb,bigint,uuid)
  from public,anon,authenticated;
revoke execute on function
  biz.record_selling_package_manual_scenarios(jsonb),
  biz.seal_selling_package_evaluation(jsonb),
  biz.record_selling_package_owner_decision(jsonb)
  from public,anon;
grant execute on function
  biz.record_selling_package_manual_scenarios(jsonb),
  biz.seal_selling_package_evaluation(jsonb),
  biz.record_selling_package_owner_decision(jsonb)
  to authenticated;
