do $$
declare helper regprocedure:=to_regprocedure(
  'app.ppl_rethrow_or_redact(text,text,text,text,text,text)');
        snapshot_lock regprocedure:=to_regprocedure(
  'app.ppl_reference_snapshot_lock()');
        created_stamp regprocedure:=to_regprocedure(
  'app.ppl_reference_created_at()');
begin
  if helper is null or
     has_function_privilege('authenticated',helper::oid,'EXECUTE') or
     has_function_privilege('anon',helper::oid,'EXECUTE') then
    raise exception 'Task-2 private PPL error boundary is absent or exposed';
  end if;
  if snapshot_lock is null or created_stamp is null or
     not exists(
       select 1 from pg_proc p where p.oid=snapshot_lock::oid
        and p.provolatile='v' and p.prosecdef
        and p.prorettype::regtype::text='void'
        and p.proconfig=array['search_path=pg_catalog, pg_temp']) or
     not exists(
       select 1 from pg_proc p where p.oid=created_stamp::oid
        and p.provolatile='v' and p.prosecdef
        and p.prorettype::regtype::text='timestamp with time zone'
        and p.proconfig=array['search_path=app, pg_catalog, pg_temp']) or
     has_function_privilege('authenticated',snapshot_lock::oid,'EXECUTE') or
     has_function_privilege('anon',snapshot_lock::oid,'EXECUTE') or
     has_function_privilege('authenticated',created_stamp::oid,'EXECUTE') or
     has_function_privilege('anon',created_stamp::oid,'EXECUTE') then
    raise exception 'Task-2 reference snapshot helpers are absent, mutable in contract, or exposed';
  end if;
end $$;

create schema decision;
revoke all on schema decision from public,anon,authenticated;

create table decision.formula_versions (
  id bigint generated always as identity primary key,
  version_label text not null unique,
  formula_doc_sha256 text not null,
  rule_set_sha256 text not null,
  target_metric_code text not null,
  scenario_input_net_of_returns boolean not null,
  package_allocation_mode text not null,
  timing_basis text not null,
  scenario_mode text not null,
  counterfactual_method text not null,
  scenario_input_scale smallint not null,
  owner_ruling_ref text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint formula_label_check check(version_label~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint formula_doc_hash_check check(formula_doc_sha256~'^[0-9a-f]{64}$'),
  constraint formula_rule_set_hash_check check(rule_set_sha256~'^[0-9a-f]{64}$'),
  constraint formula_metadata_text_check check(
    target_metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    package_allocation_mode~'^[a-z][a-z0-9_-]{0,63}$' and
    timing_basis~'^[a-z][a-z0-9_-]{0,63}$' and
    owner_ruling_ref=btrim(owner_ruling_ref) and
    char_length(owner_ruling_ref) between 1 and 500),
  constraint formula_scenario_mode_check check(
    scenario_mode in ('target_lines','direct_campaign_contribution')),
  constraint formula_counterfactual_method_check check(
    counterfactual_method in ('owner_manual_without_ppl','matched_internal',
      'pre_post_window','other_owner_approved')),
  constraint formula_scenario_input_scale_check check(
    scenario_input_scale between 0 and 12)
);

create table decision.formula_commission_rules (
  id bigint generated always as identity primary key,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  rule_key text not null,
  commission_model text,
  formula_kind text not null,
  metric_code text not null,
  unit_code text not null,
  rate numeric(30,12),
  contribution_per_unit numeric(30,12),
  scale smallint not null,
  rounding_mode text not null,
  rounding_point text not null,
  final_money_scale smallint not null,
  threshold_basis text not null,
  break_even_unit_rounding text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint formula_rule_key_check check(rule_key~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint formula_rule_unique unique(formula_version_id,rule_key),
  constraint formula_rule_model_unique unique(formula_version_id,commission_model),
  constraint formula_rule_text_check check(
    (commission_model is null or commission_model in
      ('정률','반특','완특','직매입','반반특','정액')) and
    metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    unit_code~'^[a-z][a-z0-9_-]{0,31}$'),
  constraint formula_kind_check check(formula_kind in
    ('linear_rate','per_settled_unit','direct_campaign_contribution')),
  constraint formula_parameter_check check(
    (formula_kind='linear_rate' and rate is not null and contribution_per_unit is null) or
    (formula_kind='per_settled_unit' and rate is null and contribution_per_unit is not null) or
    (formula_kind='direct_campaign_contribution' and rate is null and contribution_per_unit is null)),
  constraint formula_scale_check check(scale between 0 and 12),
  constraint formula_rounding_mode_check check(rounding_mode in ('half_up','half_even','truncate')),
  constraint formula_rounding_point_check check(rounding_point in ('per_line','final_only')),
  constraint formula_money_scale_check check(final_money_scale=0),
  constraint formula_threshold_check check(threshold_basis in ('pre_round','post_round')),
  constraint formula_unit_rounding_check check(break_even_unit_rounding in
    ('ceil','half_up','half_even','truncate','not_applicable'))
);
create unique index formula_rule_model_mapping_unique_idx
  on decision.formula_commission_rules(
    formula_version_id,coalesce(commission_model,'__NULL__'));

create table decision.formula_approvals (
  id bigint generated always as identity primary key,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  rule_set_sha256 text not null,
  approved_by uuid not null,
  approval_reason text not null,
  approved_at timestamptz not null default app.ppl_reference_created_at(),
  constraint formula_approval_unique unique(formula_version_id,approved_by),
  constraint formula_approval_hash_check check(rule_set_sha256~'^[0-9a-f]{64}$')
);

create table decision.risk_policies (
  id bigint generated always as identity primary key,
  version_label text not null unique,
  choice_set_budget_amount numeric(18,0),
  monthly_budget_amount numeric(18,0),
  downside_limit_amount numeric(18,0),
  experimental_budget_amount numeric(18,0),
  risk_reserve_amount numeric(18,0),
  manual_buy_allowed boolean not null,
  pilot_booking_allowed boolean not null,
  business_timezone text not null,
  monthly_budget_basis text not null,
  action_truth_table jsonb not null,
  policy_sha256 text not null,
  owner_ruling_ref text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint risk_label_check check(version_label~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint risk_metadata_check check(
    business_timezone=btrim(business_timezone) and
    char_length(business_timezone) between 1 and 64 and
    owner_ruling_ref=btrim(owner_ruling_ref) and
    char_length(owner_ruling_ref) between 1 and 500 and
    jsonb_typeof(action_truth_table)='array' and
    jsonb_array_length(action_truth_table) between 1 and 50),
  constraint risk_nonnegative_check check(
    (choice_set_budget_amount is null or choice_set_budget_amount>=0) and
    (monthly_budget_amount is null or monthly_budget_amount>=0) and
    (downside_limit_amount is null or downside_limit_amount>=0) and
    (experimental_budget_amount is null or experimental_budget_amount>=0) and
    (risk_reserve_amount is null or risk_reserve_amount>=0)),
  constraint risk_month_basis_check check(monthly_budget_basis='booked_at_calendar_month'),
  constraint risk_policy_hash_check check(policy_sha256~'^[0-9a-f]{64}$')
);

create table decision.risk_action_rules (
  id bigint generated always as identity primary key,
  risk_policy_id bigint not null
    references decision.risk_policies(id) on delete restrict,
  precedence smallint not null,
  condition_code text not null,
  comparison text not null,
  threshold_source text,
  action text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint risk_action_precedence_check check(precedence between 1 and 50),
  constraint risk_action_condition_check check(condition_code in (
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
    'negotiate_eligible','experimental_allowed','always')),
  constraint risk_action_comparison_check check(comparison in
    ('lt','lte','eq','gte','gt','is_true','is_false','is_null','is_not_null')),
  constraint risk_action_threshold_check check(
    threshold_source is null or threshold_source~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint risk_action_value_check check(action in
    ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO')),
  constraint risk_action_precedence_unique unique(risk_policy_id,precedence)
);
create index risk_action_policy_condition_idx
  on decision.risk_action_rules(risk_policy_id,condition_code,id);

create table decision.risk_policy_approvals (
  id bigint generated always as identity primary key,
  risk_policy_id bigint not null references decision.risk_policies(id) on delete restrict,
  policy_sha256 text not null,
  approved_by uuid not null,
  approval_reason text not null,
  approved_at timestamptz not null default app.ppl_reference_created_at(),
  constraint risk_approval_unique unique(risk_policy_id,approved_by),
  constraint risk_approval_hash_check check(policy_sha256~'^[0-9a-f]{64}$')
);

create table decision.policy_pair_activation_events (
  id bigint generated always as identity primary key,
  supersedes_id bigint unique references decision.policy_pair_activation_events(id) on delete restrict,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  risk_policy_id bigint not null references decision.risk_policies(id) on delete restrict,
  formula_rule_set_sha256 text not null,
  risk_policy_sha256 text not null,
  activation_reason text not null,
  activated_by uuid not null,
  activated_at timestamptz not null default app.ppl_reference_created_at(),
  approval_quorum text not null default 'two_owner_v1',
  constraint policy_activation_formula_hash_check
    check(formula_rule_set_sha256~'^[0-9a-f]{64}$'),
  constraint policy_activation_risk_hash_check
    check(risk_policy_sha256~'^[0-9a-f]{64}$'),
  constraint policy_activation_quorum_check
    check(approval_quorum in ('two_owner_v1','single_owner_v1')),
  constraint policy_activation_reason_check check(
    activation_reason=btrim(activation_reason) and
    char_length(activation_reason) between 1 and 500)
);
create unique index policy_pair_one_root_idx on decision.policy_pair_activation_events((true))
where supersedes_id is null;
create unique index policy_pair_one_successor_idx
  on decision.policy_pair_activation_events(supersedes_id)
  where supersedes_id is not null;

create table decision.initial_format_rulings (
  id bigint generated always as identity primary key,
  format_status text not null,
  ruling_sha256 text not null,
  ruling_ref text not null,
  approved_by uuid not null,
  approved_at timestamptz not null default app.ppl_reference_created_at(),
  approval_quorum text not null default 'two_owner_v1',
  constraint initial_format_status_check
    check(format_status in ('manual_only','manual_csv_xlsx')),
  constraint initial_format_quorum_check
    check(approval_quorum in ('two_owner_v1','single_owner_v1')),
  constraint initial_format_hash_check
    check(ruling_sha256~'^[0-9a-f]{64}$'),
  constraint initial_format_ref_check check(
    ruling_ref=btrim(ruling_ref) and char_length(ruling_ref) between 1 and 500),
  constraint initial_format_one_vote_per_owner unique(approved_by)
);

create table decision.manual_scenario_sets (
  id bigint generated always as identity primary key,
  choice_set_revision_id bigint not null references biz.ppl_choice_set_revisions(id) on delete restrict,
  offer_revision_id bigint not null references biz.ppl_offer_revisions(id) on delete restrict,
  formula_version_id bigint not null references decision.formula_versions(id) on delete restrict,
  scenario_mode text not null,
  uncertainty_rationale text not null,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint scenario_mode_check check(scenario_mode in
    ('target_lines','direct_campaign_contribution')),
  constraint scenario_offer_formula_unique
    unique(offer_revision_id,formula_version_id),
  constraint scenario_text_check check(
    uncertainty_rationale=btrim(uncertainty_rationale) and
    char_length(uncertainty_rationale) between 1 and 1000 and
    confirmation_reason=btrim(confirmation_reason) and
    char_length(confirmation_reason) between 1 and 500)
);

create table decision.manual_scenario_baselines (
  id bigint generated always as identity primary key,
  scenario_set_id bigint not null references decision.manual_scenario_sets(id) on delete restrict,
  client_ref text not null,
  target_id bigint references biz.ppl_choice_set_targets(id) on delete restrict,
  formula_rule_id bigint references decision.formula_commission_rules(id) on delete restrict,
  counterfactual_method text not null,
  metric_code text not null,
  unit_code text not null,
  source_ref text not null,
  assumption_rationale text not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint scenario_baseline_unique unique(scenario_set_id,client_ref),
  constraint scenario_baseline_ref_check
    check(client_ref~'^[a-z][a-z0-9_-]{0,63}$'),
  constraint scenario_baseline_text_check check(
    counterfactual_method~'^[a-z][a-z0-9_-]{0,63}$' and
    metric_code~'^[a-z][a-z0-9_-]{0,63}$' and
    unit_code~'^[a-z][a-z0-9_-]{0,31}$' and
    source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500 and
    assumption_rationale=btrim(assumption_rationale) and
    char_length(assumption_rationale) between 1 and 500),
  constraint scenario_baseline_grain_check check(
    (target_id is null and formula_rule_id is null) or
    (target_id is not null and formula_rule_id is not null))
);
create unique index scenario_baseline_target_rule_unique_idx
  on decision.manual_scenario_baselines(
    scenario_set_id,target_id,formula_rule_id)
  where target_id is not null and formula_rule_id is not null;
create unique index scenario_baseline_direct_unique_idx
  on decision.manual_scenario_baselines(scenario_set_id)
  where target_id is null and formula_rule_id is null;

create table decision.manual_scenario_values (
  id bigint generated always as identity primary key,
  baseline_id bigint not null references decision.manual_scenario_baselines(id) on delete restrict,
  scenario text not null,
  value numeric(30,12) not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint scenario_value_kind_check check(scenario in ('downside','base','upside')),
  constraint scenario_value_unique unique(baseline_id,scenario)
);

do $$
declare t text;
begin
  foreach t in array array[
    'formula_versions','formula_commission_rules','formula_approvals',
    'risk_policies','risk_action_rules','risk_policy_approvals',
    'policy_pair_activation_events','initial_format_rulings',
    'manual_scenario_sets',
    'manual_scenario_baselines','manual_scenario_values'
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

revoke all on schema decision from public,anon,authenticated;

do $$
declare missing text; definition text;
begin
  select pg_get_constraintdef(c.oid,true) into definition
  from pg_constraint c
  where c.conrelid='app.command_receipts'::regclass
    and c.conname='receipt_operation_check';
  if definition is null then
    raise exception 'Task-2 command receipt operation constraint is absent';
  end if;
  select op into missing
  from unnest(array[
    'record_ppl_manual_scenarios','create_ppl_formula_version',
    'approve_ppl_formula_version','create_ppl_risk_policy',
    'approve_ppl_risk_policy','activate_ppl_policy_pair',
    'record_ppl_initial_format_ruling',
    'seal_ppl_offer_evaluation','record_ppl_owner_decision'
  ]) op
  where definition not like '%'||op||'%'
  limit 1;
  if missing is not null then
    raise exception 'Task-2 command receipt contract missing operation %',missing;
  end if;
end $$;

create function decision._formula_contract_digest(p_body jsonb) returns text
language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select encode(public.digest(convert_to(
    jsonb_set(p_body,'{rules}',coalesce((
      select jsonb_agg(rule order by rule->>'rule_key')
      from jsonb_array_elements(p_body->'rules') rule
    ),'[]'::jsonb),false)::text,'UTF8'),'sha256'),'hex')
$$;

create function decision._risk_policy_digest(p_body jsonb) returns text
language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select encode(public.digest(convert_to(
    jsonb_set(p_body,'{action_truth_table}',coalesce((
      select jsonb_agg(rule order by (rule->>'precedence')::integer)
      from jsonb_array_elements(p_body->'action_truth_table') rule
    ),'[]'::jsonb),false)::text,'UTF8'),'sha256'),'hex')
$$;

create function decision._validate_formula_body(b jsonb) returns void
language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r jsonb; n integer; seen_keys text[]:='{}'; seen_models text[]:='{}';
begin
  perform app.ppl_assert_keys(b,array[
    'version_label','formula_doc_sha256','target_metric_code',
    'scenario_input_net_of_returns','package_allocation_mode','timing_basis',
    'scenario_mode','counterfactual_method','scenario_input_scale',
    'rules','owner_ruling_ref'],'/body');
  perform app.ppl_required_text(b,'version_label','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_required_text(b,'formula_doc_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'target_metric_code','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_boolean(b,'scenario_input_net_of_returns','/body',false);
  perform app.ppl_required_text(b,'package_allocation_mode','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  perform app.ppl_required_text(b,'timing_basis','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  if jsonb_typeof(b->'scenario_mode')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','시나리오 모드는 문자열이어야 합니다.',
      '/body/scenario_mode');
  end if;
  if b->>'scenario_mode' not in
     ('target_lines','direct_campaign_contribution') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','시나리오 모드가 올바르지 않습니다.',
      '/body/scenario_mode');
  end if;
  if jsonb_typeof(b->'counterfactual_method')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','기준선 방법은 문자열이어야 합니다.',
      '/body/counterfactual_method');
  end if;
  if b->>'counterfactual_method' not in
     ('owner_manual_without_ppl','matched_internal','pre_post_window',
      'other_owner_approved') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','기준선 방법이 올바르지 않습니다.',
      '/body/counterfactual_method');
  end if;
  perform app.ppl_integer(
    b,'scenario_input_scale','/body',false,0,12);
  perform app.ppl_required_text(b,'owner_ruling_ref','/body',null,500);
  if jsonb_typeof(b->'rules')<>'array' or jsonb_array_length(b->'rules') not between 1 and 20 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','수식 규칙은 1~20개여야 합니다.','/body/rules');
  end if;
  for r in select value from jsonb_array_elements(b->'rules') loop
    perform app.ppl_assert_keys(r,array[
      'rule_key','commission_model','formula_kind','metric_code','unit_code',
      'rate','contribution_per_unit','scale','rounding_mode','rounding_point',
      'final_money_scale','threshold_basis','break_even_unit_rounding'],
      '/body/rules');
    perform app.ppl_required_text(r,'rule_key','/body/rules','^[a-z][a-z0-9_-]{0,63}$',64);
    if r->>'rule_key'=any(seen_keys) then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','수식 규칙 키가 중복됩니다.','/body/rules');
    end if;
    seen_keys:=array_append(seen_keys,r->>'rule_key');
    if r->'commission_model'<>'null'::jsonb then
      if jsonb_typeof(r->'commission_model')<>'string' then
        perform app.raise_ppl_error(
          'PPL_INVALID_TYPE','수수료 모델은 문자열 또는 null이어야 합니다.',
          '/body/rules/commission_model');
      end if;
      if r->>'commission_model' not in ('정률','반특','완특','직매입','반반특','정액') then
        perform app.raise_ppl_error('PPL_INVALID_ENUM','수수료 모델이 올바르지 않습니다.','/body/rules/commission_model');
      end if;
      if r->>'commission_model'=any(seen_models) then
        perform app.raise_ppl_error('PPL_DUPLICATE_KEY','수수료 모델 매핑이 중복됩니다.','/body/rules');
      end if;
      seen_models:=array_append(seen_models,r->>'commission_model');
    elsif '__NULL__'=any(seen_models) then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','미확정 수수료 규칙이 중복됩니다.','/body/rules');
    else seen_models:=array_append(seen_models,'__NULL__'); end if;
    if jsonb_typeof(r->'formula_kind')<>'string' or
       jsonb_typeof(r->'rounding_mode')<>'string' or
       jsonb_typeof(r->'rounding_point')<>'string' or
       jsonb_typeof(r->'threshold_basis')<>'string' or
       jsonb_typeof(r->'break_even_unit_rounding')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','수식 열거 필드는 문자열이어야 합니다.','/body/rules');
    end if;
    if r->>'formula_kind' not in
       ('linear_rate','per_settled_unit','direct_campaign_contribution') or
       r->>'rounding_mode' not in ('half_up','half_even','truncate') or
       r->>'rounding_point' not in ('per_line','final_only') or
       r->>'threshold_basis' not in ('pre_round','post_round') or
       r->>'break_even_unit_rounding' not in
         ('ceil','half_up','half_even','truncate','not_applicable') then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','수식 열거값이 올바르지 않습니다.','/body/rules');
    end if;
    if (r->>'formula_kind'='direct_campaign_contribution') <>
       (r->'commission_model'='null'::jsonb) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','직접 캠페인 규칙만 수수료 모델이 null이어야 합니다.',
        '/body/rules/commission_model');
    end if;
    perform app.ppl_required_text(r,'metric_code','/body/rules','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_required_text(r,'unit_code','/body/rules','^[a-z][a-z0-9_-]{0,31}$',32);
    perform app.ppl_integer(r,'scale','/body/rules',false,0,12);
    if app.ppl_integer(r,'final_money_scale','/body/rules',false,0,0)<>0 then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','최종 원화 스케일은 0입니다.','/body/rules/final_money_scale');
    end if;
    if r->>'formula_kind'='linear_rate' then
      perform app.ppl_decimal(r,'rate','/body/rules',false,12);
      if r->'contribution_per_unit'<>'null'::jsonb then
        perform app.raise_ppl_error('PPL_INVALID_TYPE','단위 기여값은 null이어야 합니다.','/body/rules/contribution_per_unit');
      end if;
    elsif r->>'formula_kind'='per_settled_unit' then
      perform app.ppl_decimal(r,'contribution_per_unit','/body/rules',false,12);
      if r->'rate'<>'null'::jsonb then
        perform app.raise_ppl_error('PPL_INVALID_TYPE','비율은 null이어야 합니다.','/body/rules/rate');
      end if;
    elsif r->'rate'<>'null'::jsonb or r->'contribution_per_unit'<>'null'::jsonb then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','직접 기여 규칙에는 숫자 매개변수가 없습니다.','/body/rules');
    end if;
  end loop;
  if b->>'scenario_mode'='direct_campaign_contribution' and
     (jsonb_array_length(b->'rules')<>1 or
      b->'rules'->0->>'formula_kind'<>'direct_campaign_contribution' or
      b->'rules'->0->'commission_model'<>'null'::jsonb) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '직접 캠페인 모드는 하나의 직접 기여 규칙만 허용합니다.',
      '/body/rules');
  elsif b->>'scenario_mode'='target_lines' and exists(
    select 1 from jsonb_array_elements(b->'rules') item
     where item->>'formula_kind'='direct_campaign_contribution' or
           item->'commission_model'='null'::jsonb) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '대상 행 모드는 수수료 모델별 규칙만 허용합니다.',
      '/body/rules');
  end if;
end $$;

create function biz.create_ppl_formula_version(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; v_id bigint; r jsonb;
        rule_id bigint; ids bigint[]:='{}'; digest_value text; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'create_ppl_formula_version');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then
    perform app.raise_ppl_error('PPL_STALE_HEAD','최신 ID는 null이어야 합니다.','/expected_head_id');
  end if;
  b:=p_command->'body'; perform decision._validate_formula_body(b);
  digest_value:=decision._formula_contract_digest(b);
  insert into decision.formula_versions(
    version_label,formula_doc_sha256,rule_set_sha256,target_metric_code,
    scenario_input_net_of_returns,package_allocation_mode,timing_basis,
    scenario_mode,counterfactual_method,scenario_input_scale,
    owner_ruling_ref,created_by)
  values(b->>'version_label',b->>'formula_doc_sha256',digest_value,
    b->>'target_metric_code',(b->>'scenario_input_net_of_returns')::boolean,
    b->>'package_allocation_mode',b->>'timing_basis',b->>'scenario_mode',
    b->>'counterfactual_method',(b->>'scenario_input_scale')::smallint,
    b->>'owner_ruling_ref',c.actor)
  returning id into v_id;
  for r in select value from jsonb_array_elements(b->'rules') order by value->>'rule_key' loop
    insert into decision.formula_commission_rules(
      formula_version_id,rule_key,commission_model,formula_kind,metric_code,
      unit_code,rate,contribution_per_unit,scale,rounding_mode,rounding_point,
      final_money_scale,threshold_basis,break_even_unit_rounding)
    values(v_id,r->>'rule_key',r->>'commission_model',r->>'formula_kind',
      r->>'metric_code',r->>'unit_code',case when r->'rate'='null'::jsonb then null else (r->>'rate')::numeric end,
      case when r->'contribution_per_unit'='null'::jsonb then null else (r->>'contribution_per_unit')::numeric end,
      (r->>'scale')::smallint,r->>'rounding_mode',r->>'rounding_point',
      (r->>'final_money_scale')::smallint,r->>'threshold_basis',r->>'break_even_unit_rounding')
    returning id into rule_id;
    ids:=array_append(ids,rule_id);
  end loop;
  result:=jsonb_build_object('formula_version_id',v_id,'version_label',b->>'version_label',
    'scenario_mode',b->>'scenario_mode',
    'counterfactual_method',b->>'counterfactual_method',
    'scenario_input_scale',(b->>'scenario_input_scale')::integer,
    'rule_set_sha256',digest_value,'formula_rule_ids',to_jsonb(ids));
  return app.ppl_finish_command(c,result,'[]'::jsonb);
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

create function biz.approve_ppl_formula_version(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; v_id bigint; digest_value text;
        approval_id bigint; approval_count integer; result jsonb;
        failed_constraint text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'approve_ppl_formula_version');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array['formula_version_id','rule_set_sha256','approval_reason'],'/body');
  v_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  if c.expected_head_id is distinct from v_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','수식 버전 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  digest_value:=app.ppl_required_text(b,'rule_set_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'approval_reason','/body',null,500);
  if not exists(select 1 from decision.formula_versions where id=v_id and rule_set_sha256=digest_value) then
    perform app.raise_ppl_error('PPL_DIGEST_MISMATCH','수식 다이제스트가 일치하지 않습니다.','/body/rule_set_sha256');
  end if;
  insert into decision.formula_approvals(formula_version_id,rule_set_sha256,approved_by,approval_reason)
  values(v_id,digest_value,c.actor,b->>'approval_reason') returning id into approval_id;
  select count(*) into approval_count from decision.formula_approvals a
  join app.members m on m.user_id=a.approved_by and m.active and m.role='owner'
  where a.formula_version_id=v_id and a.rule_set_sha256=digest_value;
  result:=jsonb_build_object('formula_version_id',v_id,'formula_approval_id',approval_id,
    'rule_set_sha256',digest_value,'distinct_active_owner_approval_count',approval_count);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception when unique_violation then
  get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
  if failed_constraint='formula_approval_unique' then
    perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','같은 소유자의 수식 승인은 한 번만 기록할 수 있습니다.',
      '/body/formula_version_id');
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

create function decision._validate_risk_body(b jsonb) returns void
language plpgsql security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r jsonb; expected integer:=1; v numeric;
begin
  perform app.ppl_assert_keys(b,array[
    'version_label','choice_set_budget_amount','monthly_budget_amount',
    'downside_limit_amount','experimental_budget_amount','risk_reserve_amount',
    'manual_buy_allowed','pilot_booking_allowed','business_timezone',
    'monthly_budget_basis','action_truth_table','owner_ruling_ref'],'/body');
  perform app.ppl_required_text(b,'version_label','/body','^[a-z][a-z0-9_-]{0,63}$',64);
  foreach r in array array[b->'choice_set_budget_amount',b->'monthly_budget_amount',
      b->'downside_limit_amount',b->'experimental_budget_amount',b->'risk_reserve_amount'] loop
    if r<>'null'::jsonb and (jsonb_typeof(r)<>'string' or
       (r #>> '{}')!~'^(0|[1-9][0-9]*)$' or char_length(r #>> '{}')>18) then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','예산은 음이 아닌 원화 문자열이어야 합니다.','/body');
    end if;
  end loop;
  perform app.ppl_boolean(b,'manual_buy_allowed','/body',false);
  perform app.ppl_boolean(b,'pilot_booking_allowed','/body',false);
  perform app.ppl_required_text(b,'business_timezone','/body','^[A-Za-z_]+(/[A-Za-z0-9_+\-]+)*$',64);
  if not exists(select 1 from pg_timezone_names where name=b->>'business_timezone') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','IANA 시간대가 올바르지 않습니다.','/body/business_timezone');
  end if;
  if jsonb_typeof(b->'monthly_budget_basis')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','월 예산 기준은 문자열이어야 합니다.',
      '/body/monthly_budget_basis');
  end if;
  if b->>'monthly_budget_basis'<>'booked_at_calendar_month' then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','월 예산 기준이 올바르지 않습니다.','/body/monthly_budget_basis');
  end if;
  perform app.ppl_required_text(b,'owner_ruling_ref','/body',null,500);
  if jsonb_typeof(b->'action_truth_table')<>'array' or
     jsonb_array_length(b->'action_truth_table') not between 1 and 50 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','행동 규칙은 1~50개여야 합니다.','/body/action_truth_table');
  end if;
  for r in select value from jsonb_array_elements(b->'action_truth_table') loop
    perform app.ppl_assert_keys(r,array['precedence','condition_code','comparison',
      'threshold_source','action'],'/body/action_truth_table');
    if app.ppl_integer(r,'precedence','/body/action_truth_table',false,1,50)<>expected then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','행동 우선순위는 1부터 연속이어야 합니다.','/body/action_truth_table/precedence');
    end if;
    expected:=expected+1;
    perform app.ppl_required_text(r,'condition_code','/body/action_truth_table','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_nullable_text(r,'threshold_source','/body/action_truth_table','^[a-z][a-z0-9_-]{0,63}$',64);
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
      'quoted_base_amount','scenario_based_quote_ceiling') then
      perform app.raise_ppl_error(
        'PPL_INVALID_ENUM','닫힌 위험 조건 키가 아닙니다.',
        '/body/action_truth_table/condition_code');
    end if;
    if r->'threshold_source'<>'null'::jsonb and r->>'threshold_source' not in (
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
    if r->>'comparison' not in ('lt','lte','eq','gte','gt','is_true','is_false','is_null','is_not_null') or
       r->>'action' not in ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO') then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','행동 규칙 열거값이 올바르지 않습니다.','/body/action_truth_table');
    end if;
    if (r->>'comparison' in ('lt','lte','eq','gte','gt')) <>
       (r->'threshold_source'<>'null'::jsonb) then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','숫자 비교에만 임계값 키가 필요합니다.',
        '/body/action_truth_table/threshold_source');
    end if;
  end loop;
end $$;

create function biz.create_ppl_risk_policy(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; policy_id bigint; digest_value text;
        rule jsonb; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'create_ppl_risk_policy');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then perform app.raise_ppl_error(
    'PPL_STALE_HEAD','최신 ID는 null이어야 합니다.','/expected_head_id'); end if;
  b:=p_command->'body'; perform decision._validate_risk_body(b);
  digest_value:=decision._risk_policy_digest(b);
  insert into decision.risk_policies(version_label,choice_set_budget_amount,
    monthly_budget_amount,downside_limit_amount,experimental_budget_amount,
    risk_reserve_amount,manual_buy_allowed,pilot_booking_allowed,business_timezone,
    monthly_budget_basis,action_truth_table,policy_sha256,owner_ruling_ref,created_by)
  values(b->>'version_label',(b->>'choice_set_budget_amount')::numeric,
    (b->>'monthly_budget_amount')::numeric,(b->>'downside_limit_amount')::numeric,
    (b->>'experimental_budget_amount')::numeric,(b->>'risk_reserve_amount')::numeric,
    (b->>'manual_buy_allowed')::boolean,(b->>'pilot_booking_allowed')::boolean,
    b->>'business_timezone',b->>'monthly_budget_basis',
    (select jsonb_agg(value order by (value->>'precedence')::integer)
       from jsonb_array_elements(b->'action_truth_table')),digest_value,
    b->>'owner_ruling_ref',c.actor) returning id into policy_id;
  for rule in select value from jsonb_array_elements(b->'action_truth_table')
              order by (value->>'precedence')::integer loop
    insert into decision.risk_action_rules(risk_policy_id,precedence,condition_code,
      comparison,threshold_source,action)
    values(policy_id,(rule->>'precedence')::smallint,rule->>'condition_code',
      rule->>'comparison',rule->>'threshold_source',rule->>'action');
  end loop;
  result:=jsonb_build_object('risk_policy_id',policy_id,'version_label',b->>'version_label',
    'policy_sha256',digest_value);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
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

create function biz.approve_ppl_risk_policy(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; policy_id bigint; digest_value text;
        approval_id bigint; approval_count integer; result jsonb;
        failed_constraint text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'approve_ppl_risk_policy');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body'; perform app.ppl_assert_keys(b,
    array['risk_policy_id','policy_sha256','approval_reason'],'/body');
  policy_id:=app.ppl_int64(b,'risk_policy_id','/body',false);
  if c.expected_head_id is distinct from policy_id then perform app.raise_ppl_error(
    'PPL_STALE_HEAD','위험 정책 ID가 일치하지 않습니다.','/expected_head_id'); end if;
  digest_value:=app.ppl_required_text(b,'policy_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'approval_reason','/body',null,500);
  if not exists(select 1 from decision.risk_policies where id=policy_id and policy_sha256=digest_value) then
    perform app.raise_ppl_error('PPL_DIGEST_MISMATCH','정책 다이제스트가 일치하지 않습니다.','/body/policy_sha256');
  end if;
  insert into decision.risk_policy_approvals(risk_policy_id,policy_sha256,approved_by,approval_reason)
  values(policy_id,digest_value,c.actor,b->>'approval_reason') returning id into approval_id;
  select count(*) into approval_count from decision.risk_policy_approvals a
  join app.members m on m.user_id=a.approved_by and m.active and m.role='owner'
  where a.risk_policy_id=policy_id and a.policy_sha256=digest_value;
  result:=jsonb_build_object('risk_policy_id',policy_id,'risk_policy_approval_id',approval_id,
    'policy_sha256',digest_value,'distinct_active_owner_approval_count',approval_count);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception when unique_violation then
  get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
  if failed_constraint='risk_approval_unique' then
    perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','같은 소유자의 위험 정책 승인은 한 번만 기록할 수 있습니다.',
      '/body/risk_policy_id');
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

create function biz.activate_ppl_policy_pair(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; formula_id bigint; policy_id bigint;
        formula_hash text; policy_hash text; current_id bigint; event_id bigint;
        formula_approval_count integer; risk_approval_count integer;
        stamp timestamptz; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'activate_ppl_policy_pair');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body'; perform app.ppl_assert_keys(b,array[
    'formula_version_id','risk_policy_id','formula_rule_set_sha256',
    'risk_policy_sha256','activation_reason'],'/body');
  formula_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  policy_id:=app.ppl_int64(b,'risk_policy_id','/body',false);
  formula_hash:=app.ppl_required_text(b,'formula_rule_set_sha256','/body','^[0-9a-f]{64}$',64);
  policy_hash:=app.ppl_required_text(b,'risk_policy_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'activation_reason','/body',null,500);
  perform pg_advisory_xact_lock(hashtextextended('decision.policy_pair_activation',0));
  select a.id into current_id from decision.policy_pair_activation_events a
   where not exists(select 1 from decision.policy_pair_activation_events s where s.supersedes_id=a.id)
   order by a.activated_at desc,a.id desc limit 1 for update;
  if c.expected_head_id is distinct from current_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','정책 활성화 최신 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  perform 1 from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula_id
     and a.rule_set_sha256=formula_hash
     and m.active and m.role='owner'
   order by a.approved_by,a.id for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=policy_id
     and a.policy_sha256=policy_hash
     and m.active and m.role='owner'
   order by a.approved_by,a.id for share of a,m;
  select count(distinct a.approved_by) into formula_approval_count
    from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula_id
     and a.rule_set_sha256=formula_hash
     and m.active and m.role='owner';
  select count(distinct a.approved_by) into risk_approval_count
    from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=policy_id
     and a.policy_sha256=policy_hash
     and m.active and m.role='owner';
  if formula_approval_count<>2 or risk_approval_count<>2 or
     not exists(select 1 from decision.formula_versions where id=formula_id and rule_set_sha256=formula_hash) or
     not exists(select 1 from decision.risk_policies where id=policy_id and policy_sha256=policy_hash) then
    perform app.raise_ppl_error('PPL_POLICY_INACTIVE','두 명의 현재 소유자 승인이 필요합니다.','/body');
  end if;
  insert into decision.policy_pair_activation_events(supersedes_id,formula_version_id,
    risk_policy_id,formula_rule_set_sha256,risk_policy_sha256,activation_reason,
    activated_by,approval_quorum)
  values(current_id,formula_id,policy_id,formula_hash,policy_hash,
    b->>'activation_reason',c.actor,'two_owner_v1')
  returning id,activated_at into event_id,stamp;
  result:=jsonb_build_object('policy_activation_id',event_id,
    'supersedes_activation_id',current_id,'formula_version_id',formula_id,
    'risk_policy_id',policy_id,'activated_at',to_char(stamp at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'));
  return app.ppl_finish_command(c,result,'[]'::jsonb);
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

create function biz.record_ppl_initial_format_ruling(p_command jsonb)
returns jsonb language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; ruling_id bigint;
        approval_count integer; result jsonb; failed_constraint text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'record_ppl_initial_format_ruling');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','초기 형식 결정에는 최신 ID가 없어야 합니다.',
      '/expected_head_id');
  end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(
    b,array['format_status','ruling_sha256','ruling_ref'],'/body');
  if jsonb_typeof(b->'format_status')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','초기 형식 상태는 문자열이어야 합니다.',
      '/body/format_status');
  end if;
  if b->>'format_status' not in ('manual_only','manual_csv_xlsx') then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','초기 형식 상태가 올바르지 않습니다.',
      '/body/format_status');
  end if;
  perform app.ppl_required_text(
    b,'ruling_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(b,'ruling_ref','/body',null,500);
  perform pg_advisory_xact_lock(
    hashtextextended('decision.initial_format_ruling',0));
  insert into decision.initial_format_rulings(
    format_status,ruling_sha256,ruling_ref,approved_by,approval_quorum)
  values(b->>'format_status',b->>'ruling_sha256',b->>'ruling_ref',c.actor,
    'two_owner_v1')
  returning id into ruling_id;
  select count(distinct r.approved_by) into approval_count
    from decision.initial_format_rulings r
    join app.members m on m.user_id=r.approved_by
   where r.format_status=b->>'format_status'
     and r.ruling_sha256=b->>'ruling_sha256'
     and r.ruling_ref=b->>'ruling_ref'
     and m.active and m.role='owner';
  result:=jsonb_build_object(
    'initial_format_ruling_id',ruling_id,
    'format_status',b->>'format_status',
    'ruling_sha256',b->>'ruling_sha256',
    'distinct_active_owner_approval_count',approval_count);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception when unique_violation then
  get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
  if failed_constraint='initial_format_one_vote_per_owner' then
    perform app.raise_ppl_error(
      'PPL_DUPLICATE_KEY','각 소유자는 초기 형식 결정을 한 번만 기록할 수 있습니다.',
      '/body/format_status');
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

revoke all on function
  decision._formula_contract_digest(jsonb),decision._risk_policy_digest(jsonb),
  decision._validate_formula_body(jsonb),decision._validate_risk_body(jsonb)
from public,anon,authenticated;
revoke all on function biz.create_ppl_formula_version(jsonb),
  biz.approve_ppl_formula_version(jsonb),biz.create_ppl_risk_policy(jsonb),
  biz.approve_ppl_risk_policy(jsonb),biz.activate_ppl_policy_pair(jsonb),
  biz.record_ppl_initial_format_ruling(jsonb)
from public,anon,authenticated;
grant execute on function biz.create_ppl_formula_version(jsonb),
  biz.approve_ppl_formula_version(jsonb),biz.create_ppl_risk_policy(jsonb),
  biz.approve_ppl_risk_policy(jsonb),biz.activate_ppl_policy_pair(jsonb),
  biz.record_ppl_initial_format_ruling(jsonb)
to authenticated;

create function decision._ppl_required_owner_count(p_quorum text)
returns integer language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select case p_quorum
    when 'two_owner_v1' then 2
    when 'single_owner_v1' then 1
    else 0 end
$$;

create function decision._ppl_activation_is_approved(p_activation_id bigint)
returns boolean language sql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
  select coalesce((
    select decision._ppl_required_owner_count(a.approval_quorum) > 0
      and (a.approval_quorum='two_owner_v1' or
           (select count(*) from app.members m
             where m.active and m.role='owner')=1)
      and (select count(distinct x.approved_by)
             from decision.formula_approvals x
             join app.members m on m.user_id=x.approved_by
              and m.active and m.role='owner'
            where x.formula_version_id=a.formula_version_id
              and x.rule_set_sha256=a.formula_rule_set_sha256) =
          decision._ppl_required_owner_count(a.approval_quorum)
      and (select count(distinct x.approved_by)
             from decision.risk_policy_approvals x
             join app.members m on m.user_id=x.approved_by
              and m.active and m.role='owner'
            where x.risk_policy_id=a.risk_policy_id
              and x.policy_sha256=a.risk_policy_sha256) =
          decision._ppl_required_owner_count(a.approval_quorum)
    from decision.policy_pair_activation_events a
    where a.id=p_activation_id
  ),false)
$$;

create function decision._ppl_effective_format_status()
returns text language sql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
  select r.format_status
  from decision.initial_format_rulings r
  join app.members m on m.user_id=r.approved_by
   and m.active and m.role='owner'
  group by r.format_status,r.ruling_sha256,r.ruling_ref,r.approval_quorum
  having decision._ppl_required_owner_count(r.approval_quorum)>0
    and (r.approval_quorum='two_owner_v1' or
         (select count(*) from app.members x
           where x.active and x.role='owner')=1)
    and count(distinct r.approved_by)=
        decision._ppl_required_owner_count(r.approval_quorum)
  order by max(r.approved_at) desc,max(r.id) desc
  limit 1
$$;

revoke all on function
  decision._ppl_required_owner_count(text),
  decision._ppl_activation_is_approved(bigint),
  decision._ppl_effective_format_status()
from public,anon,authenticated;

create function decision._active_ppl_policy()
returns setof decision.policy_pair_activation_events
language sql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
  select a.* from decision.policy_pair_activation_events a
  where not exists(select 1 from decision.policy_pair_activation_events s
                   where s.supersedes_id=a.id)
    and decision._ppl_activation_is_approved(a.id)
  order by a.activated_at desc,a.id desc limit 1
$$;
revoke all on function decision._active_ppl_policy()
  from public,anon,authenticated;

create function decision._record_ppl_manual_scenarios(
  b jsonb,p_expected_offer_head_id bigint,p_actor uuid
) returns jsonb language plpgsql security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare choice_revision_id bigint; offer_revision_id bigint; formula_id bigint;
        mode text; offer_choice_id bigint; choice_id bigint; current_offer bigint;
        current_choice bigint; active_formula bigint; active_activation bigint;
        scenario_id bigint;
        active_scenario_mode text; active_counterfactual_method text;
        active_scenario_input_scale integer;
        baseline jsonb; value_row jsonb; baseline_id bigint; value_id bigint;
        baseline_map jsonb:='{}'::jsonb; baseline_ids jsonb:='[]'::jsonb;
        value_ids jsonb:='[]'::jsonb; matrix jsonb:='{}'::jsonb;
        target_id bigint; rule_id bigint; scale_value integer;
        target_model text; target_count integer; baseline_count integer;
begin
  perform app.ppl_reference_snapshot_lock();
  perform app.ppl_assert_keys(b,array[
    'choice_set_revision_id','offer_revision_id','formula_version_id',
    'scenario_mode','uncertainty_rationale','baselines','values',
    'confirmation_reason'],'/body');
  choice_revision_id:=app.ppl_int64(b,'choice_set_revision_id','/body',false);
  offer_revision_id:=app.ppl_int64(b,'offer_revision_id','/body',false);
  formula_id:=app.ppl_int64(b,'formula_version_id','/body',false);
  if jsonb_typeof(b->'scenario_mode')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','시나리오 모드는 문자열이어야 합니다.',
      '/body/scenario_mode');
  end if;
  mode:=b->>'scenario_mode';
  if mode not in ('target_lines','direct_campaign_contribution') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','시나리오 모드가 올바르지 않습니다.','/body/scenario_mode');
  end if;
  perform app.ppl_required_text(b,'uncertainty_rationale','/body',null,1000);
  perform app.ppl_required_text(b,'confirmation_reason','/body',null,500);
  if jsonb_typeof(b->'baselines')<>'array' or
     jsonb_array_length(b->'baselines') not between 1 and 20 or
     jsonb_typeof(b->'values')<>'array' or
     jsonb_array_length(b->'values') not between 3 and 60 then
    perform app.raise_ppl_error('PPL_PAYLOAD_LIMIT','시나리오 배열 크기가 올바르지 않습니다.','/body');
  end if;

  select o.choice_set_id into offer_choice_id
    from biz.ppl_offer_revisions r join biz.ppl_offer_options o on o.id=r.option_id
   where r.id=offer_revision_id;
  select r.choice_set_id into choice_id from biz.ppl_choice_set_revisions r
   where r.id=choice_revision_id;
  select h.id into current_offer from biz.ppl_offer_heads h
   where h.id=offer_revision_id;
  select h.id into current_choice from biz.ppl_choice_set_heads h
   where h.id=choice_revision_id;
  if offer_choice_id is null or offer_choice_id is distinct from choice_id or
     current_offer is distinct from offer_revision_id or
     current_choice is distinct from choice_revision_id or
     p_expected_offer_head_id is distinct from offer_revision_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','현재 선택/제안 개정과 일치하지 않습니다.','/body/offer_revision_id');
  end if;
  perform 1 from biz.ppl_choice_sets where id=choice_id for update;
  perform 1 from biz.ppl_offer_options o
    join biz.ppl_offer_revisions r on r.option_id=o.id
   where r.id=offer_revision_id for update of o;
  select a.id,a.formula_version_id,f.scenario_mode,f.counterfactual_method,
         f.scenario_input_scale
    into active_activation,active_formula,active_scenario_mode,
         active_counterfactual_method,
         active_scenario_input_scale
    from decision._active_ppl_policy() a
   join decision.formula_versions f on f.id=a.formula_version_id
   limit 1;
  perform 1 from decision.policy_pair_activation_events
   where id=active_activation for update;
  perform 1 from decision.formula_approvals a
    join decision.policy_pair_activation_events x
      on x.formula_version_id=a.formula_version_id and x.id=active_activation
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=active_formula
     and a.rule_set_sha256=x.formula_rule_set_sha256
     and m.active and m.role='owner'
   for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join decision.policy_pair_activation_events x
      on x.risk_policy_id=a.risk_policy_id and x.id=active_activation
    join app.members m on m.user_id=a.approved_by
   where a.policy_sha256=x.risk_policy_sha256
     and m.active and m.role='owner' for share of a,m;
  if not decision._ppl_activation_is_approved(active_activation) then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','현재 소유자 승인이 유지되지 않습니다.',
      '/body/formula_version_id');
  end if;
  if active_formula is null or active_formula<>formula_id then
    perform app.raise_ppl_error('PPL_POLICY_INACTIVE','활성 수식 버전이 아닙니다.','/body/formula_version_id');
  end if;
  if mode<>active_scenario_mode then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO','활성 수식의 시나리오 모드와 일치하지 않습니다.',
      '/body/scenario_mode');
  end if;
  if mode='target_lines' and (
       not exists(select 1 from biz.ppl_choice_set_targets t
                   where t.choice_set_revision_id=choice_revision_id) or
       exists(select 1 from biz.ppl_choice_set_targets t
               where t.choice_set_revision_id=choice_revision_id
                 and (t.weight is null or t.weight<=0)) or
       (select sum(t.weight) from biz.ppl_choice_set_targets t
         where t.choice_set_revision_id=choice_revision_id)<>1
     ) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '대상별 시나리오에는 합계가 1인 양수 가중치가 모두 필요합니다.',
      '/body/choice_set_revision_id');
  elsif mode='direct_campaign_contribution' and exists(
    select 1 from biz.ppl_choice_set_targets t
     where t.choice_set_revision_id=choice_revision_id and t.weight is not null
  ) then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO',
      '직접 캠페인 시나리오에는 대상 가중치를 둘 수 없습니다.',
      '/body/choice_set_revision_id');
  end if;

  insert into decision.manual_scenario_sets(choice_set_revision_id,
    offer_revision_id,formula_version_id,scenario_mode,uncertainty_rationale,
    confirmation_reason,created_by)
  values(choice_revision_id,offer_revision_id,formula_id,mode,
    b->>'uncertainty_rationale',b->>'confirmation_reason',p_actor)
  returning id into scenario_id;

  for baseline in select value from jsonb_array_elements(b->'baselines')
                  order by value->>'client_ref' loop
    perform app.ppl_assert_keys(baseline,array[
      'client_ref','target_id','formula_rule_id','counterfactual_method',
      'metric_code','unit_code','source_ref','assumption_rationale'],
      '/body/baselines');
    perform app.ppl_required_text(baseline,'client_ref','/body/baselines','^[a-z][a-z0-9_-]{0,63}$',64);
    if baseline_map ? (baseline->>'client_ref') then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','기준선 키가 중복됩니다.','/body/baselines/client_ref');
    end if;
    if jsonb_typeof(baseline->'counterfactual_method')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','기준선 방법은 문자열이어야 합니다.',
        '/body/baselines/counterfactual_method');
    end if;
    if baseline->>'counterfactual_method'<>active_counterfactual_method then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','승인된 기준선 방법이 아닙니다.','/body/baselines/counterfactual_method');
    end if;
    perform app.ppl_required_text(baseline,'metric_code','/body/baselines','^[a-z][a-z0-9_-]{0,63}$',64);
    perform app.ppl_required_text(baseline,'unit_code','/body/baselines','^[a-z][a-z0-9_-]{0,31}$',32);
    perform app.ppl_required_text(baseline,'source_ref','/body/baselines',null,500);
    perform app.ppl_required_text(baseline,'assumption_rationale','/body/baselines',null,500);
    target_id:=app.ppl_int64(baseline,'target_id','/body/baselines',true);
    rule_id:=app.ppl_int64(baseline,'formula_rule_id','/body/baselines',true);
    if (mode='target_lines' and (target_id is null or rule_id is null)) or
       (mode='direct_campaign_contribution' and (target_id is not null or rule_id is not null)) then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','시나리오 기준선 단위가 올바르지 않습니다.','/body/baselines');
    end if;
    if target_id is not null and not exists(
      select 1 from biz.ppl_choice_set_targets t
       where t.id=target_id and t.choice_set_revision_id=choice_revision_id) then
      perform app.raise_ppl_error('PPL_SCOPE_MISMATCH','대상이 선택 개정에 속하지 않습니다.','/body/baselines/target_id');
    end if;
    if target_id is not null then
      select coalesce(t.commission_model_assumption,s.commission_model)
        into target_model
        from biz.ppl_choice_set_targets t
        left join biz.broadcast_slots s on s.id=t.slot_id
       where t.id=target_id and t.choice_set_revision_id=choice_revision_id;
      if target_model is null then
        perform app.raise_ppl_error(
          'PPL_MISSING_INFO','대상의 수수료 모델이 확인되지 않았습니다.',
          '/body/baselines/target_id');
      end if;
      if not exists(
        select 1 from decision.formula_commission_rules r
         where r.id=rule_id and r.formula_version_id=formula_id
           and r.commission_model=target_model
           and r.metric_code=baseline->>'metric_code'
           and r.unit_code=baseline->>'unit_code') then
        perform app.raise_ppl_error(
          'PPL_SCOPE_MISMATCH','대상 수수료 모델과 수식 규칙이 일치하지 않습니다.',
          '/body/baselines/formula_rule_id');
      end if;
    elsif not exists(
      select 1 from decision.formula_commission_rules r
       where r.formula_version_id=formula_id and r.commission_model is null
         and r.formula_kind='direct_campaign_contribution'
         and r.metric_code=baseline->>'metric_code'
         and r.unit_code=baseline->>'unit_code') then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','직접 캠페인 기준선 단위가 수식 규칙과 일치하지 않습니다.',
        '/body/baselines');
    end if;
    insert into decision.manual_scenario_baselines(scenario_set_id,client_ref,
      target_id,formula_rule_id,counterfactual_method,metric_code,unit_code,
      source_ref,assumption_rationale)
    values(scenario_id,baseline->>'client_ref',target_id,rule_id,
      baseline->>'counterfactual_method',baseline->>'metric_code',
      baseline->>'unit_code',baseline->>'source_ref',baseline->>'assumption_rationale')
    returning id into baseline_id;
    baseline_map:=baseline_map||jsonb_build_object(baseline->>'client_ref',baseline_id);
    baseline_ids:=baseline_ids||jsonb_build_array(jsonb_build_object(
      'client_ref',baseline->>'client_ref','baseline_id',baseline_id));
  end loop;

  select count(*) into baseline_count
    from decision.manual_scenario_baselines
   where scenario_set_id=scenario_id;
  if mode='target_lines' then
    select count(*) into target_count from biz.ppl_choice_set_targets
     where choice_set_revision_id=choice_revision_id;
    if baseline_count<>target_count or exists(
      select 1 from biz.ppl_choice_set_targets t
       where t.choice_set_revision_id=choice_revision_id
         and not exists(
           select 1 from decision.manual_scenario_baselines x
            where x.scenario_set_id=scenario_id and x.target_id=t.id)) then
      perform app.raise_ppl_error(
        'PPL_INVALID_SCENARIO','모든 대상에는 정확히 하나의 기준선이 필요합니다.',
        '/body/baselines');
    end if;
  elsif baseline_count<>1 then
    perform app.raise_ppl_error(
      'PPL_INVALID_SCENARIO','직접 캠페인 모드에는 기준선이 정확히 하나여야 합니다.',
      '/body/baselines');
  end if;

  for value_row in select value from jsonb_array_elements(b->'values')
    order by case value->>'scenario' when 'downside' then 1 when 'base' then 2 else 3 end,
             value->>'baseline_client_ref' loop
    perform app.ppl_assert_keys(value_row,array['baseline_client_ref','scenario','value'],'/body/values');
    perform app.ppl_required_text(
      value_row,'baseline_client_ref','/body/values',
      '^[a-z][a-z0-9_-]{0,63}$',64);
    if jsonb_typeof(value_row->'scenario')<>'string' then
      perform app.raise_ppl_error(
        'PPL_INVALID_TYPE','시나리오 값 종류는 문자열이어야 합니다.',
        '/body/values/scenario');
    end if;
    if not (baseline_map ? (value_row->>'baseline_client_ref')) then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','시나리오 값의 기준선이 현재 명령에 없습니다.',
        '/body/values/baseline_client_ref');
    end if;
    if value_row->>'scenario' not in ('downside','base','upside') then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','시나리오 값 종류가 올바르지 않습니다.','/body/values/scenario');
    end if;
    if matrix ? ((value_row->>'baseline_client_ref')||':'||(value_row->>'scenario')) then
      perform app.raise_ppl_error('PPL_DUPLICATE_KEY','시나리오 값이 중복됩니다.','/body/values');
    end if;
    perform app.ppl_decimal(value_row,'value','/body/values',false,
      active_scenario_input_scale);
    baseline_id:=(baseline_map->>(value_row->>'baseline_client_ref'))::bigint;
    insert into decision.manual_scenario_values(baseline_id,scenario,value)
    values(baseline_id,value_row->>'scenario',(value_row->>'value')::numeric)
    returning id into value_id;
    value_ids:=value_ids||jsonb_build_array(value_id);
    matrix:=matrix||jsonb_build_object(
      (value_row->>'baseline_client_ref')||':'||(value_row->>'scenario'),
      value_row->>'value');
  end loop;
  if exists(select 1 from jsonb_object_keys(baseline_map) ref where
      not (matrix ? (ref||':downside') and matrix ? (ref||':base') and matrix ? (ref||':upside')) or
      (matrix->>(ref||':downside'))::numeric>(matrix->>(ref||':base'))::numeric or
      (matrix->>(ref||':base'))::numeric>(matrix->>(ref||':upside'))::numeric) then
    perform app.raise_ppl_error('PPL_INVALID_SCENARIO','각 기준선은 하방 ≤ 기준 ≤ 상방이어야 합니다.','/body/values');
  end if;
  return jsonb_build_object('scenario_set_id',scenario_id,
    'choice_set_revision_id',choice_revision_id,'offer_revision_id',offer_revision_id,
    'formula_version_id',formula_id,'scenario_mode',mode,
    'baseline_ids',baseline_ids,'scenario_value_ids',value_ids);
end $$;

create function biz.record_ppl_manual_scenarios(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; offer_id bigint; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'record_ppl_manual_scenarios');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array[
    'choice_set_revision_id','offer_revision_id','formula_version_id',
    'scenario_mode','uncertainty_rationale','baselines','values',
    'confirmation_reason'],'/body');
  offer_id:=app.ppl_int64(b,'offer_revision_id','/body',false);
  if c.expected_head_id is distinct from offer_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','제안 개정 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  result:=decision._record_ppl_manual_scenarios(b,c.expected_head_id,c.actor);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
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

revoke all on function decision._record_ppl_manual_scenarios(jsonb,bigint,uuid)
  from public,anon,authenticated;
revoke all on function biz.record_ppl_manual_scenarios(jsonb)
  from public,anon,authenticated;
grant execute on function biz.record_ppl_manual_scenarios(jsonb) to authenticated;

create index vendor_revision_as_of_idx
  on biz.vendor_revisions(vendor_id,created_at desc,id desc);
create index choice_revision_as_of_idx
  on biz.ppl_choice_set_revisions(choice_set_id,created_at desc,id desc);
create index offer_revision_as_of_idx
  on biz.ppl_offer_revisions(option_id,created_at desc,id desc);
create index scenario_set_as_of_idx
  on decision.manual_scenario_sets(
    offer_revision_id,formula_version_id,created_at desc,id desc);
create index policy_activation_as_of_idx
  on decision.policy_pair_activation_events(activated_at desc,id desc);

create function decision.vendor_revision_as_of(
  p_vendor_id bigint,p_cutoff timestamptz
) returns setof biz.vendor_revisions
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select r.*
  from biz.vendor_revisions r
  where r.vendor_id=p_vendor_id
    and r.created_at<=p_cutoff
    and not exists (
      select 1 from biz.vendor_revisions s
      where s.supersedes_id=r.id and s.created_at<=p_cutoff)
  order by r.created_at desc,r.id desc
  limit 1
$$;

create function decision.choice_revision_as_of(
  p_choice_set_id bigint,p_cutoff timestamptz
) returns setof biz.ppl_choice_set_revisions
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select r.*
  from biz.ppl_choice_set_revisions r
  where r.choice_set_id=p_choice_set_id
    and r.created_at<=p_cutoff
    and not exists (
      select 1 from biz.ppl_choice_set_revisions s
      where s.supersedes_id=r.id and s.created_at<=p_cutoff)
  order by r.created_at desc,r.id desc
  limit 1
$$;

create function decision.offer_revision_as_of(
  p_option_id bigint,p_cutoff timestamptz
) returns setof biz.ppl_offer_revisions
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select r.*
  from biz.ppl_offer_revisions r
  where r.option_id=p_option_id
    and r.created_at<=p_cutoff
    and not exists (
      select 1 from biz.ppl_offer_revisions s
      where s.supersedes_id=r.id and s.created_at<=p_cutoff)
  order by r.created_at desc,r.id desc
  limit 1
$$;

create function decision.scenario_set_as_of(
  p_offer_revision_id bigint,p_formula_version_id bigint,
  p_cutoff timestamptz
) returns setof decision.manual_scenario_sets
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select s.*
  from decision.manual_scenario_sets s
  where s.offer_revision_id=p_offer_revision_id
    and s.formula_version_id=p_formula_version_id
    and s.created_at<=p_cutoff
  order by s.created_at desc,s.id desc
  limit 1
$$;

create function decision.policy_activation_as_of(p_cutoff timestamptz)
returns setof decision.policy_pair_activation_events
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select a.*
  from decision.policy_pair_activation_events a
  where a.activated_at<=p_cutoff
    and not exists (
      select 1 from decision.policy_pair_activation_events s
      where s.supersedes_id=a.id and s.activated_at<=p_cutoff)
  order by a.activated_at desc,a.id desc
  limit 1
$$;

create function decision.approved_policy_activation_as_of(p_cutoff timestamptz)
returns setof decision.policy_pair_activation_events
language sql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
  select a.*
  from decision.policy_activation_as_of(p_cutoff) a
  where decision._ppl_activation_is_approved(a.id)
  order by a.activated_at desc,a.id desc
  limit 1
$$;

revoke all on function
  decision.vendor_revision_as_of(bigint,timestamptz),
  decision.choice_revision_as_of(bigint,timestamptz),
  decision.offer_revision_as_of(bigint,timestamptz),
  decision.scenario_set_as_of(bigint,bigint,timestamptz),
  decision.policy_activation_as_of(timestamptz),
  decision.approved_policy_activation_as_of(timestamptz)
from public,anon,authenticated;
