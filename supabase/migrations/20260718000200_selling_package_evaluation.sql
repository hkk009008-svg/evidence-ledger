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
  perform app.ppl_reference_snapshot_lock();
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
        v_needs_info_required boolean; v_hard_skip_required boolean;
        v_buy_eligible boolean; v_test_eligible boolean;
        v_negotiate_eligible boolean; v_experimental_allowed boolean;
        v_evidence_grade text;
begin
  perform app.ppl_reference_snapshot_lock();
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
        v_choice:=null;
        v_experimental_allowed:=false;
        if v_candidate.ppl_mode='ppl' then
          select * into v_choice from biz.ppl_choice_set_revisions
           where id=v_candidate.ppl_choice_set_revision_id;
          if v_choice.id is null then perform app.sp_raise_error(
            'PPL_SCOPE_MISMATCH','연결된 PPL 선택 개정이 없습니다.',
            '/selling_package/ppl_choice_set_revision_id'); end if;
          v_experimental_allowed:=v_choice.experimental_allowed;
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
        v_needs_info_required:=v_hard_unknown or
          jsonb_array_length(v_missing)>0;
        v_hard_skip_required:=v_hard_fail or v_choice_exceeded or
          v_month_exceeded or v_downside_exceeded;
        v_buy_eligible:=not v_needs_info_required and not v_hard_skip_required and
          v_policy.manual_buy_allowed and not coalesce(v_rate>v_quote_ceiling,true);
        v_test_eligible:=not v_needs_info_required and not v_hard_skip_required and
          v_policy.pilot_booking_allowed and v_experimental_allowed and
          v_policy.experimental_budget_amount is not null and
          not v_experimental_exceeded;
        v_negotiate_eligible:=not v_needs_info_required and
          not v_hard_skip_required and v_quote_ceiling is not null and
          v_quote_ceiling>0 and not v_buy_eligible;
        v_facts:=jsonb_build_object(
          'needs_info_required',v_needs_info_required,
          'hard_skip_required',v_hard_skip_required,
          'buy_eligible',v_buy_eligible,'test_eligible',v_test_eligible,
          'negotiate_eligible',v_negotiate_eligible,
          'experimental_allowed',v_experimental_allowed,'always',true,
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
        if v_action='BUY' and not v_buy_eligible then
          perform app.sp_raise_error(
            'PPL_POLICY_INACTIVE','BUY 규칙이 고정 안전 조건과 충돌합니다.',null);
        end if;
        if v_action='TEST' and not v_test_eligible then
          perform app.sp_raise_error(
            'PPL_POLICY_INACTIVE','TEST 규칙이 고정 안전 조건과 충돌합니다.',null);
        end if;
        if v_action='NEGOTIATE' and not v_negotiate_eligible then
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
  perform app.ppl_reference_snapshot_lock();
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

-- Task 3 preserves the inherited cursor error at the shared redaction boundary.
create or replace function app.sp_rethrow_or_redact(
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
    'PPL_NOT_FOUND','PPL_INVALID_CURSOR','PPL_INTERNAL'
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

-- Task 3 stable RPC-only projections. These reads never consult mutable P&L
-- views; all recommendation and evidence facts come from the immutable
-- selling-package revisions, sealed batches, evaluations, and evidence rows.

create function biz.get_selling_package_capabilities() returns jsonb
language plpgsql stable security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare actor uuid; member app.members%rowtype;
        active decision.policy_pair_activation_events%rowtype;
        member_state text; readable boolean:=false; mutable boolean:=false;
begin
  actor:=auth.uid();
  select * into member from app.members where user_id=actor;
  if not found then member_state:='nonmember';
  elsif not member.active then member_state:='revoked';
  else
    member_state:=member.role;
    readable:=true;
    mutable:=member.role='owner';
  end if;
  if readable then select * into active from decision._active_ppl_policy(); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'contract_id','selling-package-api-v1',
    'feature_status',case when active.id is null then 'policy_inactive' else 'active' end,
    'member_state',member_state,'can_read',readable,'can_mutate',mutable,
    'ppl_contract_id','ppl-offer-api-v1',
    'active_formula_version_id',case when readable then active.formula_version_id else null end,
    'active_risk_policy_id',case when readable then active.risk_policy_id else null end,
    'active_policy_activation_id',case when readable then active.id else null end,
    'owner_ruling_required',active.id is null),'warnings','[]'::jsonb);
end $$;

create function biz.get_selling_package_command_result(p_request jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,app,pg_catalog,pg_temp as $$
declare v_actor uuid; op text; rid uuid; stored jsonb;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','operation','request_id'],'');
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.sp_raise_error(
      'PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  if jsonb_typeof(p_request->'operation') is distinct from 'string' then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','작업 코드 문자열이 필요합니다.','/operation');
  end if;
  op:=p_request->>'operation';
  if op not in (
    'create_selling_case','revise_selling_case','record_hs_offer_revision',
    'record_selling_package_candidate_links',
    'record_selling_package_manual_scenarios',
    'seal_selling_package_evaluation','record_selling_package_owner_decision'
  ) then
    perform app.sp_raise_error(
      'PPL_INVALID_ENUM','작업 코드가 올바르지 않습니다.','/operation');
  end if;
  if jsonb_typeof(p_request->'request_id') is distinct from 'string' or
     (p_request->>'request_id')!~
       '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','소문자 UUID가 필요합니다.','/request_id');
  end if;
  v_actor:=auth.uid(); rid:=(p_request->>'request_id')::uuid;
  perform pg_advisory_xact_lock(
    hashtextextended(v_actor::text||':'||op||':'||rid::text,0));
  select jsonb_set(success_envelope,'{replayed}','true'::jsonb,false)
    into stored from app.command_receipts
   where actor=v_actor and operation=op and request_id=rid;
  return jsonb_build_object('schema_version',1,'data',
    case when stored is null then
      jsonb_build_object('state','confirmed_absent','response',null)
    else jsonb_build_object('state','applied','response',stored) end,
    'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.list_selling_products(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; query_value text; items jsonb;
        next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','query','limit','after'],'');
  query_value:=app.ppl_nullable_text(p_request,'query','',null,100);
  if query_value is not null and char_length(query_value)<1 then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','검색어가 올바르지 않습니다.','/query');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'list_selling_products',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  with candidates as (
    select p.created_at sort_at,p.id sort_id,jsonb_build_object(
      'product_id',p.id,'name_ko',p.name_ko,
      'created_at',decision._ppl_utc(p.created_at)) item
      from biz.products p
     where p.created_at<=snap
       and (query_value is null or lower(p.name_ko) like '%'||lower(query_value)||'%')
       and (last_at is null or (p.created_at,p.id)<(last_at,last_id))
     order by p.created_at desc,p.id desc limit lim+1
  ), numbered as (
    select *,row_number() over(order by sort_at desc,sort_id desc) rn
      from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'list_selling_products',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'snapshot_at',page->>'snapshot_at','items',items,
    'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.list_selling_case_cards(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; product_filter bigint; query_value text;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(
    p_request,array['schema_version','product_id','query','limit','after'],'');
  product_filter:=app.ppl_int64(p_request,'product_id','',true);
  query_value:=app.ppl_nullable_text(p_request,'query','',null,100);
  if query_value is not null and char_length(query_value)<1 then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','검색어가 올바르지 않습니다.','/query');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'list_selling_case_cards',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  with heads as (
    select r.* from biz.selling_case_revisions r
     where r.created_at<=snap and not exists(
       select 1 from biz.selling_case_revisions s
        where s.supersedes_id=r.id and s.created_at<=snap)
  ), candidates as (
    select h.created_at sort_at,h.id sort_id,jsonb_build_object(
      'selling_case_id',c.id,'selling_case_revision_id',h.id,
      'case_key',c.case_key,'product_id',c.product_id,
      'product_name_ko',p.name_ko,'title',h.title,
      'sale_price',decision._ppl_decimal(h.sale_price),
      'unit_or_set_cost',decision._ppl_decimal(h.unit_or_set_cost),
      'available_units',h.available_units,
      'promotion_description',h.promotion_description,
      'other_constraints',h.other_constraints,
      'decision_deadline',case when h.decision_deadline is null then null
        else decision._ppl_utc(h.decision_deadline) end,
      'source_ref',h.source_ref,'confirmation_reason',h.confirmation_reason,
      'revision_reason',h.revision_reason,
      'latest_link_set_id',links.id,'latest_scenario_set_id',scenarios.id,
      'latest_evaluation_batch_id',batch.id,
      'created_at',decision._ppl_utc(h.created_at)) item
      from heads h join biz.selling_cases c on c.id=h.selling_case_id
      join biz.products p on p.id=c.product_id
      left join lateral(
        select s.id from biz.selling_package_link_sets s
         where s.selling_case_revision_id=h.id and s.created_at<=snap
           and not exists(select 1 from biz.selling_package_link_sets x
                           where x.supersedes_id=s.id and x.created_at<=snap)
         order by s.created_at desc,s.id desc limit 1
      ) links on true
      left join lateral(
        select s.id from decision.selling_package_scenario_sets s
         where s.selling_case_revision_id=h.id and s.created_at<=snap
           and not exists(select 1 from decision.selling_package_scenario_sets x
                           where x.supersedes_id=s.id and x.created_at<=snap)
         order by s.created_at desc,s.id desc limit 1
      ) scenarios on true
      left join lateral(
        select b.id from decision.selling_package_evaluation_batches b
         where b.selling_case_revision_id=h.id and b.created_at<=snap
         order by b.created_at desc,b.id desc limit 1
      ) batch on true
     where (product_filter is null or c.product_id=product_filter)
       and (query_value is null or lower(h.title) like '%'||lower(query_value)||'%')
       and (last_at is null or (h.created_at,h.id)<(last_at,last_id))
     order by h.created_at desc,h.id desc limit lim+1
  ), numbered as (
    select *,row_number() over(order by sort_at desc,sort_id desc) rn
      from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'list_selling_case_cards',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'snapshot_at',page->>'snapshot_at','items',items,
    'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.list_hs_offer_cards(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; case_revision bigint; state_filter text;
        case_id bigint; items jsonb; next_cursor text; n integer;
        boundary_at timestamptz; boundary_id bigint;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','selling_case_revision_id','state','limit','after'],'');
  case_revision:=app.ppl_int64(
    p_request,'selling_case_revision_id','',false);
  if p_request->'state'<>'null'::jsonb then
    if jsonb_typeof(p_request->'state') is distinct from 'string' then
      perform app.sp_raise_error(
        'PPL_INVALID_TYPE','제안 상태가 올바르지 않습니다.','/state');
    end if;
    state_filter:=p_request->>'state';
    if state_filter not in ('draft','confirmed','withdrawn','expired') then
      perform app.sp_raise_error(
        'PPL_INVALID_ENUM','제안 상태가 올바르지 않습니다.','/state');
    end if;
  end if;
  select selling_case_id into case_id from biz.selling_case_revisions
   where id=case_revision;
  if not found then perform app.sp_raise_error(
    'PPL_NOT_FOUND','판매 판단 개정을 찾을 수 없습니다.',
    '/selling_case_revision_id'); end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'list_hs_offer_cards',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  with heads as (
    select r.* from biz.hs_offer_revisions r
     where r.selling_case_revision_id=case_revision and r.created_at<=snap
       and not exists(select 1 from biz.hs_offer_revisions s
                       where s.supersedes_id=r.id and s.created_at<=snap)
  ), candidates as (
    select h.created_at sort_at,h.id sort_id,jsonb_build_object(
      'hs_offer_id',o.id,'hs_offer_revision_id',h.id,
      'selling_case_id',o.selling_case_id,'offer_key',o.offer_key,
      'channel_id',h.channel_id,
      'proposed_start',decision._ppl_utc(h.proposed_start),
      'proposed_end',decision._ppl_utc(h.proposed_end),
      'quote_expiry',case when h.quote_expiry is null then null
                          else h.quote_expiry::text end,
      'commission_model',h.commission_model,
      'commission_rate',decision._ppl_decimal(h.commission_rate),
      'fixed_fee',decision._ppl_decimal(h.fixed_fee),
      'per_settled_unit_fee',decision._ppl_decimal(h.per_settled_unit_fee),
      'settlement_days',h.settlement_days,'returns_terms',h.returns_terms,
      'cancellation_terms',h.cancellation_terms,'make_good_terms',h.make_good_terms,
      'inventory_terms',h.inventory_terms,'exclusivity_terms',h.exclusivity_terms,
      'other_terms',h.other_terms,'state',h.state,
      'source_document_sha256',h.source_document_sha256,
      'source_ref',h.source_ref,'confirmation_reason',h.confirmation_reason,
      'revision_reason',h.revision_reason,
      'created_at',decision._ppl_utc(h.created_at)) item
      from heads h join biz.hs_offers o on o.id=h.hs_offer_id
     where (state_filter is null or h.state=state_filter)
       and (last_at is null or (h.created_at,h.id)<(last_at,last_id))
     order by h.created_at desc,h.id desc limit lim+1
  ), numbered as (
    select *,row_number() over(order by sort_at desc,sort_id desc) rn
      from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'list_hs_offer_cards',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'selling_case_id',case_id,'selling_case_revision_id',case_revision,
    'snapshot_at',page->>'snapshot_at','items',items,
    'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.get_selling_package_scenario_requirements(p_request jsonb)
returns jsonb language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; case_revision bigint; items jsonb;
        next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; active decision.policy_pair_activation_events%rowtype;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','selling_case_revision_id','limit','after'],'');
  case_revision:=app.ppl_int64(
    p_request,'selling_case_revision_id','',false);
  if not exists(select 1 from biz.selling_case_revisions where id=case_revision) then
    perform app.sp_raise_error(
      'PPL_NOT_FOUND','판매 판단 개정을 찾을 수 없습니다.',
      '/selling_case_revision_id');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(
    p_request,'get_selling_package_scenario_requirements',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  select * into active from decision.approved_policy_activation_as_of(snap);
  if active.id is null then
    return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
      'feature_status','policy_inactive','formula_version_id',null,
      'risk_policy_id',null,'policy_activation_id',null,
      'snapshot_at',page->>'snapshot_at','items','[]'::jsonb,
      'next_cursor',null),'warnings','[]'::jsonb);
  end if;
  with current_hs as (
    select h.* from biz.hs_offer_revisions h
     where h.selling_case_revision_id=case_revision and h.state='confirmed'
       and h.created_at<=snap and not exists(
         select 1 from biz.hs_offer_revisions n
          where n.supersedes_id=h.id and n.created_at<=snap)
  ), current_link_set as (
    select s.id from biz.selling_package_link_sets s
     where s.selling_case_revision_id=case_revision and s.created_at<=snap
       and not exists(select 1 from biz.selling_package_link_sets n
                       where n.supersedes_id=s.id and n.created_at<=snap)
     order by s.created_at desc,s.id desc limit 1
  ), tuples as (
    select h.id hs_id,null::bigint ppl_id,'no_ppl'::text ppl_mode,
           h.created_at sort_at,h.id*2 sort_id,h.commission_model
      from current_hs h
    union all
    select h.id,l.ppl_offer_revision_id,'ppl'::text,h.created_at,
           h.id*2+1+l.id,h.commission_model
      from current_hs h join current_link_set s on true
      join biz.selling_package_candidate_links l
        on l.link_set_id=s.id and l.hs_offer_revision_id=h.id
      join biz.ppl_offer_revisions p on p.id=l.ppl_offer_revision_id
     where p.state='confirmed' and p.created_at<=snap
       and not exists(select 1 from biz.ppl_offer_revisions n
                       where n.supersedes_id=p.id and n.created_at<=snap)
  ), candidates as (
    select t.sort_at,t.sort_id,jsonb_build_object(
      'candidate_ref','hs_'||t.hs_id::text||case when t.ppl_id is null
        then '_no_ppl' else '_ppl_'||t.ppl_id::text end,
      'hs_offer_revision_id',t.hs_id,'ppl_offer_revision_id',t.ppl_id,
      'ppl_mode',t.ppl_mode,'rules',jsonb_build_array(jsonb_build_object(
        'formula_rule_id',rule.id,'metric_code',rule.metric_code,
        'unit_code',rule.unit_code,'input_allowed',rule.id is not null,
        'blocked_reason_code',case when rule.id is null
          then 'hs_commission_unmapped' else null end))) item
      from tuples t left join lateral(
        select r.id,r.metric_code,r.unit_code
          from decision.formula_commission_rules r
         where r.formula_version_id=active.formula_version_id
           and r.commission_model=t.commission_model
         order by r.id limit 1
      ) rule on true
     where last_at is null or (t.sort_at,t.sort_id)<(last_at,last_id)
     order by t.sort_at desc,t.sort_id desc limit lim+1
  ), numbered as (
    select *,row_number() over(order by sort_at desc,sort_id desc) rn
      from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_selling_package_scenario_requirements',filters,snap,
    boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'feature_status','active','formula_version_id',active.formula_version_id,
    'risk_policy_id',active.risk_policy_id,'policy_activation_id',active.id,
    'snapshot_at',page->>'snapshot_at','items',items,
    'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.get_selling_package_recommendation(p_request jsonb)
returns jsonb language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; batch_id bigint;
        batch decision.selling_package_evaluation_batches%rowtype;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; winner_value jsonb; stale_value boolean;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','evaluation_batch_id','limit','after'],'');
  batch_id:=app.ppl_int64(p_request,'evaluation_batch_id','',false);
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(
    p_request,'get_selling_package_recommendation',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  select * into batch from decision.selling_package_evaluation_batches
   where id=batch_id and created_at<=snap;
  if not found then perform app.sp_raise_error(
    'PPL_NOT_FOUND','패키지 평가 묶음을 찾을 수 없습니다.',
    '/evaluation_batch_id'); end if;
  stale_value:=
    not exists(select 1 from biz.selling_case_revisions r
      where r.id=batch.selling_case_revision_id and not exists(
        select 1 from biz.selling_case_revisions n
         where n.supersedes_id=r.id and n.created_at<=snap))
    or not exists(select 1 from decision.selling_package_scenario_sets s
      where s.id=batch.scenario_set_id and not exists(
        select 1 from decision.selling_package_scenario_sets n
         where n.supersedes_id=s.id and n.created_at<=snap))
    or not exists(select 1 from decision.approved_policy_activation_as_of(snap) a
      where a.id=batch.policy_activation_id
        and a.formula_version_id=batch.formula_version_id
        and a.risk_policy_id=batch.risk_policy_id);
  select jsonb_build_object(
    'package_evaluation_id',e.id,'rank',e.rank,
    'hs_offer_revision_id',e.hs_offer_revision_id,
    'ppl_offer_revision_id',e.ppl_offer_revision_id,'ppl_mode',e.ppl_mode,
    'manual_policy_action',e.manual_policy_action)
    into winner_value from decision.selling_package_evaluations e
   where e.id=batch.winner_package_evaluation_id
     and e.evaluation_batch_id=batch.id;
  with candidates as (
    select e.created_at sort_at,e.id sort_id,e.rank,jsonb_build_object(
      'package_evaluation_id',e.id,'rank',e.rank,
      'hs_offer_revision_id',e.hs_offer_revision_id,
      'ppl_offer_revision_id',e.ppl_offer_revision_id,'ppl_mode',e.ppl_mode,
      'hs_channel_id',e.hs_channel_id,'hs_start',decision._ppl_utc(e.hs_start),
      'hs_end',decision._ppl_utc(e.hs_end),'ppl_channel_id',e.ppl_channel_id,
      'ppl_program_id',e.ppl_program_id,
      'ppl_start',case when e.ppl_start is null then null
        else decision._ppl_utc(e.ppl_start) end,
      'ppl_end',case when e.ppl_end is null then null
        else decision._ppl_utc(e.ppl_end) end,
      'ppl_timing_hours',decision._ppl_decimal(e.ppl_timing_hours),
      'hs_commission_amount',decision._ppl_decimal(e.hs_commission_amount),
      'hs_fixed_fee',decision._ppl_decimal(e.hs_fixed_fee),
      'ppl_all_in_cost',decision._ppl_decimal(e.ppl_all_in_cost),
      'total_committed_cost',decision._ppl_decimal(e.total_committed_cost),
      'downside_contribution',decision._ppl_decimal(e.downside_contribution),
      'base_contribution',decision._ppl_decimal(e.base_contribution),
      'upside_contribution',decision._ppl_decimal(e.upside_contribution),
      'downside_profit',decision._ppl_decimal(e.downside_profit),
      'base_profit',decision._ppl_decimal(e.base_profit),
      'upside_profit',decision._ppl_decimal(e.upside_profit),
      'required_contribution_to_break_even',
        decision._ppl_decimal(e.required_contribution_to_break_even),
      'scenario_based_quote_ceiling',
        decision._ppl_decimal(e.scenario_based_quote_ceiling),
      'manual_policy_action',e.manual_policy_action,
      'reason_codes',to_jsonb(e.reason_codes),'missing_fields',e.missing_fields,
      'evidence_grade',e.evidence_grade,'tie_break',jsonb_build_object(
        'action_precedence',(e.tie_break->>'action_precedence')::integer,
        'base_profit',decision._ppl_decimal(e.base_profit),
        'downside_profit',decision._ppl_decimal(e.downside_profit),
        'total_committed_cost',decision._ppl_decimal(e.total_committed_cost),
        'hs_start',decision._ppl_utc(e.hs_start),
        'hs_offer_revision_id',e.hs_offer_revision_id,
        'ppl_offer_revision_id_or_zero',coalesce(e.ppl_offer_revision_id,0))) item
      from decision.selling_package_evaluations e
     where e.evaluation_batch_id=batch_id and e.created_at<=snap
       and (last_at is null or (e.created_at,e.id)>(last_at,last_id))
     order by e.rank asc limit lim+1
  ), numbered as (
    select *,row_number() over(order by rank asc) rn from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_selling_package_recommendation',filters,snap,
    boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'evaluation_batch_id',batch.id,'selling_case_id',batch.selling_case_id,
    'selling_case_revision_id',batch.selling_case_revision_id,
    'formula_version_id',batch.formula_version_id,
    'risk_policy_id',batch.risk_policy_id,
    'policy_activation_id',batch.policy_activation_id,
    'decision_cutoff_at',decision._ppl_utc(batch.cutoff_at),
    'snapshot_at',page->>'snapshot_at','snapshot_sha256',batch.snapshot_sha256,
    'snapshot_hash_contract',batch.snapshot_format,'stale',stale_value,
    'winner',winner_value,'items',items,'next_cursor',next_cursor),
    'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.get_selling_package_evidence(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; batch_id bigint; eval_id bigint;
        section_value text; items jsonb; next_cursor text; n integer;
        boundary_at timestamptz; boundary_id bigint;
        es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','evaluation_batch_id','package_evaluation_id',
    'section','limit','after'],'');
  batch_id:=app.ppl_int64(p_request,'evaluation_batch_id','',false);
  eval_id:=app.ppl_int64(p_request,'package_evaluation_id','',true);
  if jsonb_typeof(p_request->'section') is distinct from 'string' then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','증거 섹션이 올바르지 않습니다.','/section');
  end if;
  section_value:=p_request->>'section';
  if section_value not in (
    'input_bindings','hs_terms','ppl_terms','constraints','scenarios',
    'historical_shadow','calculation','ranking'
  ) then perform app.sp_raise_error(
    'PPL_INVALID_ENUM','증거 섹션이 올바르지 않습니다.','/section'); end if;
  if not exists(select 1 from decision.selling_package_evaluation_batches
                 where id=batch_id) then perform app.sp_raise_error(
    'PPL_NOT_FOUND','패키지 평가 묶음을 찾을 수 없습니다.',
    '/evaluation_batch_id'); end if;
  if eval_id is not null and not exists(
    select 1 from decision.selling_package_evaluations
     where id=eval_id and evaluation_batch_id=batch_id
  ) then perform app.sp_raise_error(
    'PPL_SCOPE_MISMATCH','패키지 증거 범위가 평가와 다릅니다.',
    '/package_evaluation_id'); end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(
    p_request,'get_selling_package_evidence',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  with source_items as (
    select s.id evidence_item_id,s.created_at,
      s.evidence_kind fact_key,null::text display_value,
      case s.evidence_kind when 'hs_offer' then 'hs_offer'
        when 'ppl_offer' then 'ppl_offer' else 'scenario' end entity_kind,
      case s.evidence_kind when 'hs_offer' then e.hs_offer_revision_id
        when 'ppl_offer' then e.ppl_offer_revision_id
        else e.scenario_baseline_id end entity_id,
      case s.evidence_kind when 'hs_offer' then e.hs_offer_revision_id
        when 'ppl_offer' then e.ppl_offer_revision_id
        else e.scenario_baseline_id end revision_id,
      s.source_ref,null::bigint evidence_id,'included'::text disposition,
      null::text reason_code,b.cutoff_at,e.evidence_grade
      from decision.selling_package_evaluation_evidence s
      join decision.selling_package_evaluations e
        on e.id=s.package_evaluation_id
      join decision.selling_package_evaluation_batches b
        on b.id=e.evaluation_batch_id
     where e.evaluation_batch_id=batch_id
       and (eval_id is null or e.id=eval_id)
       and ((section_value='hs_terms' and s.evidence_kind='hs_offer') or
            (section_value='ppl_terms' and s.evidence_kind='ppl_offer') or
            (section_value='scenarios' and s.evidence_kind='scenario_baseline'))
  ), derived_items as (
    select e.id*1000+v.slot evidence_item_id,e.created_at,
      v.fact_key,v.display_value,v.entity_kind,e.id entity_id,
      v.revision_id,null::text source_ref,null::bigint evidence_id,
      'included'::text disposition,null::text reason_code,b.cutoff_at,
      e.evidence_grade
      from decision.selling_package_evaluations e
      join decision.selling_package_evaluation_batches b
        on b.id=e.evaluation_batch_id
      cross join lateral(values
        (1,'snapshot_sha256',b.snapshot_sha256,'calculation',b.id),
        (2,'calculation',e.manual_policy_action,'calculation',e.id),
        (3,'rank',e.rank::text,'ranking',e.id)
      ) v(slot,fact_key,display_value,entity_kind,revision_id)
     where e.evaluation_batch_id=batch_id
       and (eval_id is null or e.id=eval_id)
       and ((section_value='input_bindings' and v.slot=1) or
            (section_value='calculation' and v.slot=2) or
            (section_value='ranking' and v.slot=3))
  ), reason_items as (
    select e.id*1000+100+r.ordinality evidence_item_id,e.created_at,
      'reason.'||r.code fact_key,r.code display_value,'calculation' entity_kind,
      e.id entity_id,e.id revision_id,null::text source_ref,
      null::bigint evidence_id,
      case when r.code='calculation_available' then 'included'
           else 'excluded' end disposition,
      case when r.code='calculation_available' then null else r.code end reason_code,
      b.cutoff_at,e.evidence_grade
      from decision.selling_package_evaluations e
      join decision.selling_package_evaluation_batches b
        on b.id=e.evaluation_batch_id
      cross join lateral unnest(e.reason_codes) with ordinality r(code,ordinality)
     where section_value='constraints' and e.evaluation_batch_id=batch_id
       and (eval_id is null or e.id=eval_id)
  ), missing_items as (
    select e.id*1000+200+m.ordinality evidence_item_id,e.created_at,
      'missing.'||(m.item->>'code') fact_key,null::text display_value,
      'calculation' entity_kind,
      coalesce((m.item->>'scope_id')::bigint,e.id) entity_id,e.id revision_id,
      null::text source_ref,null::bigint evidence_id,'excluded' disposition,
      m.item->>'code' reason_code,b.cutoff_at,e.evidence_grade
      from decision.selling_package_evaluations e
      join decision.selling_package_evaluation_batches b
        on b.id=e.evaluation_batch_id
      cross join lateral jsonb_array_elements(e.missing_fields)
        with ordinality m(item,ordinality)
     where section_value='constraints' and e.evaluation_batch_id=batch_id
       and (eval_id is null or e.id=eval_id)
  ), all_items as (
    select * from source_items union all select * from derived_items
    union all select * from reason_items union all select * from missing_items
  ), candidates as (
    select created_at sort_at,evidence_item_id sort_id,jsonb_build_object(
      'evidence_item_id',evidence_item_id,'fact_key',fact_key,
      'display_value',display_value,'entity_kind',entity_kind,
      'entity_id',entity_id,'revision_id',revision_id,'source_ref',source_ref,
      'evidence_id',evidence_id,'disposition',disposition,
      'reason_code',reason_code,'cutoff_at',decision._ppl_utc(cutoff_at),
      'evidence_grade',evidence_grade) item
      from all_items where created_at<=snap
       and (last_at is null or (created_at,evidence_item_id)<(last_at,last_id))
     order by created_at desc,evidence_item_id desc limit lim+1
  ), numbered as (
    select *,row_number() over(order by sort_at desc,sort_id desc) rn
      from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_selling_package_evidence',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'evaluation_batch_id',batch_id,'package_evaluation_id',eval_id,
    'section',section_value,'snapshot_at',page->>'snapshot_at',
    'items',items,'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

create function biz.get_selling_package_revision_history(p_request jsonb)
returns jsonb language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; case_id bigint; kind_value text;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; es text; em text; ed text; eh text; ens text; ec text;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','selling_case_id','kind','limit','after'],'');
  case_id:=app.ppl_int64(p_request,'selling_case_id','',false);
  if not exists(select 1 from biz.selling_cases where id=case_id) then
    perform app.sp_raise_error(
      'PPL_NOT_FOUND','판매 판단을 찾을 수 없습니다.','/selling_case_id');
  end if;
  if jsonb_typeof(p_request->'kind') is distinct from 'string' then
    perform app.sp_raise_error(
      'PPL_INVALID_TYPE','이력 종류가 올바르지 않습니다.','/kind');
  end if;
  kind_value:=p_request->>'kind';
  if kind_value not in (
    'selling_case','hs_offer','candidate_links','scenario','evaluation',
    'owner_decision'
  ) then perform app.sp_raise_error(
    'PPL_INVALID_ENUM','이력 종류가 올바르지 않습니다.','/kind'); end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(
    p_request,'get_selling_package_revision_history',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz;
  last_id:=(page->>'last_id')::bigint;
  with all_rows as (
    select r.id history_item_id,r.created_at,'selling_case'::text kind,
      r.selling_case_id entity_id,r.id revision_id,
      r.supersedes_id supersedes_revision_id,null::text state,
      r.revision_reason reason,r.created_by actor_id
      from biz.selling_case_revisions r
     where kind_value='selling_case' and r.selling_case_id=case_id
    union all
    select r.id,r.created_at,'hs_offer',o.id,r.id,r.supersedes_id,r.state,
      r.revision_reason,r.created_by
      from biz.hs_offer_revisions r join biz.hs_offers o on o.id=r.hs_offer_id
     where kind_value='hs_offer' and o.selling_case_id=case_id
    union all
    select s.id,s.created_at,'candidate_links',s.id,s.id,s.supersedes_id,
      'confirmed',s.confirmation_reason,s.created_by
      from biz.selling_package_link_sets s
      join biz.selling_case_revisions r on r.id=s.selling_case_revision_id
     where kind_value='candidate_links' and r.selling_case_id=case_id
    union all
    select s.id,s.created_at,'scenario',s.id,s.id,s.supersedes_id,
      'confirmed',s.confirmation_reason,s.created_by
      from decision.selling_package_scenario_sets s
      join biz.selling_case_revisions r on r.id=s.selling_case_revision_id
     where kind_value='scenario' and r.selling_case_id=case_id
    union all
    select b.id,b.created_at,'evaluation',b.id,null::bigint,null::bigint,
      case when exists(select 1 from biz.selling_case_revisions r
        where r.id=b.selling_case_revision_id and not exists(
          select 1 from biz.selling_case_revisions n
           where n.supersedes_id=r.id and n.created_at<=snap))
        then 'sealed' else 'stale' end,
      'sealed evaluation',b.created_by
      from decision.selling_package_evaluation_batches b
     where kind_value='evaluation' and b.selling_case_id=case_id
    union all
    select d.id,d.decided_at,'owner_decision',d.id,null::bigint,null::bigint,
      d.owner_action,d.reason,d.decided_by
      from biz.selling_package_owner_decisions d
     where kind_value='owner_decision' and d.selling_case_id=case_id
  ), candidates as (
    select created_at sort_at,history_item_id sort_id,jsonb_build_object(
      'history_item_id',history_item_id,'kind',kind,'entity_id',entity_id,
      'revision_id',revision_id,
      'supersedes_revision_id',supersedes_revision_id,'state',state,
      'reason',reason,'actor_id',actor_id::text,
      'recorded_at',decision._ppl_utc(created_at)) item
      from all_rows where created_at<=snap
       and (last_at is null or (created_at,history_item_id)<(last_at,last_id))
     order by created_at desc,history_item_id desc limit lim+1
  ), numbered as (
    select *,row_number() over(order by sort_at desc,sort_id desc) rn
      from candidates
  )
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),
         max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_selling_package_revision_history',filters,snap,
    boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'selling_case_id',case_id,'kind',kind_value,
    'snapshot_at',page->>'snapshot_at','items',items,
    'next_cursor',next_cursor),'warnings','[]'::jsonb);
exception when others then
  get stacked diagnostics es=RETURNED_SQLSTATE,em=MESSAGE_TEXT,
    ed=PG_EXCEPTION_DETAIL,eh=PG_EXCEPTION_HINT,ens=SCHEMA_NAME,
    ec=CONSTRAINT_NAME;
  perform app.sp_rethrow_or_redact(es,em,ed,eh,ens,ec);
end $$;

revoke all on function
  biz.get_selling_package_capabilities(),
  biz.get_selling_package_command_result(jsonb),
  biz.list_selling_products(jsonb),biz.list_selling_case_cards(jsonb),
  biz.list_hs_offer_cards(jsonb),
  biz.get_selling_package_scenario_requirements(jsonb),
  biz.get_selling_package_recommendation(jsonb),
  biz.get_selling_package_evidence(jsonb),
  biz.get_selling_package_revision_history(jsonb)
  from public,anon,authenticated;
grant execute on function
  biz.get_selling_package_capabilities(),
  biz.get_selling_package_command_result(jsonb),
  biz.list_selling_products(jsonb),biz.list_selling_case_cards(jsonb),
  biz.list_hs_offer_cards(jsonb),
  biz.get_selling_package_scenario_requirements(jsonb),
  biz.get_selling_package_recommendation(jsonb),
  biz.get_selling_package_evidence(jsonb),
  biz.get_selling_package_revision_history(jsonb)
  to authenticated;
