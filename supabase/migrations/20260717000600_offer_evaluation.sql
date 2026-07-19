create function decision.sorted_unique_text_array(p_values text[]) returns text[]
language sql immutable strict
set search_path=pg_catalog,pg_temp as $$
  select coalesce(array_agg(v order by v),'{}'::text[])
  from (select distinct unnest(p_values) v) q
$$;
revoke all on function decision.sorted_unique_text_array(text[])
  from public,anon,authenticated;

alter table trust.evidence drop constraint evidence_kind_check;
alter table trust.evidence add constraint evidence_kind_check check (kind in (
  'import_root','merge_checklist','import_report','reconciliation_report',
  'ppl_offer_evaluation'
));

-- The legacy trigger resolved pgcrypto through its caller's search_path.
-- Every definer caller, including sealing, must instead execute a fixed,
-- fully-qualified hash implementation.
create or replace function trust.evidence_chain() returns trigger
language plpgsql
set search_path=trust,pg_catalog,pg_temp as $$
declare prev text;
begin
  select e.chain_hash into prev
    from trust.evidence e order by e.id desc limit 1;
  new.content_sha256:=encode(
    public.digest(new.payload::text,'sha256'),'hex');
  new.prev_hash:=prev;
  new.chain_hash:=encode(public.digest(
    coalesce(prev,'')||new.content_sha256,'sha256'),'hex');
  return new;
end $$;
revoke all on function trust.evidence_chain()
  from public,anon,authenticated;

create table decision.evaluation_batches (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null,
  choice_set_revision_id bigint not null,
  formula_version_id bigint not null,
  risk_policy_id bigint not null,
  policy_activation_id bigint not null,
  decision_cutoff_at timestamptz not null,
  evidence_mode text not null default 'manual_scenarios',
  contract_version text not null default 'ppl-offer-api-v1',
  snapshot_hash_contract text not null default 'pg-jsonb-text-v1',
  input_snapshot jsonb not null,
  snapshot_sha256 text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint evaluation_batch_choice_fk foreign key(choice_set_id)
    references biz.ppl_choice_sets(id) on delete restrict,
  constraint evaluation_batch_choice_revision_fk
    foreign key(choice_set_revision_id)
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  constraint evaluation_batch_formula_fk foreign key(formula_version_id)
    references decision.formula_versions(id) on delete restrict,
  constraint evaluation_batch_risk_fk foreign key(risk_policy_id)
    references decision.risk_policies(id) on delete restrict,
  constraint evaluation_batch_activation_fk foreign key(policy_activation_id)
    references decision.policy_pair_activation_events(id) on delete restrict,
  constraint evaluation_batch_evidence_mode_check
    check(evidence_mode='manual_scenarios'),
  constraint evaluation_batch_contract_check
    check(contract_version='ppl-offer-api-v1'),
  constraint evaluation_batch_hash_contract_check
    check(snapshot_hash_contract='pg-jsonb-text-v1'),
  constraint evaluation_batch_snapshot_object_check
    check(jsonb_typeof(input_snapshot)='object'),
  constraint evaluation_batch_snapshot_hash_check
    check(snapshot_sha256~'^[0-9a-f]{64}$')
);
create index evaluation_batch_choice_created_idx
  on decision.evaluation_batches(choice_set_id,created_at desc,id desc);
create index evaluation_batch_revision_idx
  on decision.evaluation_batches(choice_set_revision_id,id);

create table decision.offer_evaluations (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null,
  option_id bigint not null,
  offer_revision_id bigint not null,
  scenario_set_id bigint,
  quoted_base_amount numeric(30,12),
  nonrecoverable_vat_amount numeric(30,12),
  agency_fee numeric(30,12),
  production_cost numeric(30,12),
  other_cost numeric(30,12),
  all_in_cost numeric(30,12),
  downside_contribution numeric(30,12),
  base_contribution numeric(30,12),
  upside_contribution numeric(30,12),
  downside_profit numeric(30,12),
  base_profit numeric(30,12),
  upside_profit numeric(30,12),
  downside_loss numeric(30,12),
  policy_downside_loss numeric(30,12),
  required_contribution_to_break_even numeric(30,12),
  break_even_incremental_settled_sales numeric(30,12),
  break_even_incremental_settled_units numeric(30,12),
  scenario_based_quote_ceiling numeric(30,12),
  policy_scenario_based_quote_ceiling numeric(30,12),
  manual_policy_action text not null,
  reason_codes text[] not null default '{}'::text[],
  missing_fields jsonb not null default '[]'::jsonb,
  probability_of_profit numeric(30,12),
  quantile_low numeric(30,12),
  quantile_high numeric(30,12),
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint offer_evaluation_batch_fk foreign key(evaluation_batch_id)
    references decision.evaluation_batches(id) on delete restrict,
  constraint offer_evaluation_option_fk foreign key(option_id)
    references biz.ppl_offer_options(id) on delete restrict,
  constraint offer_evaluation_offer_revision_fk foreign key(offer_revision_id)
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint offer_evaluation_scenario_fk foreign key(scenario_set_id)
    references decision.manual_scenario_sets(id) on delete restrict,
  constraint offer_evaluation_batch_option_unique
    unique(evaluation_batch_id,option_id),
  constraint offer_evaluation_cost_nonnegative_check check(
    all_in_cost is null or all_in_cost>=0),
  constraint offer_evaluation_policy_loss_nonnegative_check check(
    policy_downside_loss is null or policy_downside_loss>=0),
  constraint offer_evaluation_action_check check(manual_policy_action in
    ('BUY','NEGOTIATE','TEST','SKIP','NEEDS_INFO')),
  constraint offer_evaluation_reason_sorted_check check(
    reason_codes=decision.sorted_unique_text_array(reason_codes)),
  constraint offer_evaluation_missing_array_check
    check(jsonb_typeof(missing_fields)='array'),
  constraint offer_evaluation_missing_scenario_check check(
    (scenario_set_id is null)=(missing_fields @>
      '[{"code":"missing_scenario"}]'::jsonb) and
    (scenario_set_id is not null or
      (manual_policy_action='NEEDS_INFO' and
       reason_codes @> array['missing_critical_term']::text[]))),
  constraint offer_evaluation_manual_probability_check check(
    probability_of_profit is null and quantile_low is null and quantile_high is null)
);
create index offer_evaluation_batch_created_idx
  on decision.offer_evaluations(evaluation_batch_id,created_at desc,id desc);
create index offer_evaluation_offer_revision_idx
  on decision.offer_evaluations(offer_revision_id,id);

create table decision.evaluation_evidence_items (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null references decision.evaluation_batches(id) on delete restrict,
  section text not null,
  kind text not null,
  revision_id bigint,
  scope_id bigint,
  code text,
  value_text text,
  source_ref text,
  confirmed_by_member boolean not null,
  confirmed_at timestamptz default app.ppl_reference_created_at(),
  content_sha256 text,
  chain_hash text,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint evaluation_evidence_section_check check(section in
    ('input_bindings','constraints','scenarios','ledger')),
  constraint evaluation_evidence_kind_check check(
    (section='input_bindings' and kind in
      ('vendor_revision','choice_set_revision','offer_revision','target','deliverable')) or
    (section='constraints' and kind='constraint') or
    (section='scenarios' and kind in
      ('formula_rule','risk_policy','scenario_baseline','scenario_value')) or
    (section='ledger' and kind in ('booking_spend','trust_evidence'))),
  constraint evaluation_evidence_revision_check check(
    (kind in ('vendor_revision','choice_set_revision','offer_revision') and revision_id is not null) or
    (kind not in ('vendor_revision','choice_set_revision','offer_revision') and revision_id is null)),
  constraint evaluation_evidence_confirmation_check check(
    confirmed_by_member=(confirmed_at is not null)),
  constraint evaluation_evidence_hash_check check(
    ((kind in ('booking_spend','trust_evidence')) and
      content_sha256~'^[0-9a-f]{64}$' and chain_hash~'^[0-9a-f]{64}$') or
    ((kind not in ('booking_spend','trust_evidence')) and
      content_sha256 is null and chain_hash is null))
);
create index evaluation_evidence_page_idx
  on decision.evaluation_evidence_items(
    evaluation_batch_id,section,created_at desc,id desc);

create table biz.ppl_owner_decisions (
  id bigint generated always as identity primary key,
  evaluation_batch_id bigint not null,
  offer_evaluation_id bigint not null,
  offer_revision_id bigint not null,
  owner_action text not null,
  reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint owner_decision_batch_fk foreign key(evaluation_batch_id)
    references decision.evaluation_batches(id) on delete restrict,
  constraint owner_decision_evaluation_fk foreign key(offer_evaluation_id)
    references decision.offer_evaluations(id) on delete restrict,
  constraint owner_decision_offer_revision_fk foreign key(offer_revision_id)
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint owner_decision_action_check check(owner_action in
    ('accept_buy','accept_test','negotiate','decline','request_info','override')),
  constraint owner_decision_reason_check check(
    reason=btrim(reason) and char_length(reason) between 1 and 1000),
  constraint owner_decision_one_per_evaluation unique(offer_evaluation_id)
);
create index owner_decision_batch_created_idx
  on biz.ppl_owner_decisions(evaluation_batch_id,created_at desc,id desc);

create table biz.ppl_bookings (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null,
  owner_decision_id bigint not null,
  offer_revision_id bigint not null,
  formula_version_id bigint not null,
  risk_policy_id bigint not null,
  booking_mode text not null,
  committed_amount numeric(18,0) not null,
  business_month date not null,
  active boolean not null default true,
  booked_by uuid not null,
  booked_at timestamptz not null default app.ppl_reference_created_at(),
  constraint booking_choice_fk foreign key(choice_set_id)
    references biz.ppl_choice_sets(id) on delete restrict,
  constraint booking_owner_decision_fk foreign key(owner_decision_id)
    references biz.ppl_owner_decisions(id) on delete restrict,
  constraint booking_offer_revision_fk foreign key(offer_revision_id)
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint booking_formula_fk foreign key(formula_version_id)
    references decision.formula_versions(id) on delete restrict,
  constraint booking_risk_fk foreign key(risk_policy_id)
    references decision.risk_policies(id) on delete restrict,
  constraint booking_mode_check check(booking_mode in ('full','pilot')),
  constraint booking_amount_check check(committed_amount>=0),
  constraint booking_month_check check(extract(day from business_month)=1),
  constraint booking_owner_decision_unique unique(owner_decision_id)
);
create unique index booking_one_active_choice_idx
  on biz.ppl_bookings(choice_set_id) where active;
create index booking_month_active_idx
  on biz.ppl_bookings(business_month,booked_at,id) where active;

-- Migration 006 defines this selector only after ppl_bookings and its indexes
-- exist. Migration 005 contains neither this body nor its REVOKE statement.
create function decision.booking_spend_as_of(
  p_choice_set_id bigint,p_business_timezone text,p_cutoff timestamptz
) returns table(
  choice_set_spend numeric,
  monthly_spend numeric,
  experimental_spend numeric
)
language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  with bounded as (
    select b.choice_set_id,b.booking_mode,b.committed_amount,b.booked_at
    from biz.ppl_bookings b
    where b.active and b.booked_at<=p_cutoff
  ), month_key as (
    select date_trunc('month',p_cutoff at time zone p_business_timezone)::date m
  )
  select
    coalesce(sum(b.committed_amount)
      filter(where b.choice_set_id=p_choice_set_id),0),
    coalesce(sum(b.committed_amount)
      filter(where date_trunc(
        'month',b.booked_at at time zone p_business_timezone)::date=month_key.m),0),
    coalesce(sum(b.committed_amount)
      filter(where b.booking_mode='pilot' and date_trunc(
        'month',b.booked_at at time zone p_business_timezone)::date=month_key.m),0)
  from bounded b cross join month_key
$$;
revoke all on function decision.booking_spend_as_of(bigint,text,timestamptz)
  from public,anon,authenticated;

create function decision.enforce_evaluation_batch_scope() returns trigger
language plpgsql set search_path=decision,biz,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from biz.ppl_choice_set_revisions r
     where r.id=new.choice_set_revision_id
       and r.choice_set_id=new.choice_set_id) or not exists(
    select 1 from decision.policy_pair_activation_events a
     where a.id=new.policy_activation_id
       and a.formula_version_id=new.formula_version_id
       and a.risk_policy_id=new.risk_policy_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','평가 배치의 선택 또는 정책 범위가 일치하지 않습니다.',
      null);
  end if;
  return new;
end $$;
create trigger evaluation_batch_scope
before insert on decision.evaluation_batches
for each row execute function decision.enforce_evaluation_batch_scope();

create function decision.enforce_offer_evaluation_scope() returns trigger
language plpgsql set search_path=decision,biz,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from decision.evaluation_batches b
    join biz.ppl_offer_options o
      on o.id=new.option_id and o.choice_set_id=b.choice_set_id
    join biz.ppl_offer_revisions r
      on r.id=new.offer_revision_id and r.option_id=o.id
     where b.id=new.evaluation_batch_id and (
       (new.scenario_set_id is not null and exists(
         select 1 from decision.manual_scenario_sets s
          where s.id=new.scenario_set_id and s.offer_revision_id=r.id
            and s.formula_version_id=b.formula_version_id)) or
       (new.scenario_set_id is null and
        new.manual_policy_action='NEEDS_INFO' and
        new.reason_codes @> array['missing_critical_term']::text[] and
        new.missing_fields @> '[{"code":"missing_scenario"}]'::jsonb)
     )) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','제안 평가의 배치, 제안, 시나리오 범위가 일치하지 않습니다.',
      null);
  end if;
  return new;
end $$;
create trigger offer_evaluation_scope
before insert on decision.offer_evaluations
for each row execute function decision.enforce_offer_evaluation_scope();

create function biz.enforce_owner_decision_scope() returns trigger
language plpgsql set search_path=biz,decision,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from decision.offer_evaluations e
     where e.id=new.offer_evaluation_id
       and e.evaluation_batch_id=new.evaluation_batch_id
       and e.offer_revision_id=new.offer_revision_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','소유자 결정의 평가 범위가 일치하지 않습니다.',null);
  end if;
  return new;
end $$;
create trigger owner_decision_scope
before insert on biz.ppl_owner_decisions
for each row execute function biz.enforce_owner_decision_scope();

create function biz.enforce_booking_scope() returns trigger
language plpgsql set search_path=biz,decision,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from biz.ppl_owner_decisions d
    join decision.offer_evaluations e on e.id=d.offer_evaluation_id
    join decision.evaluation_batches b on b.id=d.evaluation_batch_id
    join biz.ppl_offer_options o on o.id=e.option_id
     where d.id=new.owner_decision_id
       and d.offer_revision_id=new.offer_revision_id
       and o.choice_set_id=new.choice_set_id
       and b.formula_version_id=new.formula_version_id
       and b.risk_policy_id=new.risk_policy_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','예약의 결정, 제안, 선택, 정책 범위가 일치하지 않습니다.',
      null);
  end if;
  return new;
end $$;
create trigger booking_scope before insert on biz.ppl_bookings
for each row execute function biz.enforce_booking_scope();

revoke all on function decision.enforce_evaluation_batch_scope(),
  decision.enforce_offer_evaluation_scope(),biz.enforce_owner_decision_scope(),
  biz.enforce_booking_scope() from public,anon,authenticated;

do $$
declare t text;
begin
  foreach t in array array[
    'evaluation_batches','offer_evaluations','evaluation_evidence_items'] loop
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
  foreach t in array array['ppl_owner_decisions','ppl_bookings'] loop
    execute format('alter table biz.%I enable row level security',t);
    execute format(
      'create policy read_active_member on biz.%I for select to authenticated using (app.is_active_member())',t);
    execute format('grant select on table biz.%I to authenticated',t);
    execute format(
      'revoke insert,update,delete,truncate on table biz.%I from public,anon,authenticated',t);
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

create function decision._ppl_round(
  p_value numeric,p_scale integer,p_mode text
) returns numeric language plpgsql stable strict security definer
set search_path=app,pg_catalog,pg_temp as $$
declare factor numeric:=power(10::numeric,p_scale); scaled numeric;
        lower_value numeric; rounded_value numeric;
begin
  if p_scale not between 0 and 12 or
     p_mode not in ('half_up','half_even','truncate') then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','수식 반올림 규칙이 올바르지 않습니다.',null);
  end if;
  if p_mode='truncate' then return trunc(p_value,p_scale); end if;
  scaled:=abs(p_value)*factor;
  lower_value:=floor(scaled);
  if scaled-lower_value<0.5 then rounded_value:=lower_value;
  elsif scaled-lower_value>0.5 or p_mode='half_up' then
    rounded_value:=lower_value+1;
  else
    rounded_value:=lower_value+case when mod(lower_value,2)=0 then 0 else 1 end;
  end if;
  return (case when p_value<0 then -1 else 1 end)*rounded_value/factor;
end $$;

create function decision._ppl_select_action(
  p_risk_policy_id bigint,p_facts jsonb
) returns text language plpgsql stable security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare r decision.risk_action_rules%rowtype; lhs jsonb; rhs jsonb;
        matched boolean;
begin
  for r in select * from decision.risk_action_rules
            where risk_policy_id=p_risk_policy_id
            order by precedence,id loop
    if not (p_facts ? r.condition_code) then
      perform app.raise_ppl_error(
        'PPL_POLICY_INACTIVE','알 수 없는 위험 조건 키가 있습니다.',null);
    end if;
    lhs:=p_facts->r.condition_code;
    if r.comparison in ('lt','lte','eq','gte','gt') then
      if r.threshold_source is null or not (p_facts ? r.threshold_source) then
        perform app.raise_ppl_error(
          'PPL_POLICY_INACTIVE','위험 조건의 임계값 키가 없습니다.',null);
      end if;
      rhs:=p_facts->r.threshold_source;
      if jsonb_typeof(lhs)<>'number' or jsonb_typeof(rhs)<>'number' then
        perform app.raise_ppl_error(
          'PPL_POLICY_INACTIVE','숫자 위험 조건의 형식이 잘못되었습니다.',null);
      end if;
      matched:=case r.comparison
        when 'lt' then (lhs#>>'{}')::numeric<(rhs#>>'{}')::numeric
        when 'lte' then (lhs#>>'{}')::numeric<=(rhs#>>'{}')::numeric
        when 'eq' then (lhs#>>'{}')::numeric=(rhs#>>'{}')::numeric
        when 'gte' then (lhs#>>'{}')::numeric>=(rhs#>>'{}')::numeric
        when 'gt' then (lhs#>>'{}')::numeric>(rhs#>>'{}')::numeric end;
    elsif r.comparison='is_true' then
      matched:=jsonb_typeof(lhs)='boolean' and (lhs#>>'{}')::boolean;
    elsif r.comparison='is_false' then
      matched:=jsonb_typeof(lhs)='boolean' and not (lhs#>>'{}')::boolean;
    elsif r.comparison='is_null' then matched:=lhs='null'::jsonb;
    elsif r.comparison='is_not_null' then matched:=lhs<>'null'::jsonb;
    else
      perform app.raise_ppl_error(
        'PPL_POLICY_INACTIVE','알 수 없는 위험 비교 연산이 있습니다.',null);
    end if;
    if matched then return r.action; end if;
  end loop;
  perform app.raise_ppl_error(
    'PPL_POLICY_INACTIVE','완전한 위험 행동 규칙이 없습니다.',null);
  return null;
end $$;

create function decision._ppl_calculate_offer(
  p_choice_set_revision_id bigint,p_option_id bigint,
  p_offer_revision_id bigint,p_formula_version_id bigint,
  p_risk_policy_id bigint,p_scenario_set_id bigint,p_cutoff timestamptz
) returns jsonb language plpgsql stable security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare c biz.ppl_choice_set_revisions%rowtype;
        o biz.ppl_offer_revisions%rowtype;
        f decision.formula_versions%rowtype;
        p decision.risk_policies%rowtype;
        s decision.manual_scenario_sets%rowtype;
        scenario_name text; missing_code text; contribution numeric;
        threshold_contribution numeric;
        downside_contribution numeric; base_contribution numeric;
        upside_contribution numeric; threshold_downside_contribution numeric;
        threshold_base_contribution numeric; threshold_upside_contribution numeric;
        all_in numeric; non_quote numeric;
        downside_profit numeric; base_profit numeric; upside_profit numeric;
        downside_loss numeric; threshold_downside_loss numeric;
        required_contribution numeric; break_even_sales numeric;
        break_even_units numeric; quote_ceiling numeric;
        threshold_quote_ceiling numeric;
        choice_spend numeric; month_spend numeric; experimental_spend numeric;
        effective_choice_cap numeric; effective_downside_cap numeric;
        denominator_count integer; denominator_kind text;
        denominator_rate numeric; denominator_units numeric;
        denominator_rounding text;
        baseline_count integer; target_count integer; value_count integer;
        hard_failed boolean; hard_unknown boolean; calculation_available boolean;
        unsupported_allocation_mode boolean; needs_info_required boolean;
        hard_skip_required boolean; buy_eligible boolean;
        test_eligible boolean; negotiate_eligible boolean;
        choice_exceeded boolean; month_exceeded boolean;
        experimental_exceeded boolean; downside_exceeded boolean;
        facts jsonb; action_value text; reason_codes text[]:='{}';
        missing_fields jsonb:='[]'::jsonb;
begin
  select * into c from biz.ppl_choice_set_revisions
   where id=p_choice_set_revision_id;
  select * into o from biz.ppl_offer_revisions
   where id=p_offer_revision_id and option_id=p_option_id;
  select * into f from decision.formula_versions where id=p_formula_version_id;
  select * into p from decision.risk_policies where id=p_risk_policy_id;
  select * into s from decision.manual_scenario_sets
   where id=p_scenario_set_id
     and choice_set_revision_id=p_choice_set_revision_id
     and offer_revision_id=p_offer_revision_id
     and formula_version_id=p_formula_version_id;
  if c.id is null or o.id is null or f.id is null or p.id is null or
     (p_scenario_set_id is not null and s.id is null) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','평가 입력의 불변 범위가 일치하지 않습니다.',null);
  end if;

  if o.state='withdrawn' then reason_codes:=array_append(reason_codes,'offer_withdrawn');
  elsif o.state<>'confirmed' then
    reason_codes:=array_append(reason_codes,'missing_critical_term');
  end if;
  if o.quote_expiry is not null and
     o.quote_expiry<=(p_cutoff at time zone 'UTC')::date then
    reason_codes:=array_append(reason_codes,'offer_expired');
  end if;
  if c.objective<>'direct_sales' then
    reason_codes:=array_append(reason_codes,'unsupported_objective');
  end if;
  unsupported_allocation_mode:=f.package_allocation_mode<>
    'campaign_level_action_no_target_break_even';
  if unsupported_allocation_mode then
    reason_codes:=array_append(reason_codes,'missing_critical_term');
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_denominator','path','/formula/package_allocation_mode',
      'scope_id',f.id));
  end if;

  if o.quoted_base_amount is null then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_offer_amount','path','/offers/quoted_base_amount',
      'scope_id',o.id));
  end if;
  if o.quote_vat_basis='unknown' or o.nonrecoverable_vat_amount is null then
    reason_codes:=array_append(reason_codes,'invalid_vat');
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_vat_basis','path','/offers/quote_vat_basis',
      'scope_id',o.id));
  end if;
  if o.agency_fee is null or o.production_cost is null or o.other_cost is null then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_non_quote_cost','path','/offers/non_quote_costs',
      'scope_id',o.id));
  end if;

  select count(*) into target_count from biz.ppl_choice_set_targets
   where choice_set_revision_id=c.id;
  if target_count=0 then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_target','path','/choice_set/targets','scope_id',c.id));
  end if;
  if f.scenario_mode='target_lines' and (
       exists(select 1 from biz.ppl_choice_set_targets t
               where t.choice_set_revision_id=c.id
                 and (t.weight is null or t.weight<=0)) or
       (select coalesce(sum(t.weight),0) from biz.ppl_choice_set_targets t
         where t.choice_set_revision_id=c.id)<>1) then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_target','path','/choice_set/targets/weight','scope_id',c.id));
  elsif f.scenario_mode='direct_campaign_contribution' and exists(
    select 1 from biz.ppl_choice_set_targets t
     where t.choice_set_revision_id=c.id and t.weight is not null) then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_target','path','/choice_set/targets/weight','scope_id',c.id));
  end if;
  if not exists(select 1 from biz.ppl_offer_deliverables
                where offer_revision_id=o.id) then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_deliverable','path','/offers/deliverables','scope_id',o.id));
  end if;
  for missing_code in select x from unnest(array[
      'inventory_available','timing_operationally_usable','regulatory_approved',
      'target_audience_fit','price_promotion_compatible',
      'competing_promotion_clear','category_exclusivity_clear',
      'required_deliverables_complete','make_good_refund_adequate',
      'outcome_measurable']) x
    where not exists(select 1 from biz.ppl_offer_constraint_facts q
                     where q.offer_revision_id=o.id and q.constraint_code=x)
    order by x loop
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_constraint','path','/constraints/'||missing_code,
      'scope_id',o.id));
  end loop;
  select exists(select 1 from biz.ppl_offer_constraint_facts
                where offer_revision_id=o.id and value='fail'),
         exists(select 1 from biz.ppl_offer_constraint_facts
                where offer_revision_id=o.id and value='unknown')
    into hard_failed,hard_unknown;
  if hard_failed then reason_codes:=array_append(reason_codes,'hard_constraint_failed'); end if;
  if hard_unknown then reason_codes:=array_append(reason_codes,'hard_constraint_unknown'); end if;
  if jsonb_array_length(missing_fields)>0 then
    reason_codes:=array_append(reason_codes,'missing_critical_term');
  end if;

  if s.id is null then
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_scenario','path','/scenarios','scope_id',o.id));
    reason_codes:=array_append(reason_codes,'missing_critical_term');
  end if;

  select count(*) into baseline_count from decision.manual_scenario_baselines
   where scenario_set_id=s.id;
  select count(*) into value_count from decision.manual_scenario_values v
   join decision.manual_scenario_baselines b on b.id=v.baseline_id
   where b.scenario_set_id=s.id;
  if s.scenario_mode<>f.scenario_mode or
     (s.scenario_mode='target_lines' and baseline_count<>target_count) or
     (s.scenario_mode='direct_campaign_contribution' and baseline_count<>1) or
     value_count<>baseline_count*3 or exists(
       select 1 from decision.manual_scenario_baselines b
       left join decision.formula_commission_rules r
         on r.id=b.formula_rule_id and r.formula_version_id=f.id
       where b.scenario_set_id=s.id and
        ((s.scenario_mode='target_lines' and
          (b.target_id is null or r.id is null or not exists(
            select 1 from biz.ppl_choice_set_targets t
             where t.id=b.target_id and t.choice_set_revision_id=c.id))) or
         (s.scenario_mode='direct_campaign_contribution' and
          (b.target_id is not null or b.formula_rule_id is not null)))) or exists(
       select 1 from decision.manual_scenario_baselines b
       join decision.manual_scenario_values d
         on d.baseline_id=b.id and d.scenario='downside'
       join decision.manual_scenario_values m
         on m.baseline_id=b.id and m.scenario='base'
       join decision.manual_scenario_values u
         on u.baseline_id=b.id and u.scenario='upside'
       where b.scenario_set_id=s.id and (d.value>m.value or m.value>u.value)) then
    reason_codes:=array_append(reason_codes,'invalid_scenario');
    missing_fields:=missing_fields||jsonb_build_array(jsonb_build_object(
      'code','missing_scenario','path','/scenarios','scope_id',s.id));
  end if;

  foreach scenario_name in array array['downside','base','upside'] loop
    contribution:=null;
    threshold_contribution:=null;
    if s.id is not null and not ('invalid_scenario'=any(reason_codes)) then
      select sum(decision._ppl_round(
                   g.amount,g.final_money_scale,g.rounding_mode)),
             sum(case g.threshold_basis when 'pre_round' then g.amount
                 else decision._ppl_round(
                   g.amount,g.final_money_scale,g.rounding_mode) end)
        into contribution,threshold_contribution
        from (
          select r.id,r.final_money_scale,r.rounding_mode,r.threshold_basis,
            case r.rounding_point
              when 'per_line' then sum(decision._ppl_round(
                case r.formula_kind
                  when 'linear_rate' then v.value*r.rate
                  when 'per_settled_unit' then
                    v.value*r.contribution_per_unit
                  when 'direct_campaign_contribution' then v.value end,
                r.scale,r.rounding_mode))
              when 'final_only' then decision._ppl_round(sum(
                case r.formula_kind
                  when 'linear_rate' then v.value*r.rate
                  when 'per_settled_unit' then
                    v.value*r.contribution_per_unit
                  when 'direct_campaign_contribution' then v.value end),
                r.scale,r.rounding_mode) end amount
          from decision.manual_scenario_baselines b
          join decision.manual_scenario_values v
            on v.baseline_id=b.id and v.scenario=scenario_name
          join decision.formula_commission_rules r on
            (r.id=b.formula_rule_id or
             (b.formula_rule_id is null and r.formula_version_id=f.id and
              r.formula_kind='direct_campaign_contribution'))
           and r.formula_version_id=f.id
          where b.scenario_set_id=s.id
          group by r.id,r.final_money_scale,r.rounding_mode,r.rounding_point,
                   r.scale,r.threshold_basis
        ) g;
    end if;
    if scenario_name='downside' then
      downside_contribution:=contribution;
      threshold_downside_contribution:=threshold_contribution;
    elsif scenario_name='base' then
      base_contribution:=contribution;
      threshold_base_contribution:=threshold_contribution;
    else
      upside_contribution:=contribution;
      threshold_upside_contribution:=threshold_contribution;
    end if;
  end loop;

  if o.quoted_base_amount is not null and o.nonrecoverable_vat_amount is not null
     and o.agency_fee is not null and o.production_cost is not null and
     o.other_cost is not null then
    non_quote:=o.nonrecoverable_vat_amount+o.agency_fee+
               o.production_cost+o.other_cost;
    all_in:=o.quoted_base_amount+non_quote;
  end if;
  if all_in is not null and downside_contribution is not null and
     base_contribution is not null and upside_contribution is not null and
     threshold_downside_contribution is not null and
     threshold_base_contribution is not null and
     threshold_upside_contribution is not null then
    downside_profit:=downside_contribution-all_in;
    base_profit:=base_contribution-all_in;
    upside_profit:=upside_contribution-all_in;
    downside_loss:=greatest(0,-downside_profit);
    required_contribution:=all_in;
    quote_ceiling:=greatest(0,downside_contribution-non_quote-
                              coalesce(p.risk_reserve_amount,0));
    threshold_downside_loss:=greatest(
      0,all_in-threshold_downside_contribution);
    threshold_quote_ceiling:=greatest(
      0,threshold_downside_contribution-non_quote-
        coalesce(p.risk_reserve_amount,0));
  end if;

  if s.id is not null then
    select count(distinct (
             r.formula_kind,r.rate,r.contribution_per_unit,
             r.break_even_unit_rounding)),
           min(r.formula_kind),min(r.rate),min(r.contribution_per_unit),
           min(r.break_even_unit_rounding)
      into denominator_count,denominator_kind,denominator_rate,
           denominator_units,denominator_rounding
      from decision.manual_scenario_baselines b
      join decision.formula_commission_rules r on
        (r.id=b.formula_rule_id or
         (b.formula_rule_id is null and r.formula_version_id=f.id and
          r.formula_kind='direct_campaign_contribution'))
       and r.formula_version_id=f.id
     where b.scenario_set_id=s.id;
    if all_in is not null and denominator_count=1 and
       denominator_kind='linear_rate' and denominator_rate>0 then
      break_even_sales:=all_in/denominator_rate;
    elsif all_in is not null and denominator_count=1 and
          denominator_kind='per_settled_unit' and denominator_units>0 and
          denominator_rounding in
            ('ceil','half_up','half_even','truncate') then
      break_even_units:=case
        when denominator_rounding='ceil' then ceil(all_in/denominator_units)
        else decision._ppl_round(all_in/denominator_units,0,
          denominator_rounding) end;
    elsif denominator_count>1 then
      reason_codes:=array_append(reason_codes,'mixed_denominators');
    else
      reason_codes:=array_append(reason_codes,'denominator_unavailable');
    end if;
  end if;

  select min(v) into effective_choice_cap from unnest(array[
    c.choice_set_budget_amount,p.choice_set_budget_amount]) v where v is not null;
  select min(v) into effective_downside_cap from unnest(array[
    c.downside_limit_amount,p.downside_limit_amount]) v where v is not null;
  select * into choice_spend,month_spend,experimental_spend
    from decision.booking_spend_as_of(c.choice_set_id,p.business_timezone,p_cutoff);
  choice_exceeded:=all_in is not null and effective_choice_cap is not null and
                   choice_spend+all_in>effective_choice_cap;
  month_exceeded:=all_in is not null and p.monthly_budget_amount is not null and
                  month_spend+all_in>p.monthly_budget_amount;
  experimental_exceeded:=all_in is not null and
    p.experimental_budget_amount is not null and
    experimental_spend+all_in>p.experimental_budget_amount;
  downside_exceeded:=threshold_downside_loss is not null and
    effective_downside_cap is not null and
    threshold_downside_loss>effective_downside_cap;
  if choice_exceeded then reason_codes:=array_append(reason_codes,'choice_budget_exceeded'); end if;
  if month_exceeded then reason_codes:=array_append(reason_codes,'monthly_budget_exceeded'); end if;
  if p.experimental_budget_amount is null then
    reason_codes:=array_append(reason_codes,'experimental_budget_unavailable');
  elsif experimental_exceeded then
    reason_codes:=array_append(reason_codes,'experimental_budget_exceeded');
  end if;
  if downside_exceeded then reason_codes:=array_append(reason_codes,'downside_cap_exceeded'); end if;
  if threshold_quote_ceiling is not null and
     o.quoted_base_amount>threshold_quote_ceiling then
    reason_codes:=array_append(reason_codes,'quote_above_ceiling');
  end if;
  if not p.manual_buy_allowed then reason_codes:=array_append(reason_codes,'manual_buy_disabled'); end if;

  calculation_available:=all_in is not null and downside_contribution is not null
    and base_contribution is not null and upside_contribution is not null
    and threshold_downside_contribution is not null
    and threshold_base_contribution is not null
    and threshold_upside_contribution is not null
    and not hard_unknown
    and not ('missing_critical_term'=any(reason_codes))
    and not ('unsupported_objective'=any(reason_codes))
    and not ('invalid_vat'=any(reason_codes))
    and not ('invalid_scenario'=any(reason_codes));
  if calculation_available then reason_codes:=array_append(reason_codes,'calculation_available'); end if;
  needs_info_required:=not calculation_available or hard_unknown or
    unsupported_allocation_mode or 'invalid_vat'=any(reason_codes) or
    'invalid_scenario'=any(reason_codes) or
    'missing_critical_term'=any(reason_codes) or
    'unsupported_objective'=any(reason_codes);
  hard_skip_required:=hard_failed or 'offer_expired'=any(reason_codes) or
    'offer_withdrawn'=any(reason_codes) or choice_exceeded or month_exceeded or
    downside_exceeded;
  buy_eligible:=not needs_info_required and not hard_skip_required and
    p.manual_buy_allowed and not coalesce(
      o.quoted_base_amount>threshold_quote_ceiling,true);
  test_eligible:=not needs_info_required and not hard_skip_required and
    p.pilot_booking_allowed and c.experimental_allowed and
    p.experimental_budget_amount is not null and not experimental_exceeded;
  negotiate_eligible:=not needs_info_required and not hard_skip_required and
    threshold_quote_ceiling is not null and threshold_quote_ceiling>0 and
    not buy_eligible;
  facts:=jsonb_build_object(
    'needs_info_required',needs_info_required,
    'hard_skip_required',hard_skip_required,
    'buy_eligible',buy_eligible,'test_eligible',test_eligible,
    'negotiate_eligible',negotiate_eligible,
    'experimental_allowed',c.experimental_allowed,'always',true,
    'calculation_available',calculation_available,
    'hard_constraint_failed',hard_failed,'hard_constraint_unknown',hard_unknown,
    'missing_critical_term','missing_critical_term'=any(reason_codes),
    'offer_expired','offer_expired'=any(reason_codes),
    'offer_withdrawn','offer_withdrawn'=any(reason_codes),
    'unsupported_objective','unsupported_objective'=any(reason_codes),
    'invalid_vat','invalid_vat'=any(reason_codes),
    'invalid_scenario','invalid_scenario'=any(reason_codes),
    'mixed_denominators','mixed_denominators'=any(reason_codes),
    'denominator_unavailable','denominator_unavailable'=any(reason_codes),
    'choice_budget_exceeded',choice_exceeded,
    'monthly_budget_exceeded',month_exceeded,
    'experimental_budget_unavailable',p.experimental_budget_amount is null,
    'experimental_budget_exceeded',experimental_exceeded,
    'downside_cap_exceeded',downside_exceeded,
    'quote_above_ceiling',threshold_quote_ceiling is not null and
      o.quoted_base_amount>threshold_quote_ceiling,
    'manual_buy_disabled',not p.manual_buy_allowed,
    'no_quote_curable_path',threshold_quote_ceiling is null or
      threshold_quote_ceiling<=0,
    'all_in_cost',to_jsonb(all_in),
    'downside_loss',to_jsonb(threshold_downside_loss),
    'effective_downside_limit',to_jsonb(effective_downside_cap),
    'candidate_commitment',to_jsonb(all_in),
    'choice_spend',to_jsonb(choice_spend),'choice_budget',to_jsonb(effective_choice_cap),
    'monthly_spend',to_jsonb(month_spend),'monthly_budget',to_jsonb(p.monthly_budget_amount),
    'experimental_spend',to_jsonb(experimental_spend),
    'experimental_budget',to_jsonb(p.experimental_budget_amount),
    'quoted_base_amount',to_jsonb(o.quoted_base_amount),
    'scenario_based_quote_ceiling',to_jsonb(threshold_quote_ceiling));
  action_value:=decision._ppl_select_action(p.id,facts);
  if action_value='BUY' and not buy_eligible then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','BUY 규칙이 고정 안전 조건과 충돌합니다.',null);
  end if;
  if action_value='TEST' and not test_eligible then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','TEST 규칙이 고정 안전 조건과 충돌합니다.',null);
  end if;
  if action_value='NEGOTIATE' and not negotiate_eligible then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','NEGOTIATE에는 양수 견적 상한이 필요합니다.',null);
  end if;

  reason_codes:=decision.sorted_unique_text_array(reason_codes);
  select coalesce(jsonb_agg(x order by x->>'code',x->>'path',
    coalesce((x->>'scope_id')::bigint,0)),'[]'::jsonb)
    into missing_fields from jsonb_array_elements(missing_fields) x;
  return jsonb_build_object(
    'option_id',p_option_id,'offer_revision_id',o.id,'scenario_set_id',s.id,
    'quoted_base_amount',o.quoted_base_amount,
    'nonrecoverable_vat_amount',o.nonrecoverable_vat_amount,
    'agency_fee',o.agency_fee,'production_cost',o.production_cost,
    'other_cost',o.other_cost,'all_in_cost',all_in,
    'downside_contribution',downside_contribution,
    'base_contribution',base_contribution,'upside_contribution',upside_contribution,
    'downside_profit',downside_profit,'base_profit',base_profit,
    'upside_profit',upside_profit,'downside_loss',downside_loss,
    'policy_downside_loss',threshold_downside_loss,
    'required_contribution_to_break_even',required_contribution,
    'break_even_incremental_settled_sales',break_even_sales,
    'break_even_incremental_settled_units',break_even_units,
    'scenario_based_quote_ceiling',quote_ceiling,
    'policy_scenario_based_quote_ceiling',threshold_quote_ceiling,
    'manual_policy_action',action_value,'reason_codes',to_jsonb(reason_codes),
    'missing_fields',missing_fields,'probability_of_profit',null,
    'quantile_low',null,'quantile_high',null);
end $$;

create function decision._ppl_decimal_text(p_value numeric) returns text
language sql immutable set search_path=pg_catalog,pg_temp as $$
  select case when p_value is null then null
    when position('.' in p_value::text)=0 then p_value::text
    else coalesce(nullif(rtrim(rtrim(p_value::text,'0'),'.'),'-0'),'0') end
$$;

create function decision._ppl_offer_item(p_offer_evaluation_id bigint)
returns jsonb language sql stable security definer
set search_path=decision,biz,pg_catalog,pg_temp as $$
  select jsonb_build_object(
    'offer_evaluation_id',e.id,'option_id',e.option_id,'option_key',o.option_key,
    'offer_revision_id',e.offer_revision_id,'scenario_set_id',e.scenario_set_id,
    'quoted_base_amount',decision._ppl_decimal_text(e.quoted_base_amount),
    'nonrecoverable_vat_amount',decision._ppl_decimal_text(e.nonrecoverable_vat_amount),
    'agency_fee',decision._ppl_decimal_text(e.agency_fee),
    'production_cost',decision._ppl_decimal_text(e.production_cost),
    'other_cost',decision._ppl_decimal_text(e.other_cost),
    'all_in_cost',decision._ppl_decimal_text(e.all_in_cost),
    'downside_contribution',decision._ppl_decimal_text(e.downside_contribution),
    'base_contribution',decision._ppl_decimal_text(e.base_contribution),
    'upside_contribution',decision._ppl_decimal_text(e.upside_contribution),
    'downside_profit',decision._ppl_decimal_text(e.downside_profit),
    'base_profit',decision._ppl_decimal_text(e.base_profit),
    'upside_profit',decision._ppl_decimal_text(e.upside_profit),
    'downside_loss',decision._ppl_decimal_text(e.downside_loss),
    'required_contribution_to_break_even',
      decision._ppl_decimal_text(e.required_contribution_to_break_even),
    'break_even_incremental_settled_sales',
      decision._ppl_decimal_text(e.break_even_incremental_settled_sales),
    'break_even_incremental_settled_units',
      decision._ppl_decimal_text(e.break_even_incremental_settled_units),
    'scenario_based_quote_ceiling',
      decision._ppl_decimal_text(e.scenario_based_quote_ceiling),
    'manual_policy_action',e.manual_policy_action,'reason_codes',to_jsonb(e.reason_codes),
    'missing_fields',e.missing_fields,'probability_of_profit',null,
    'quantile_low',null,'quantile_high',null,
    'created_at',to_char(e.created_at at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'))
  from decision.offer_evaluations e
  join biz.ppl_offer_options o on o.id=e.option_id
  where e.id=p_offer_evaluation_id
$$;

create function decision._ppl_build_snapshot(
  p_cutoff timestamptz,
  p_choice_set jsonb,p_vendor jsonb,p_targets jsonb,p_offers jsonb,
  p_constraints jsonb,p_deliverables jsonb,p_formula jsonb,p_risk_policy jsonb,
  p_activation jsonb,p_scenarios jsonb,p_booked_spend jsonb,p_results jsonb
) returns table(input_snapshot jsonb,snapshot_sha256 text)
language sql stable security definer
set search_path=app,pg_catalog,pg_temp as $$
  with built(value) as (values(jsonb_build_object(
    'contract_version','ppl-offer-api-v1',
    'snapshot_hash_contract','pg-jsonb-text-v1',
    'decision_cutoff_at',to_char(p_cutoff at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'choice_set',p_choice_set,'vendor',p_vendor,'targets',p_targets,
    'offers',p_offers,'constraints',p_constraints,
    'deliverables',p_deliverables,'formula',p_formula,
    'risk_policy',p_risk_policy,'activation',p_activation,
    'scenarios',p_scenarios,'booked_spend',p_booked_spend,
    'results',p_results)))
  select value,
    encode(public.digest(convert_to(value::text,'UTF8'),'sha256'),'hex')
  from built
$$;

create function decision._seal_ppl_offer_evaluation_at(
  p_choice_set_id bigint,
  p_choice_set_revision_id bigint,
  p_cutoff timestamptz,
  p_actor uuid
) returns jsonb
language plpgsql security definer
set search_path=decision,biz,app,trust,pg_catalog,pg_temp as $$
declare choice_identity biz.ppl_choice_sets%rowtype;
        choice_revision biz.ppl_choice_set_revisions%rowtype;
        vendor_revision biz.vendor_revisions%rowtype;
        activation decision.policy_pair_activation_events%rowtype;
        formula decision.formula_versions%rowtype;
        risk decision.risk_policies%rowtype;
        offer_row record; scenario_row decision.manual_scenario_sets%rowtype;
        calculation jsonb; results jsonb:='[]'::jsonb;
        targets_json jsonb; offers_json jsonb; constraints_json jsonb;
        deliverables_json jsonb; formula_json jsonb; risk_json jsonb;
        scenarios_json jsonb; booked_spend jsonb; snapshot jsonb;
        snapshot_hash text; batch_id bigint; evaluation_id bigint;
        result_row jsonb; item_json jsonb; items jsonb;
        choice_spend numeric; month_spend numeric; experimental_spend numeric;
        offer_count integer; trust_id bigint;
        trust_content_hash text; trust_chain_hash text;
        booking_content_hash text; booking_chain_hash text;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_cutoff is null or p_actor is null then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','봉인 시각과 행위자는 필수입니다.',null);
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('ppl-evaluation:choice:'||p_choice_set_id::text,0));
  select * into choice_identity from biz.ppl_choice_sets
   where id=p_choice_set_id for update;
  if not found then
    perform app.raise_ppl_error(
      'PPL_NOT_FOUND','선택 묶음을 찾을 수 없습니다.','/body/choice_set_id');
  end if;
  select * into choice_revision
    from decision.choice_revision_as_of(p_choice_set_id,p_cutoff);
  if choice_revision.id is distinct from p_choice_set_revision_id then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','봉인 시점의 선택 개정이 일치하지 않습니다.',
      '/body/choice_set_revision_id');
  end if;
  select * into vendor_revision
    from decision.vendor_revision_as_of(choice_identity.vendor_id,p_cutoff);
  if vendor_revision.id is null or not vendor_revision.active then
    perform app.raise_ppl_error(
      'PPL_MISSING_INFO','봉인 시점의 활성 공급자 개정이 없습니다.',null);
  end if;

  select * into activation
    from decision.approved_policy_activation_as_of(p_cutoff);
  if activation.id is null then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','현재 승인된 수식/위험 정책 묶음이 없습니다.',null);
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('ppl-policy-activation:'||activation.id::text,0));
  perform 1 from decision.policy_pair_activation_events
   where id=activation.id for update;
  select * into formula from decision.formula_versions
   where id=activation.formula_version_id
     and rule_set_sha256=activation.formula_rule_set_sha256;
  select * into risk from decision.risk_policies
   where id=activation.risk_policy_id
     and policy_sha256=activation.risk_policy_sha256;
  if formula.id is null or risk.id is null then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','활성 정책 다이제스트가 일치하지 않습니다.',null);
  end if;
  perform 1 from decision.formula_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.formula_version_id=formula.id
     and a.rule_set_sha256=formula.rule_set_sha256
     and m.active and m.role='owner' for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join app.members m on m.user_id=a.approved_by
   where a.risk_policy_id=risk.id and a.policy_sha256=risk.policy_sha256
     and m.active and m.role='owner' for share of a,m;
  if not decision._ppl_activation_is_approved(activation.id) then
    perform app.raise_ppl_error(
      'PPL_POLICY_INACTIVE','현재 소유자 승인이 유지되지 않습니다.',null);
  end if;
  perform pg_advisory_xact_lock(hashtextextended(
    'ppl-booking:policy:'||risk.id::text||':month:'||
    to_char(p_cutoff at time zone risk.business_timezone,'YYYY-MM'),0));

  select count(*) into offer_count
    from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
   where x.choice_set_id=p_choice_set_id;
  if offer_count>50 then
    perform app.raise_ppl_error(
      'PPL_PAYLOAD_LIMIT','한 번에 봉인할 제안은 최대 50개입니다.',null);
  end if;
  for offer_row in
    select x.id option_id,x.option_key,r.id offer_revision_id
      from biz.ppl_offer_options x
      join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
     where x.choice_set_id=p_choice_set_id
     order by x.option_key,r.id
  loop
    select * into scenario_row from decision.scenario_set_as_of(
      offer_row.offer_revision_id,formula.id,p_cutoff);
    calculation:=decision._ppl_calculate_offer(
      choice_revision.id,offer_row.option_id,offer_row.offer_revision_id,
      formula.id,risk.id,
      scenario_row.id,p_cutoff)||jsonb_build_object('option_key',offer_row.option_key);
    results:=results||jsonb_build_array(calculation);
  end loop;

  select coalesce(jsonb_agg(to_jsonb(t) order by t.id),'[]'::jsonb)
    into targets_json from biz.ppl_choice_set_targets t
   where t.choice_set_revision_id=choice_revision.id;
  select coalesce(jsonb_agg(q.item order by q.option_key,q.offer_revision_id),
    '[]'::jsonb) into offers_json from (
      select to_jsonb(r)||jsonb_build_object(
        'option_id',x.id,'option_key',x.option_key) item,
        x.option_key,r.id offer_revision_id
        from biz.ppl_offer_options x
        join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
       where x.choice_set_id=p_choice_set_id) q;
  select coalesce(jsonb_agg(to_jsonb(q) order by q.offer_revision_id,
    q.constraint_code,q.scope_type,coalesce(q.target_id,q.deliverable_id,0),q.id),
    '[]'::jsonb) into constraints_json
    from biz.ppl_offer_constraint_facts q
   where q.offer_revision_id in (
    select r.id from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
    where x.choice_set_id=p_choice_set_id);
  select coalesce(jsonb_agg(to_jsonb(d) order by d.offer_revision_id,d.client_ref,d.id),
    '[]'::jsonb) into deliverables_json
    from biz.ppl_offer_deliverables d
   where d.offer_revision_id in (
    select r.id from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
    where x.choice_set_id=p_choice_set_id);
  formula_json:=jsonb_build_object('version',to_jsonb(formula),
    'rules',coalesce((select jsonb_agg(to_jsonb(r) order by r.rule_key,r.id)
      from decision.formula_commission_rules r
      where r.formula_version_id=formula.id),'[]'::jsonb),
    'approvals',coalesce((select jsonb_agg(to_jsonb(a) order by a.approved_by,a.id)
      from decision.formula_approvals a
      where a.formula_version_id=formula.id
        and a.rule_set_sha256=formula.rule_set_sha256),'[]'::jsonb));
  risk_json:=jsonb_build_object('policy',to_jsonb(risk),
    'rules',coalesce((select jsonb_agg(to_jsonb(r) order by r.precedence,r.id)
      from decision.risk_action_rules r where r.risk_policy_id=risk.id),'[]'::jsonb),
    'approvals',coalesce((select jsonb_agg(to_jsonb(a) order by a.approved_by,a.id)
      from decision.risk_policy_approvals a where a.risk_policy_id=risk.id
        and a.policy_sha256=risk.policy_sha256),'[]'::jsonb));
  select coalesce(jsonb_agg(jsonb_build_object(
      'set',to_jsonb(s),
      'baselines',coalesce((select jsonb_agg(to_jsonb(b) order by
        b.target_id nulls last,b.formula_rule_id nulls last,b.client_ref,b.id)
        from decision.manual_scenario_baselines b where b.scenario_set_id=s.id),
        '[]'::jsonb),
      'values',coalesce((select jsonb_agg(to_jsonb(v) order by v.baseline_id,
        case v.scenario when 'downside' then 1 when 'base' then 2 else 3 end,v.id)
        from decision.manual_scenario_values v
        join decision.manual_scenario_baselines b on b.id=v.baseline_id
        where b.scenario_set_id=s.id),'[]'::jsonb))
      order by s.offer_revision_id,s.id),'[]'::jsonb) into scenarios_json
    from decision.manual_scenario_sets s
   where s.id in (select (x->>'scenario_set_id')::bigint
                  from jsonb_array_elements(results) x);
  select * into choice_spend,month_spend,experimental_spend
    from decision.booking_spend_as_of(
      p_choice_set_id,risk.business_timezone,p_cutoff);
  booked_spend:=jsonb_build_object(
    'choice_set_spend',choice_spend,'monthly_spend',month_spend,
    'experimental_spend',experimental_spend,
    'business_timezone',risk.business_timezone,
    'business_month',to_char(date_trunc('month',p_cutoff at time zone
      risk.business_timezone),'YYYY-MM-DD'),
    'bookings',coalesce((select jsonb_agg(to_jsonb(k) order by k.booked_at,k.id)
      from biz.ppl_bookings k where k.active and k.booked_at<=p_cutoff and
       (k.choice_set_id=p_choice_set_id or k.business_month=date_trunc(
         'month',p_cutoff at time zone risk.business_timezone)::date)),'[]'::jsonb));
  select b.input_snapshot,b.snapshot_sha256 into snapshot,snapshot_hash
    from decision._ppl_build_snapshot(
      p_cutoff,
      jsonb_build_object('identity',to_jsonb(choice_identity),
        'revision',to_jsonb(choice_revision)),
      jsonb_build_object('identity',(select to_jsonb(v) from biz.vendors v
        where v.id=choice_identity.vendor_id),'revision',to_jsonb(vendor_revision)),
      targets_json,offers_json,constraints_json,deliverables_json,
      formula_json,risk_json,to_jsonb(activation)||jsonb_build_object(
        'approval_quorum',activation.approval_quorum),scenarios_json,
      booked_spend,results) b;
  for result_row in select value from jsonb_array_elements(results) loop
    if ((result_row->>'scenario_set_id' is null) is distinct from
          (result_row->'missing_fields' @>
            '[{"code":"missing_scenario"}]'::jsonb)) or
       (result_row->>'scenario_set_id' is null and
          (result_row->>'manual_policy_action'<>'NEEDS_INFO' or
           not (result_row->'reason_codes' @>
             '["missing_critical_term"]'::jsonb))) then
      perform app.raise_ppl_error(
        'PPL_POLICY_INACTIVE',
        '시나리오 부재 결과가 NEEDS_INFO 불변식과 일치하지 않습니다.',null);
    end if;
  end loop;
  insert into decision.evaluation_batches(choice_set_id,choice_set_revision_id,
    formula_version_id,risk_policy_id,policy_activation_id,decision_cutoff_at,
    input_snapshot,snapshot_sha256,created_by)
  values(p_choice_set_id,choice_revision.id,formula.id,risk.id,activation.id,
    p_cutoff,snapshot,snapshot_hash,p_actor) returning id into batch_id;
  for result_row in select value from jsonb_array_elements(results) loop
    insert into decision.offer_evaluations(evaluation_batch_id,option_id,
      offer_revision_id,scenario_set_id,quoted_base_amount,
      nonrecoverable_vat_amount,agency_fee,production_cost,other_cost,all_in_cost,
      downside_contribution,base_contribution,upside_contribution,
      downside_profit,base_profit,upside_profit,downside_loss,
      policy_downside_loss,
      required_contribution_to_break_even,break_even_incremental_settled_sales,
      break_even_incremental_settled_units,scenario_based_quote_ceiling,
      policy_scenario_based_quote_ceiling,
      manual_policy_action,reason_codes,missing_fields,probability_of_profit,
      quantile_low,quantile_high)
    values(batch_id,(result_row->>'option_id')::bigint,
      (result_row->>'offer_revision_id')::bigint,
      (result_row->>'scenario_set_id')::bigint,
      (result_row->>'quoted_base_amount')::numeric,
      (result_row->>'nonrecoverable_vat_amount')::numeric,
      (result_row->>'agency_fee')::numeric,(result_row->>'production_cost')::numeric,
      (result_row->>'other_cost')::numeric,(result_row->>'all_in_cost')::numeric,
      (result_row->>'downside_contribution')::numeric,
      (result_row->>'base_contribution')::numeric,
      (result_row->>'upside_contribution')::numeric,
      (result_row->>'downside_profit')::numeric,(result_row->>'base_profit')::numeric,
      (result_row->>'upside_profit')::numeric,(result_row->>'downside_loss')::numeric,
      (result_row->>'policy_downside_loss')::numeric,
      (result_row->>'required_contribution_to_break_even')::numeric,
      (result_row->>'break_even_incremental_settled_sales')::numeric,
      (result_row->>'break_even_incremental_settled_units')::numeric,
      (result_row->>'scenario_based_quote_ceiling')::numeric,
      (result_row->>'policy_scenario_based_quote_ceiling')::numeric,
      result_row->>'manual_policy_action',array(select jsonb_array_elements_text(
        result_row->'reason_codes')),result_row->'missing_fields',null,null,null)
    returning id into evaluation_id;
  end loop;

  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    revision_id,scope_id,code,value_text,source_ref,confirmed_by_member)
  values(batch_id,'input_bindings','vendor_revision',vendor_revision.id,
    choice_identity.vendor_id,null,vendor_revision.name_ko,vendor_revision.source_ref,
    true),
    (batch_id,'input_bindings','choice_set_revision',choice_revision.id,
    p_choice_set_id,null,choice_revision.title,choice_revision.source_ref,
    true);
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    revision_id,scope_id,code,value_text,source_ref,confirmed_by_member)
  select batch_id,'input_bindings','offer_revision',r.id,x.id,x.option_key,
    r.state,r.source_ref,true
    from biz.ppl_offer_options x
    join lateral decision.offer_revision_as_of(x.id,p_cutoff) r on true
   where x.choice_set_id=p_choice_set_id;
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,source_ref,confirmed_by_member)
  select batch_id,'input_bindings','target',t.id,t.client_ref,
    coalesce(t.slot_id::text,t.window_label),t.source_ref,true
    from biz.ppl_choice_set_targets t where t.choice_set_revision_id=choice_revision.id
  union all
  select batch_id,'input_bindings','deliverable',d.id,d.client_ref,
    d.integration_level,null,true
    from biz.ppl_offer_deliverables d
   where d.offer_revision_id in (select (x->>'offer_revision_id')::bigint
                                 from jsonb_array_elements(results) x);
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,source_ref,confirmed_by_member)
  select batch_id,'constraints','constraint',q.id,q.constraint_code,q.value,
    q.source_ref,true
    from biz.ppl_offer_constraint_facts q
   where q.offer_revision_id in (select (x->>'offer_revision_id')::bigint
                                 from jsonb_array_elements(results) x);
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,confirmed_by_member)
  select batch_id,'scenarios','formula_rule',r.id,r.rule_key,r.formula_kind,
    true from decision.formula_commission_rules r
   where r.formula_version_id=formula.id
  union all
  select batch_id,'scenarios','risk_policy',risk.id,risk.version_label,
    risk.policy_sha256,true
  union all
  select batch_id,'scenarios','scenario_baseline',b.id,b.client_ref,
    b.metric_code,true
    from decision.manual_scenario_baselines b
   where b.scenario_set_id in (select (x->>'scenario_set_id')::bigint
                               from jsonb_array_elements(results) x)
  union all
  select batch_id,'scenarios','scenario_value',v.id,v.scenario,v.value::text,
    true from decision.manual_scenario_values v
    join decision.manual_scenario_baselines b on b.id=v.baseline_id
   where b.scenario_set_id in (select (x->>'scenario_set_id')::bigint
                               from jsonb_array_elements(results) x);
  booking_content_hash:=encode(public.digest(convert_to(booked_spend::text,'UTF8'),
    'sha256'),'hex');
  booking_chain_hash:=encode(public.digest(convert_to(
    'booking-spend:'||booking_content_hash,'UTF8'),'sha256'),'hex');
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,confirmed_by_member,confirmed_at,content_sha256,
    chain_hash)
  values(batch_id,'ledger','booking_spend',p_choice_set_id,'booked_spend',
    booked_spend::text,false,null,booking_content_hash,booking_chain_hash);
  insert into trust.evidence(kind,payload,content_sha256,chain_hash)
  values('ppl_offer_evaluation',jsonb_build_object(
    'evaluation_batch_id',batch_id,'choice_set_id',p_choice_set_id,
    'snapshot_sha256',snapshot_hash,'snapshot_hash_contract','pg-jsonb-text-v1'),
    repeat('0',64),repeat('0',64))
  returning id,content_sha256,chain_hash
    into trust_id,trust_content_hash,trust_chain_hash;
  insert into decision.evaluation_evidence_items(evaluation_batch_id,section,kind,
    scope_id,code,value_text,confirmed_by_member,confirmed_at,content_sha256,
    chain_hash)
  values(batch_id,'ledger','trust_evidence',trust_id,'ppl_offer_evaluation',
    snapshot_hash,false,null,trust_content_hash,trust_chain_hash);

  select coalesce(jsonb_agg(decision._ppl_offer_item(e.id)
    order by o.option_key,e.offer_revision_id),'[]'::jsonb) into items
    from decision.offer_evaluations e
    join biz.ppl_offer_options o on o.id=e.option_id
   where e.evaluation_batch_id=batch_id;
  return jsonb_build_object(
    'evaluation_batch_id',batch_id,'choice_set_id',p_choice_set_id,
    'choice_set_revision_id',choice_revision.id,'formula_version_id',formula.id,
    'risk_policy_id',risk.id,'policy_activation_id',activation.id,
    'decision_cutoff_at',to_char(p_cutoff at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'snapshot_sha256',snapshot_hash,
    'snapshot_hash_contract','pg-jsonb-text-v1',
    'evidence_mode','manual_scenarios','stale',false,
    'owner_decision',null,'items',items);
end $$;

create function biz.seal_ppl_offer_evaluation(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; choice_id bigint;
        choice_revision_id bigint; cutoff timestamptz; result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'seal_ppl_offer_evaluation');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(
    b,array['choice_set_id','choice_set_revision_id'],'/body');
  choice_id:=app.ppl_int64(b,'choice_set_id','/body',false);
  choice_revision_id:=app.ppl_int64(
    b,'choice_set_revision_id','/body',false);
  if c.expected_head_id is distinct from choice_revision_id or not exists(
    select 1 from biz.ppl_choice_set_heads h
     where h.id=choice_revision_id and h.choice_set_id=choice_id
  ) then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','선택 묶음 최신 개정이 일치하지 않습니다.',
      '/body/choice_set_revision_id');
  end if;
  cutoff:=app.ppl_reference_created_at();
  result:=decision._seal_ppl_offer_evaluation_at(
    choice_id,choice_revision_id,cutoff,c.actor);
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

revoke all on function
  decision._ppl_round(numeric,integer,text),
  decision._ppl_select_action(bigint,jsonb),
  decision._ppl_calculate_offer(bigint,bigint,bigint,bigint,bigint,bigint,timestamptz),
  decision._ppl_decimal_text(numeric),
  decision._ppl_offer_item(bigint),
  decision._ppl_build_snapshot(timestamptz,
    jsonb,jsonb,jsonb,jsonb,jsonb,jsonb,
    jsonb,jsonb,jsonb,jsonb,jsonb,jsonb),
  decision._seal_ppl_offer_evaluation_at(bigint,bigint,timestamptz,uuid),
  biz.seal_ppl_offer_evaluation(jsonb)
from public,anon,authenticated;
grant execute on function biz.seal_ppl_offer_evaluation(jsonb)
to authenticated;

create function decision._owner_action_disposition(
  p_calculated text,p_owner_action text
) returns table(allowed boolean,booking_mode text,lifecycle_status text)
language plpgsql immutable strict
set search_path=pg_catalog,pg_temp as $$
begin
  return query
  select true,v.booking_mode,v.lifecycle_status
  from (values
    ('BUY','accept_buy','full'::text,'booked'::text),
    ('BUY','negotiate',null,'negotiating'),
    ('BUY','request_info',null,'awaiting_info'),
    ('BUY','decline',null,'declined'),
    ('BUY','override',null,'awaiting_info'),
    ('TEST','accept_test','pilot','booked'),
    ('TEST','negotiate',null,'negotiating'),
    ('TEST','request_info',null,'awaiting_info'),
    ('TEST','decline',null,'declined'),
    ('TEST','override',null,'awaiting_info'),
    ('NEGOTIATE','negotiate',null,'negotiating'),
    ('NEGOTIATE','request_info',null,'awaiting_info'),
    ('NEGOTIATE','decline',null,'declined'),
    ('NEGOTIATE','override',null,'awaiting_info'),
    ('NEEDS_INFO','request_info',null,'awaiting_info'),
    ('NEEDS_INFO','decline',null,'declined'),
    ('NEEDS_INFO','override',null,'awaiting_info'),
    ('SKIP','decline',null,'declined'),
    ('SKIP','override',null,'awaiting_info')
  ) v(calculated,owner_action,booking_mode,lifecycle_status)
  where v.calculated=p_calculated and v.owner_action=p_owner_action;
  if not found then return query select false,null::text,null::text; end if;
end;
$$;

create function decision._assert_ppl_booking_budget(
  p_choice_set_id bigint,p_choice_set_revision_id bigint,
  p_risk_policy_id bigint,p_offer_evaluation_id bigint,
  p_booking_mode text
) returns table(committed_amount numeric,booked_at timestamptz,business_month date)
language plpgsql security definer
set search_path=decision,biz,app,pg_catalog,pg_temp as $$
declare r decision.risk_policies%rowtype;
        c biz.ppl_choice_set_revisions%rowtype;
        amount numeric; downside numeric; effective_choice numeric;
        effective_downside numeric; choice_spend numeric; month_spend numeric;
        experimental_spend numeric; check_stamp timestamptz; month_value date;
        lock_month date;
begin
  perform app.ppl_reference_snapshot_lock();
  if p_booking_mode not in ('full','pilot') then
    perform app.raise_ppl_error(
      'PPL_INCOMPATIBLE_ACTION','예약 모드가 올바르지 않습니다.',null);
  end if;
  select * into r from decision.risk_policies where id=p_risk_policy_id;
  select * into c from biz.ppl_choice_set_revisions
   where id=p_choice_set_revision_id and choice_set_id=p_choice_set_id;
  if r.id is null or c.id is null then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','예약의 선택 또는 정책 범위가 일치하지 않습니다.',null);
  end if;
  perform pg_advisory_xact_lock(
    hashtextextended('ppl-booking:choice:'||p_choice_set_id::text,0));
  perform 1 from biz.ppl_choice_sets where id=p_choice_set_id for update;
  loop
    lock_month:=date_trunc('month',clock_timestamp() at time zone
      r.business_timezone)::date;
    perform pg_advisory_xact_lock(hashtextextended(
      'ppl-booking:policy:'||r.id::text||':month:'||to_char(lock_month,'YYYY-MM'),0));
    check_stamp:=app.ppl_reference_created_at();
    month_value:=date_trunc('month',check_stamp at time zone
      r.business_timezone)::date;
    exit when month_value=lock_month;
  end loop;
  select e.all_in_cost,e.policy_downside_loss into amount,downside
    from decision.offer_evaluations e
    join decision.evaluation_batches b on b.id=e.evaluation_batch_id
    join biz.ppl_offer_options o on o.id=e.option_id
   where e.id=p_offer_evaluation_id and b.choice_set_id=p_choice_set_id
     and b.choice_set_revision_id=p_choice_set_revision_id
     and b.risk_policy_id=p_risk_policy_id and o.choice_set_id=p_choice_set_id;
  if amount is null or amount<0 or amount<>trunc(amount) or
     amount>999999999999999999 or downside is null or downside<0 then
    perform app.raise_ppl_error(
      'PPL_STALE_EVALUATION','예약 금액을 현재 평가에서 확정할 수 없습니다.',null);
  end if;
  select min(v) into effective_choice from unnest(array[
    c.choice_set_budget_amount,r.choice_set_budget_amount]) v where v is not null;
  select min(v) into effective_downside from unnest(array[
    c.downside_limit_amount,r.downside_limit_amount]) v where v is not null;
  select * into choice_spend,month_spend,experimental_spend
    from decision.booking_spend_as_of(
      p_choice_set_id,r.business_timezone,check_stamp);
  if (effective_choice is not null and choice_spend+amount>effective_choice) or
     (r.monthly_budget_amount is not null and
      month_spend+amount>r.monthly_budget_amount) or
     (effective_downside is not null and downside>effective_downside) then
    perform app.raise_ppl_error(
      'PPL_BUDGET_EXCEEDED','잠금 후 예산 또는 하방 한도를 초과합니다.',null);
  end if;
  if p_booking_mode='full' and not r.manual_buy_allowed then
    perform app.raise_ppl_error(
      'PPL_INCOMPATIBLE_ACTION','현재 정책은 수동 BUY 예약을 허용하지 않습니다.',null);
  elsif p_booking_mode='pilot' and
        (not r.pilot_booking_allowed or not c.experimental_allowed) then
    perform app.raise_ppl_error(
      'PPL_INCOMPATIBLE_ACTION','현재 정책은 시험 예약을 허용하지 않습니다.',null);
  elsif p_booking_mode='pilot' and (r.experimental_budget_amount is null or
        experimental_spend+amount>r.experimental_budget_amount) then
    perform app.raise_ppl_error(
      'PPL_BUDGET_EXCEEDED','현재 실험 예산으로 시험 예약을 만들 수 없습니다.',null);
  end if;
  return query select amount,check_stamp,month_value;
end $$;

create function biz.record_ppl_owner_decision(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare c app.ppl_command_context; b jsonb; batch_id bigint; evaluation_id bigint;
        v_offer_revision_id bigint; owner_action text; calculated text;
        choice_id bigint; choice_revision_id bigint; formula_id bigint;
        risk_id bigint; activation_id bigint; scenario_id bigint;
        current_choice bigint; current_offer bigint; current_activation bigint;
        disposition record; decision_id bigint; booking_id bigint;
        committed numeric; booked_stamp timestamptz; event_id bigint;
        booking_month date; failed_constraint text;
        booking jsonb:=null; result jsonb; offer_state text; expiry date;
        lifecycle text;
begin
  perform app.require_active_owner();
  begin
  c:=app.ppl_begin_command(p_command,'record_ppl_owner_decision');
  if c.replay_response is not null then return c.replay_response; end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array[
    'evaluation_batch_id','offer_evaluation_id','offer_revision_id',
    'owner_action','reason'],'/body');
  batch_id:=app.ppl_int64(b,'evaluation_batch_id','/body',false);
  evaluation_id:=app.ppl_int64(b,'offer_evaluation_id','/body',false);
  v_offer_revision_id:=app.ppl_int64(
    b,'offer_revision_id','/body',false);
  if c.expected_head_id is distinct from batch_id then
    perform app.raise_ppl_error('PPL_STALE_HEAD','평가 배치 ID가 일치하지 않습니다.','/expected_head_id');
  end if;
  if jsonb_typeof(b->'owner_action')<>'string' then
    perform app.raise_ppl_error(
      'PPL_INVALID_TYPE','소유자 결정은 문자열이어야 합니다.',
      '/body/owner_action');
  end if;
  owner_action:=b->>'owner_action';
  if owner_action not in
     ('accept_buy','accept_test','negotiate','decline','request_info','override') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','소유자 결정이 올바르지 않습니다.','/body/owner_action');
  end if;
  perform app.ppl_required_text(b,'reason','/body',null,1000);

  select e.manual_policy_action,e.scenario_set_id,x.choice_set_id,
         x.choice_set_revision_id,x.formula_version_id,x.risk_policy_id,
         x.policy_activation_id,r.state,r.quote_expiry
    into calculated,scenario_id,choice_id,choice_revision_id,formula_id,
         risk_id,activation_id,offer_state,expiry
    from decision.offer_evaluations e
    join decision.evaluation_batches x on x.id=e.evaluation_batch_id
    join biz.ppl_offer_revisions r on r.id=e.offer_revision_id
   where e.id=evaluation_id and e.evaluation_batch_id=batch_id
     and e.offer_revision_id=v_offer_revision_id;
  if not found then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','평가, 배치, 제안 범위가 일치하지 않습니다.',
      '/body/offer_evaluation_id');
  end if;
  perform pg_advisory_xact_lock(hashtextextended('ppl-booking:choice:'||choice_id::text,0));
  perform 1 from biz.ppl_choice_sets where id=choice_id for update;
  select id into current_choice from biz.ppl_choice_set_heads
   where choice_set_id=choice_id;
  select h.id into current_offer from biz.ppl_offer_heads h
   where h.id=v_offer_revision_id;
  select a.id into current_activation from decision._active_ppl_policy() a;
  perform 1 from decision.policy_pair_activation_events a
   where a.id=current_activation for update;
  perform 1 from decision.formula_approvals a
    join decision.policy_pair_activation_events x
      on x.id=current_activation and x.formula_version_id=a.formula_version_id
     and x.formula_rule_set_sha256=a.rule_set_sha256
    join app.members m on m.user_id=a.approved_by
   where m.active and m.role='owner' for share of a,m;
  perform 1 from decision.risk_policy_approvals a
    join decision.policy_pair_activation_events x
      on x.id=current_activation and x.risk_policy_id=a.risk_policy_id
     and x.risk_policy_sha256=a.policy_sha256
    join app.members m on m.user_id=a.approved_by
   where m.active and m.role='owner' for share of a,m;
  select a.id into current_activation from decision._active_ppl_policy() a;
  select event_type into lifecycle from biz.ppl_choice_set_events
   where choice_set_id=choice_id
   order by created_at desc,id desc limit 1;
  if current_choice is distinct from choice_revision_id or
     current_offer is distinct from v_offer_revision_id or
     current_activation is distinct from activation_id or offer_state<>'confirmed' or
     lifecycle not in ('opened','revised','reopened','evaluating',
                       'negotiating','awaiting_info') or
     (expiry is not null and expiry<=(transaction_timestamp() at time zone 'UTC')::date) or
     not (
       (scenario_id is not null and exists(
         select 1 from decision.manual_scenario_sets s
          where s.id=scenario_id and s.offer_revision_id=v_offer_revision_id
            and s.formula_version_id=formula_id)) or
       (scenario_id is null and calculated='NEEDS_INFO' and exists(
         select 1 from decision.offer_evaluations e
          where e.id=evaluation_id and
            e.missing_fields @> '[{"code":"missing_scenario"}]'::jsonb))
     ) then
    perform app.raise_ppl_error('PPL_STALE_EVALUATION','평가 입력이 더 이상 현재 상태가 아닙니다.','/body/evaluation_batch_id');
  end if;
  select * into disposition
    from decision._owner_action_disposition(calculated,owner_action);
  if disposition.allowed is distinct from true then
    perform app.raise_ppl_error('PPL_INCOMPATIBLE_ACTION','현재 계산 결과와 호환되지 않는 결정입니다.','/body/owner_action');
  end if;
  if disposition.booking_mode is not null then
    select x.committed_amount,x.booked_at,x.business_month
      into committed,booked_stamp,booking_month
      from decision._assert_ppl_booking_budget(
        choice_id,choice_revision_id,risk_id,evaluation_id,
        disposition.booking_mode) x;
  end if;
  insert into biz.ppl_owner_decisions(evaluation_batch_id,offer_evaluation_id,
    offer_revision_id,owner_action,reason,created_by)
  values(batch_id,evaluation_id,v_offer_revision_id,
    owner_action,b->>'reason',c.actor)
  returning id into decision_id;
  if disposition.booking_mode is not null then
    insert into biz.ppl_bookings(choice_set_id,owner_decision_id,
      offer_revision_id,formula_version_id,risk_policy_id,booking_mode,
      committed_amount,business_month,booked_by,booked_at)
    select choice_id,decision_id,v_offer_revision_id,formula_id,risk_id,
      disposition.booking_mode,committed,booking_month,c.actor,booked_stamp
      from decision.risk_policies p where p.id=risk_id
    returning id,booked_at into booking_id,booked_stamp;
    booking:=jsonb_build_object('booking_id',booking_id,
      'booking_mode',disposition.booking_mode,'created_at',
      to_char(booked_stamp at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'));
  end if;
  insert into biz.ppl_choice_set_events(choice_set_id,choice_set_revision_id,
    event_type,related_offer_revision_id,reason,created_by)
  values(choice_id,choice_revision_id,disposition.lifecycle_status,
    v_offer_revision_id,b->>'reason',c.actor) returning id into event_id;
  result:=jsonb_build_object('owner_decision_id',decision_id,
    'evaluation_batch_id',batch_id,'offer_evaluation_id',evaluation_id,
    'offer_revision_id',v_offer_revision_id,'owner_action',owner_action,
    'booking',booking,'lifecycle_status',disposition.lifecycle_status);
  return app.ppl_finish_command(c,result,'[]'::jsonb);
  exception
  when unique_violation then
    get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
    if failed_constraint in ('owner_decision_one_per_evaluation',
      'booking_owner_decision_unique','booking_one_active_choice_idx') then
      perform app.raise_ppl_error(
        'PPL_DUPLICATE_KEY','이 평가에는 이미 소유자 결정 또는 예약이 있습니다.',
        '/body/offer_evaluation_id');
    else
      perform app.raise_ppl_error('PPL_INTERNAL','내부 오류가 발생했습니다.',null);
    end if;
  when foreign_key_violation then
    get stacked diagnostics failed_constraint=CONSTRAINT_NAME;
    if failed_constraint in ('owner_decision_batch_fk',
      'owner_decision_evaluation_fk','owner_decision_offer_revision_fk',
      'booking_choice_fk','booking_owner_decision_fk','booking_offer_revision_fk',
      'booking_formula_fk','booking_risk_fk') then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','결정 범위 참조가 일치하지 않습니다.','/body');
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

revoke all on function decision._owner_action_disposition(text,text),
  decision._assert_ppl_booking_budget(bigint,bigint,bigint,bigint,text),
  biz.record_ppl_owner_decision(jsonb) from public,anon,authenticated;
grant execute on function biz.record_ppl_owner_decision(jsonb) to authenticated;

create function decision._ppl_cursor_encode(
  p_surface text,p_filters jsonb,p_snapshot timestamptz,
  p_last_created timestamptz,p_last_id bigint
) returns text language plpgsql immutable strict
set search_path=pg_catalog,pg_temp as $$
declare body jsonb; raw bytea; encoded text;
begin
  body:=jsonb_build_object(
    'filter_sha256',encode(public.digest(convert_to(p_filters::text,'UTF8'),'sha256'),'hex'),
    'last_created_at',to_char(p_last_created at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'last_id',p_last_id,
    'snapshot_at',to_char(p_snapshot at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
    'surface',p_surface,'v',1);
  raw:=convert_to(body::text,'UTF8');
  encoded:=replace(translate(replace(encode(raw,'base64'),E'\n',''),'+/','-_'),'=','');
  return 'ppl1.'||encoded||'.'||encode(public.digest(raw,'sha256'),'hex');
end $$;

create function decision._ppl_cursor_decode(
  p_cursor text,p_surface text,p_filters jsonb
) returns jsonb language plpgsql stable strict
set search_path=decision,app,pg_catalog,pg_temp as $$
declare parts text[]; encoded text; raw bytea; body jsonb;
        snapshot_value timestamptz; last_created_value timestamptz;
begin
  parts:=string_to_array(p_cursor,'.');
  if cardinality(parts)<>3 or parts[1]<>'ppl1' or
     parts[2]!~'^[A-Za-z0-9_-]+$' or parts[3]!~'^[0-9a-f]{64}$' then
    perform app.raise_ppl_error('PPL_INVALID_CURSOR','커서 형식이 올바르지 않습니다.','/after');
  end if;
  encoded:=translate(parts[2],'-_','+/')||repeat('=',(4-length(parts[2])%4)%4);
  begin raw:=decode(encoded,'base64'); body:=convert_from(raw,'UTF8')::jsonb;
  exception when others then
    perform app.raise_ppl_error('PPL_INVALID_CURSOR','커서 형식이 올바르지 않습니다.','/after');
  end;
  if replace(translate(
       replace(encode(raw,'base64'),E'\n',''),'+/','-_'),'=','')<>parts[2] or
     encode(public.digest(raw,'sha256'),'hex')<>parts[3] or
     convert_to(body::text,'UTF8')<>raw or jsonb_typeof(body)<>'object' or
     (select array_agg(key order by key) from jsonb_object_keys(body) key) <>
       array['filter_sha256','last_created_at','last_id','snapshot_at','surface','v'] or
     body->'v'<>'1'::jsonb or body->>'surface'<>p_surface or
     jsonb_typeof(body->'filter_sha256')<>'string' or
     jsonb_typeof(body->'surface')<>'string' or
     jsonb_typeof(body->'last_id')<>'number' or
     jsonb_typeof(body->'last_created_at')<>'string' or
     jsonb_typeof(body->'snapshot_at')<>'string' or
     body->>'filter_sha256'<>encode(public.digest(convert_to(p_filters::text,'UTF8'),'sha256'),'hex') then
    perform app.raise_ppl_error('PPL_INVALID_CURSOR','커서가 요청과 일치하지 않습니다.','/after');
  end if;
  begin
    perform app.ppl_int64(body,'last_id','/after',false);
    snapshot_value:=app.ppl_timestamp(body,'snapshot_at','/after',false);
    last_created_value:=app.ppl_timestamp(
      body,'last_created_at','/after',false);
    if snapshot_value>transaction_timestamp() or
       last_created_value>snapshot_value then
      raise exception 'invalid cursor timestamp';
    end if;
  exception when others then
    perform app.raise_ppl_error(
      'PPL_INVALID_CURSOR','커서가 요청과 일치하지 않습니다.','/after');
  end;
  return body;
end $$;

create function biz.get_ppl_decision_capabilities() returns jsonb
language plpgsql stable security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare actor uuid; member app.members%rowtype;
        active decision.policy_pair_activation_events%rowtype;
        member_state text; readable boolean:=false; mutable boolean:=false;
        format_status text;
begin
  actor:=auth.uid();
  select * into member from app.members where user_id=actor;
  if not found then member_state:='nonmember';
  elsif not member.active then member_state:='revoked';
  else member_state:=member.role; readable:=true; mutable:=member.role='owner'; end if;
  if readable then
    select * into active from decision._active_ppl_policy();
    format_status:=decision._ppl_effective_format_status();
  end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'contract_version','ppl-offer-api-v1',
    'feature_status',case when active.id is null then 'policy_inactive' else 'active' end,
    'member_state',member_state,'can_read',readable,'can_mutate',mutable,
    'can_approve_policy',mutable,
    'active_formula_version_id',case when readable then active.formula_version_id else null end,
    'active_risk_policy_id',case when readable then active.risk_policy_id else null end,
    'active_policy_activation_id',case when readable then active.id else null end,
    'initial_format_status',coalesce(format_status,'owner_ruling_required')),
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

create function decision._ppl_page_context(
  p_request jsonb,p_surface text,p_filters jsonb
) returns jsonb language plpgsql volatile security definer
set search_path=decision,app,pg_catalog,pg_temp as $$
declare after_value text; decoded jsonb; snapshot_value timestamptz;
begin
  if jsonb_typeof(p_request->'schema_version') is distinct from 'number' or
     p_request->>'schema_version' is distinct from '1' then
    perform app.raise_ppl_error('PPL_SCHEMA_UNSUPPORTED','지원하지 않는 스키마 버전입니다.','/schema_version');
  end if;
  perform app.ppl_integer(p_request,'limit','',false,1,50);
  after_value:=app.ppl_nullable_text(p_request,'after','',null,4096);
  if after_value is null then
    snapshot_value:=app.ppl_reference_created_at();
    return jsonb_build_object('snapshot_at',to_char(snapshot_value at time zone 'UTC',
      'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),'last_created_at',null,'last_id',null);
  end if;
  decoded:=decision._ppl_cursor_decode(after_value,p_surface,p_filters);
  return jsonb_build_object('snapshot_at',decoded->>'snapshot_at',
    'last_created_at',decoded->>'last_created_at','last_id',(decoded->>'last_id')::bigint);
end $$;

create function decision._ppl_utc(p_value timestamptz) returns text
language sql immutable strict set search_path=pg_catalog,pg_temp as $$
  select to_char(p_value at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
$$;
create function decision._ppl_decimal(p_value numeric) returns text
language sql immutable set search_path=pg_catalog,pg_temp as $$
  select case when p_value is null then null
    when position('.' in p_value::text)=0 then p_value::text
    else coalesce(nullif(rtrim(rtrim(p_value::text,'0'),'.'),'-0'),'0') end
$$;

create function biz.get_ppl_scenario_requirements(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer;
        active decision.policy_pair_activation_events%rowtype;
        choice_revision bigint;
        offer_revision bigint; items jsonb; next_cursor text; n integer;
        boundary_at timestamptz; boundary_id bigint; label text;
        scenario_mode_value text; counterfactual_method_value text;
        scenario_input_scale_value integer;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','choice_set_revision_id','offer_revision_id','limit','after'],'');
  choice_revision:=app.ppl_int64(p_request,'choice_set_revision_id','',false);
  offer_revision:=app.ppl_int64(p_request,'offer_revision_id','',false);
  if not exists(
    select 1 from biz.ppl_offer_revisions o
    join biz.ppl_offer_options x on x.id=o.option_id
    join biz.ppl_choice_set_revisions c
      on c.id=choice_revision and c.choice_set_id=x.choice_set_id
     where o.id=offer_revision) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','제안과 선택 개정의 범위가 일치하지 않습니다.',
      '/offer_revision_id');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_scenario_requirements',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  select * into active from decision.approved_policy_activation_as_of(snap);
  if active.id is null then
    return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
      'feature_status','policy_inactive','formula_version_id',null,'formula_label',null,
      'scenario_mode',null,'counterfactual_method',null,
      'scenario_input_scale',null,'snapshot_at',page->>'snapshot_at','items','[]'::jsonb,
      'next_cursor',null),'warnings','[]'::jsonb);
  end if;
  select version_label,scenario_mode,counterfactual_method,scenario_input_scale
    into label,scenario_mode_value,counterfactual_method_value,
         scenario_input_scale_value
    from decision.formula_versions where id=active.formula_version_id;
  with candidates as (
    select coalesce(t.created_at,r.created_at) sort_at,
      coalesce(t.id,r.id) sort_id,
      jsonb_build_object('target_id',case when scenario_mode_value='target_lines' then t.id else null end,
        'slot_id',case when scenario_mode_value='target_lines' then t.slot_id else null end,
        'rule_id',r.id,'commission_model',r.commission_model,'formula_kind',r.formula_kind,
        'metric_code',r.metric_code,'unit_code',r.unit_code,'scale',r.scale,
        'rounding_mode',r.rounding_mode,'rounding_point',r.rounding_point,
        'input_allowed',true,'blocked_reason_code',null) item
    from decision.formula_commission_rules r
    left join biz.ppl_choice_set_targets t on scenario_mode_value='target_lines'
      and t.choice_set_revision_id=choice_revision
    left join biz.broadcast_slots s on s.id=t.slot_id
    where r.formula_version_id=active.formula_version_id
      and ((scenario_mode_value='direct_campaign_contribution'
             and r.formula_kind='direct_campaign_contribution') or
           (scenario_mode_value='target_lines' and
             r.commission_model=coalesce(s.commission_model,t.commission_model_assumption)))
      and coalesce(t.created_at,r.created_at)<=snap
      and (last_at is null or (coalesce(t.created_at,r.created_at),coalesce(t.id,r.id))<(last_at,last_id))
    order by sort_at desc,sort_id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_scenario_requirements',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'feature_status','active','formula_version_id',active.formula_version_id,
    'formula_label',label,'scenario_mode',scenario_mode_value,
    'counterfactual_method',counterfactual_method_value,
    'scenario_input_scale',scenario_input_scale_value,
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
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

create function biz.list_ppl_choice_set_cards(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; items jsonb; next_cursor text; n integer;
        boundary_at timestamptz; boundary_id bigint; statuses text[];
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array['schema_version','statuses','limit','after'],'');
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  if p_request->'statuses'<>'null'::jsonb then
    if jsonb_typeof(p_request->'statuses')<>'array' then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','상태 필터가 올바르지 않습니다.','/statuses');
    end if;
    if jsonb_array_length(p_request->'statuses')>10 or exists(
         select 1 from jsonb_array_elements(p_request->'statuses') item
          where jsonb_typeof(item)<>'string') then
      perform app.raise_ppl_error('PPL_INVALID_TYPE','상태 필터가 올바르지 않습니다.','/statuses');
    end if;
    select coalesce(array_agg(value order by ordinality),'{}'::text[]) into statuses
      from jsonb_array_elements_text(p_request->'statuses')
           with ordinality item(value,ordinality);
    if statuses is distinct from (
         select coalesce(array_agg(distinct value order by value),'{}'::text[])
           from unnest(statuses) value) or
       exists(select 1 from unnest(statuses) value where value not in
         ('opened','revised','evaluating','negotiating','awaiting_info','declined',
          'booked','expired','cancelled','reopened')) then
      perform app.raise_ppl_error('PPL_INVALID_ENUM','상태 필터가 올바르지 않습니다.','/statuses');
    end if;
  end if;
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'list_ppl_choice_set_cards',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  with heads as (
    select r.* from biz.ppl_choice_set_revisions r
    where r.created_at<=snap and not exists(
      select 1 from biz.ppl_choice_set_revisions s
       where s.supersedes_id=r.id and s.created_at<=snap)
  ), candidates as (
    select h.created_at sort_at,h.id sort_id,
      jsonb_build_object(
        'choice_set_id',c.id,'choice_set_revision_id',h.id,
        'choice_set_key',c.choice_set_key,'title',h.title,'vendor_id',c.vendor_id,
        'vendor_revision_id',v.id,'vendor_name_ko',v.name_ko,
        'product_id',c.product_id,'product_name_ko',p.name_ko,
        'objective',h.objective,'lifecycle_status',ev.event_type,
        'option_count',(select count(*) from biz.ppl_offer_options o
                         where o.choice_set_id=c.id and o.created_at<=snap),
        'latest_batch_id',batch.id,
        'latest_manual_policy_action',batch.manual_policy_action,
        'latest_owner_action',od.owner_action,
        'decision_deadline',case when h.decision_deadline is null then null
          else decision._ppl_utc(h.decision_deadline) end,
        'created_at',decision._ppl_utc(h.created_at)) item
    from heads h join biz.ppl_choice_sets c on c.id=h.choice_set_id
    join biz.products p on p.id=c.product_id
    join lateral (select r.* from biz.vendor_revisions r
      where r.vendor_id=c.vendor_id and r.created_at<=snap and not exists(
        select 1 from biz.vendor_revisions s where s.supersedes_id=r.id
          and s.created_at<=snap) order by r.created_at desc,r.id desc limit 1) v on true
    join lateral (select e.* from biz.ppl_choice_set_events e
      where e.choice_set_id=c.id and e.created_at<=snap
      order by e.created_at desc,e.id desc limit 1) ev on true
    left join lateral (select b.id,(select case
        when count(distinct x.manual_policy_action)=1
          then max(x.manual_policy_action)
        else 'NEEDS_INFO' end
      from decision.offer_evaluations x
      where x.evaluation_batch_id=b.id) manual_policy_action
      from decision.evaluation_batches b where b.choice_set_id=c.id and b.created_at<=snap
      order by b.created_at desc,b.id desc limit 1) batch on true
    left join lateral (select d.owner_action from biz.ppl_owner_decisions d
      where d.evaluation_batch_id=batch.id and d.created_at<=snap
      order by d.created_at desc,d.id desc limit 1) od on true
    where (statuses is null or ev.event_type=any(statuses))
      and (last_at is null or (h.created_at,h.id)<(last_at,last_id))
    order by h.created_at desc,h.id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'list_ppl_choice_set_cards',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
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

create function biz.get_ppl_offer_comparison(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; batch_id bigint; batch decision.evaluation_batches%rowtype;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint; owner_decision jsonb; stale_value boolean;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','evaluation_batch_id','limit','after'],'');
  batch_id:=app.ppl_int64(p_request,'evaluation_batch_id','',false);
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_offer_comparison',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  select * into batch from decision.evaluation_batches where id=batch_id;
  if not found then
    perform app.raise_ppl_error(
      'PPL_NOT_FOUND','평가 묶음을 찾을 수 없습니다.','/evaluation_batch_id');
  end if;
  stale_value:=not exists(
      select 1 from decision.choice_revision_as_of(batch.choice_set_id,snap) h
       where h.id=batch.choice_set_revision_id)
    or not exists(select 1 from decision.approved_policy_activation_as_of(snap) a
                  where a.id=batch.policy_activation_id
                    and a.formula_version_id=batch.formula_version_id
                    and a.risk_policy_id=batch.risk_policy_id)
    or exists(select 1 from decision.offer_evaluations e
              where e.evaluation_batch_id=batch_id and (
                not exists(
                  select 1 from decision.offer_revision_as_of(e.option_id,snap) h
                  join biz.ppl_offer_options o on o.id=h.option_id
                   where h.id=e.offer_revision_id
                     and o.choice_set_id=batch.choice_set_id) or
                not (
                  (e.scenario_set_id is not null and exists(
                    select 1 from decision.manual_scenario_sets s
                     where s.id=e.scenario_set_id
                       and s.offer_revision_id=e.offer_revision_id
                       and s.formula_version_id=batch.formula_version_id)) or
                  (e.scenario_set_id is null and
                   e.manual_policy_action='NEEDS_INFO' and
                   e.missing_fields @> '[{"code":"missing_scenario"}]'::jsonb)
                )));
  select jsonb_build_object('owner_decision_id',d.id,'owner_action',d.owner_action,
    'reason',d.reason,'created_at',decision._ppl_utc(d.created_at),
    'booking',case when k.id is null then null else jsonb_build_object(
      'booking_id',k.id,'booking_mode',k.booking_mode,
      'created_at',decision._ppl_utc(k.booked_at)) end)
    into owner_decision from biz.ppl_owner_decisions d
    left join biz.ppl_bookings k on k.owner_decision_id=d.id
  where d.evaluation_batch_id=batch_id and d.created_at<=snap
   order by d.created_at desc,d.id desc limit 1;
  with candidates as (
    select e.created_at sort_at,e.id sort_id,
           decision._ppl_offer_item(e.id) item
    from decision.offer_evaluations e
    where e.evaluation_batch_id=batch_id and e.created_at<=snap
      and (last_at is null or (e.created_at,e.id)<(last_at,last_id))
    order by e.created_at desc,e.id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_offer_comparison',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'evaluation_batch_id',batch.id,'choice_set_id',batch.choice_set_id,
    'choice_set_revision_id',batch.choice_set_revision_id,
    'formula_version_id',batch.formula_version_id,'risk_policy_id',batch.risk_policy_id,
    'policy_activation_id',batch.policy_activation_id,
    'decision_cutoff_at',decision._ppl_utc(batch.decision_cutoff_at),
    'snapshot_sha256',batch.snapshot_sha256,
    'snapshot_hash_contract',batch.snapshot_hash_contract,
    'evidence_mode',batch.evidence_mode,'stale',stale_value,
    'owner_decision',owner_decision,'snapshot_at',page->>'snapshot_at',
    'items',items,'next_cursor',next_cursor),'warnings','[]'::jsonb);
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

create function biz.get_ppl_offer_evidence(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; batch_id bigint; section_value text;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','evaluation_batch_id','section','limit','after'],'');
  batch_id:=app.ppl_int64(p_request,'evaluation_batch_id','',false);
  if jsonb_typeof(p_request->'section')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','증거 섹션이 올바르지 않습니다.','/section');
  end if;
  section_value:=p_request->>'section';
  if section_value not in ('input_bindings','constraints','scenarios','ledger') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','증거 섹션이 올바르지 않습니다.','/section');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_offer_evidence',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  if not exists(select 1 from decision.evaluation_batches where id=batch_id) then
    perform app.raise_ppl_error('PPL_NOT_FOUND','평가 묶음을 찾을 수 없습니다.','/evaluation_batch_id');
  end if;
  with candidates as (
    select e.created_at sort_at,e.id sort_id,jsonb_build_object(
      'id',e.id,'kind',e.kind,'revision_id',e.revision_id,'scope_id',e.scope_id,
      'code',e.code,'value_text',e.value_text,'source_ref',e.source_ref,
      'confirmed_by_member',e.confirmed_by_member,
      'confirmed_at',case when e.confirmed_at is null then null
                          else decision._ppl_utc(e.confirmed_at) end,
      'content_sha256',e.content_sha256,'chain_hash',e.chain_hash,
      'created_at',decision._ppl_utc(e.created_at)) item
    from decision.evaluation_evidence_items e
    where e.evaluation_batch_id=batch_id and e.section=section_value
      and e.created_at<=snap
      and (last_at is null or (e.created_at,e.id)<(last_at,last_id))
    order by e.created_at desc,e.id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_offer_evidence',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'evaluation_batch_id',batch_id,'section',section_value,
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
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

create function biz.get_ppl_revision_history(p_request jsonb) returns jsonb
language plpgsql volatile security definer
set search_path=biz,app,decision,pg_catalog,pg_temp as $$
declare filters jsonb; page jsonb; snap timestamptz; last_at timestamptz;
        last_id bigint; lim integer; entity_id bigint; entity_type text;
        items jsonb; next_cursor text; n integer; boundary_at timestamptz;
        boundary_id bigint;
begin
  perform app.require_active_member();
  perform app.ppl_assert_keys(p_request,array[
    'schema_version','entity_type','entity_id','limit','after'],'');
  entity_id:=app.ppl_int64(p_request,'entity_id','',false);
  if jsonb_typeof(p_request->'entity_type')<>'string' then
    perform app.raise_ppl_error('PPL_INVALID_TYPE','이력 엔터티가 올바르지 않습니다.','/entity_type');
  end if;
  entity_type:=p_request->>'entity_type';
  if entity_type not in ('vendor','choice_set','offer','scenario','evaluation',
                         'owner_decision','booking') then
    perform app.raise_ppl_error('PPL_INVALID_ENUM','이력 엔터티가 올바르지 않습니다.','/entity_type');
  end if;
  lim:=app.ppl_integer(p_request,'limit','',false,1,50);
  filters:=p_request-'schema_version'-'limit'-'after';
  page:=decision._ppl_page_context(p_request,'get_ppl_revision_history',filters);
  snap:=(page->>'snapshot_at')::timestamptz;
  last_at:=(page->>'last_created_at')::timestamptz; last_id:=(page->>'last_id')::bigint;
  with all_rows as (
    select r.id,r.created_at,r.revision_no,r.supersedes_id,
      r.revision_reason reason,case when r.active then 'active' else 'inactive' end state,
      r.source_ref,null::text snapshot_sha256,
      exists(select 1 from app.members m where m.user_id=r.created_by) created_by_member
    from biz.vendor_revisions r where entity_type='vendor' and r.vendor_id=entity_id
    union all
    select r.id,r.created_at,r.revision_no,r.supersedes_id,
      revision_event.reason,latest_event.event_type,
      r.source_ref,null,exists(select 1 from app.members m where m.user_id=r.created_by)
    from biz.ppl_choice_set_revisions r
    join lateral (
      select e.reason from biz.ppl_choice_set_events e
       where e.choice_set_revision_id=r.id
         and e.event_type in ('opened','revised','reopened')
         and e.created_at<=snap
       order by e.created_at asc,e.id asc limit 1
    ) revision_event on true
    join lateral (
      select e.event_type from biz.ppl_choice_set_events e
       where e.choice_set_revision_id=r.id and e.created_at<=snap
       order by e.created_at desc,e.id desc limit 1
    ) latest_event on true
    where entity_type='choice_set' and r.choice_set_id=entity_id
    union all
    select r.id,r.created_at,r.revision_no,r.supersedes_id,r.revision_reason,r.state,
      r.source_ref,null,exists(select 1 from app.members m where m.user_id=r.created_by)
    from biz.ppl_offer_revisions r where entity_type='offer' and r.option_id=entity_id
    union all
    select s.id,s.created_at,1::integer,null::bigint,s.confirmation_reason,'confirmed',
      null::text,null::text,exists(select 1 from app.members m where m.user_id=s.created_by)
    from decision.manual_scenario_sets s where entity_type='scenario' and s.id=entity_id
    union all
    select b.id,b.created_at,null::integer,null::bigint,'sealed evaluation',
      case when exists(
                   select 1 from decision.choice_revision_as_of(b.choice_set_id,snap) h
                    where h.id=b.choice_set_revision_id)
                 and exists(
                      select 1 from decision.approved_policy_activation_as_of(snap) a
                        where a.id=b.policy_activation_id
                          and a.formula_version_id=b.formula_version_id
                          and a.risk_policy_id=b.risk_policy_id)
                 and not exists(
                   select 1 from decision.offer_evaluations x
                    where x.evaluation_batch_id=b.id and (
                      not exists(
                        select 1 from decision.offer_revision_as_of(x.option_id,snap) h
                        join biz.ppl_offer_options o on o.id=h.option_id
                         where h.id=x.offer_revision_id
                           and o.choice_set_id=b.choice_set_id) or
                      not (
                        (x.scenario_set_id is not null and exists(
                          select 1 from decision.manual_scenario_sets s
                           where s.id=x.scenario_set_id
                             and s.offer_revision_id=x.offer_revision_id
                             and s.formula_version_id=b.formula_version_id))
                        or
                        (x.scenario_set_id is null
                         and x.manual_policy_action='NEEDS_INFO'
                         and x.missing_fields @>
                           '[{"code":"missing_scenario"}]'::jsonb))))
           then 'sealed' else 'stale' end,
      null::text,b.snapshot_sha256,
      exists(select 1 from app.members m where m.user_id=b.created_by)
    from decision.evaluation_batches b where entity_type='evaluation' and b.id=entity_id
    union all
    select d.id,d.created_at,null::integer,null::bigint,d.reason,d.owner_action,
      null::text,null::text,exists(select 1 from app.members m where m.user_id=d.created_by)
    from biz.ppl_owner_decisions d where entity_type='owner_decision' and d.id=entity_id
    union all
    select k.id,k.booked_at,null::integer,null::bigint,'booking recorded','booked',
      null::text,null::text,exists(select 1 from app.members m where m.user_id=k.booked_by)
    from biz.ppl_bookings k where entity_type='booking' and k.id=entity_id
  ), candidates as (
    select created_at sort_at,id sort_id,jsonb_build_object(
      'id',id,'revision_no',revision_no,'supersedes_id',supersedes_id,
      'reason',reason,'state',state,'source_ref',source_ref,
      'snapshot_sha256',snapshot_sha256,'created_at',decision._ppl_utc(created_at),
      'created_by_member',created_by_member) item
    from all_rows where created_at<=snap
      and (last_at is null or (created_at,id)<(last_at,last_id))
    order by created_at desc,id desc limit lim+1
  ), numbered as (select *,row_number() over(order by sort_at desc,sort_id desc) rn from candidates)
  select coalesce(jsonb_agg(item order by rn) filter(where rn<=lim),'[]'::jsonb),
         count(*),max(sort_at) filter(where rn=lim),max(sort_id) filter(where rn=lim)
    into items,n,boundary_at,boundary_id from numbered;
  if n>lim then next_cursor:=decision._ppl_cursor_encode(
    'get_ppl_revision_history',filters,snap,boundary_at,boundary_id); end if;
  return jsonb_build_object('schema_version',1,'data',jsonb_build_object(
    'entity_type',entity_type,'entity_id',entity_id,
    'snapshot_at',page->>'snapshot_at','items',items,'next_cursor',next_cursor),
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

revoke all on function decision._active_ppl_policy(),
  decision._ppl_cursor_encode(text,jsonb,timestamptz,timestamptz,bigint),
  decision._ppl_cursor_decode(text,text,jsonb),
  decision._ppl_page_context(jsonb,text,jsonb),decision._ppl_utc(timestamptz),
  decision._ppl_decimal(numeric) from public,anon,authenticated;
revoke all on function biz.get_ppl_decision_capabilities(),
  biz.get_ppl_scenario_requirements(jsonb),biz.list_ppl_choice_set_cards(jsonb),
  biz.get_ppl_offer_comparison(jsonb),biz.get_ppl_offer_evidence(jsonb),
  biz.get_ppl_revision_history(jsonb) from public,anon,authenticated;
grant execute on function biz.get_ppl_decision_capabilities(),
  biz.get_ppl_scenario_requirements(jsonb),biz.list_ppl_choice_set_cards(jsonb),
  biz.get_ppl_offer_comparison(jsonb),biz.get_ppl_offer_evidence(jsonb),
  biz.get_ppl_revision_history(jsonb) to authenticated;
