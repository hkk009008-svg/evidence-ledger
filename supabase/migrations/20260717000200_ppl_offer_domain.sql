create function app.ppl_reference_snapshot_lock() returns void
language plpgsql volatile security definer
set search_path=pg_catalog,pg_temp as $$
begin
  -- One repository-owned lock key serializes every participating writer with
  -- first-page snapshot creation. It is fixed, not derived from client input.
  perform pg_catalog.pg_advisory_xact_lock(170717,2);
end $$;

create table app.ppl_reference_clock (
  singleton boolean primary key default true,
  last_at timestamptz not null,
  constraint ppl_reference_clock_singleton_check check (singleton)
);
select app.ppl_reference_snapshot_lock();
lock table biz.channels,biz.products,biz.tv_shows,biz.broadcast_slots
  in share row exclusive mode;
insert into app.ppl_reference_clock(singleton,last_at)
select true,coalesce(max(stamp),'-infinity'::timestamptz)
from (
  select max(created_at) stamp from biz.channels
  union all select max(created_at) from biz.products
  union all select max(created_at) from biz.tv_shows
  union all select max(created_at) from biz.broadcast_slots
) legacy_reference_rows;
alter table app.ppl_reference_clock enable row level security;
revoke all on table app.ppl_reference_clock from public,anon,authenticated;

create function app.ppl_reference_created_at() returns timestamptz
language plpgsql volatile security definer
set search_path=app,pg_catalog,pg_temp as $$
declare
  v_last timestamptz;
  v_now timestamptz;
  v_attempt integer;
  v_updated integer;
begin
  perform app.ppl_reference_snapshot_lock();
  select c.last_at into v_last
    from app.ppl_reference_clock c
   where c.singleton
   for update;
  if not found then
    perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  end if;

  -- Observe a real wall-clock value strictly beyond the persisted watermark.
  -- Do not synthesize a timestamp from watermark arithmetic; fail closed.
  for v_attempt in 1..25 loop
    v_now:=pg_catalog.clock_timestamp();
    if v_now>v_last then
      update app.ppl_reference_clock
         set last_at=v_now
       where singleton;
      get diagnostics v_updated=row_count;
      if v_updated<>1 then
        perform app.raise_ppl_error(
          'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
      end if;
      return v_now;
    end if;
    if v_attempt<25 then
      perform pg_catalog.pg_sleep(0.002);
    end if;
  end loop;

  perform app.raise_ppl_error(
    'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
  return null;
end $$;

revoke execute on function app.ppl_reference_snapshot_lock(),
  app.ppl_reference_created_at() from public,anon,authenticated;

-- Replace the legacy trusted slot loader in full so its first stateful action
-- follows the repository-wide global-before-domain/advisory lock order.
create or replace function biz._record_slot_trusted(p jsonb) returns jsonb
language plpgsql
security definer
set search_path = biz, trust, pg_temp
as $$
declare
  v_broadcast_date       date;
  v_channel              bigint;
  v_product              bigint;
  v_commission_model     text;
  v_commission_rate      numeric;
  v_commission_limit     numeric;
  v_target_amount        numeric;
  v_target_qty           numeric;
  v_insert_target_amount numeric;
  v_insert_target_qty    numeric;
  v_source               text;
  v_entered_by           text;
  v_hard_warnings        text[];
  v_notices              text[];
  v_near_duplicate_count bigint;
  v_id                   bigint;
begin
  perform app.ppl_reference_snapshot_lock();
  v_broadcast_date := (p->>'broadcast_date')::date;
  v_channel := biz.resolve_channel(p->>'channel_code');
  v_product := biz.resolve_product(p->>'product_name_ko');
  v_commission_model := p->>'commission_model';
  v_commission_rate := (p->>'commission_rate')::numeric;
  v_target_amount := (p->>'target_amount')::numeric;
  v_target_qty := (p->>'target_qty')::numeric;
  v_source := p->>'source';
  v_entered_by := p->>'entered_by';
  v_hard_warnings := '{}';
  v_notices := '{}';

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
    v_hard_warnings := v_hard_warnings ||
      format('target_amount <= 0: %s', p->>'target_amount');
  end if;
  if v_target_qty is not null and v_target_qty <= 0 then
    v_hard_warnings := v_hard_warnings ||
      format('target_qty <= 0: %s', p->>'target_qty');
  end if;
  if v_source = 'form' and array_length(v_hard_warnings, 1) is not null then
    raise exception '입력 검증 실패: %', array_to_string(v_hard_warnings, '; ');
  end if;

  select count(*) into v_near_duplicate_count
    from biz.broadcast_slots
   where channel_id = v_channel and broadcast_date = v_broadcast_date;
  if v_near_duplicate_count > 0 then
    v_notices := v_notices ||
      format('근접 중복: 같은 채널·같은 날짜에 기존 편성 %s건', v_near_duplicate_count);
  end if;

  v_insert_target_amount := case
    when v_source = 'excel_import' and v_target_amount < 0 then null
    else v_target_amount end;
  v_insert_target_qty := case
    when v_source = 'excel_import' and v_target_qty < 0 then null
    else v_target_qty end;

  insert into biz.broadcast_slots
    (broadcast_date, start_time, channel_id, product_id, commission_model,
     sale_price, commission_rate, vendor_fee_rate, set_cost, fixed_fee,
     target_amount, target_qty, responsible_ko, source, source_ref, entered_by)
  values
    (v_broadcast_date, (p->>'start_time')::time, v_channel, v_product,
     v_commission_model, (p->>'sale_price')::numeric, v_commission_rate,
     (p->>'vendor_fee_rate')::numeric, (p->>'set_cost')::numeric,
     (p->>'fixed_fee')::numeric, v_insert_target_amount, v_insert_target_qty,
     p->>'responsible_ko', v_source, p->>'source_ref', v_entered_by)
  returning id into v_id;

  return jsonb_build_object('id', v_id,
    'warnings', to_jsonb(v_hard_warnings || v_notices));
end $$;

alter table biz.channels alter column created_at
  set default app.ppl_reference_created_at();
alter table biz.products alter column created_at
  set default app.ppl_reference_created_at();
alter table biz.tv_shows alter column created_at
  set default app.ppl_reference_created_at();
alter table biz.broadcast_slots alter column created_at
  set default app.ppl_reference_created_at();

create table biz.vendors (
  id bigint generated always as identity primary key,
  vendor_key text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint vendors_key_check
    check (vendor_key ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint vendors_key_unique unique (vendor_key)
);

create table biz.vendor_revisions (
  id bigint generated always as identity primary key,
  vendor_id bigint not null references biz.vendors(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.vendor_revisions(id) on delete restrict,
  name_ko text not null,
  vendor_type text not null,
  contact_note text,
  active boolean not null,
  source_ref text,
  confirmation_reason text not null,
  revision_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint vendor_revision_no_check check (revision_no > 0),
  constraint vendor_name_check check (
    name_ko=btrim(name_ko) and char_length(name_ko) between 1 and 120),
  constraint vendor_type_check check
    (vendor_type in ('broadcaster','producer','agency','other')),
  constraint vendor_contact_check check
    (contact_note is null or
     (contact_note=btrim(contact_note) and char_length(contact_note) between 1 and 500)),
  constraint vendor_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint vendor_confirmation_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500),
  constraint vendor_revision_reason_check check
    (revision_reason=btrim(revision_reason) and
     char_length(revision_reason) between 1 and 500),
  constraint vendor_revision_unique unique (vendor_id,revision_no),
  constraint vendor_parent_unique unique (supersedes_id)
);
create unique index vendor_one_root_idx
  on biz.vendor_revisions(vendor_id) where supersedes_id is null;

create table biz.ppl_choice_sets (
  id bigint generated always as identity primary key,
  choice_set_key text not null,
  vendor_id bigint not null references biz.vendors(id) on delete restrict,
  product_id bigint not null references biz.products(id) on delete restrict,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint choice_set_key_check
    check (choice_set_key ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint choice_set_key_unique unique (choice_set_key),
  constraint choice_set_vendor_pair unique (id,vendor_id)
);

create table biz.ppl_choice_set_revisions (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null references biz.ppl_choice_sets(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.ppl_choice_set_revisions(id) on delete restrict,
  title text not null,
  objective text not null,
  target_window_start timestamptz not null,
  target_window_end timestamptz not null,
  decision_deadline timestamptz,
  choice_set_budget_amount numeric(18,0),
  downside_limit_amount numeric(18,0),
  experimental_allowed boolean not null,
  target_audience_description text,
  source_ref text,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint choice_revision_no_check check (revision_no > 0),
  constraint choice_title_check check
    (title=btrim(title) and char_length(title) between 1 and 120),
  constraint choice_objective_check check
    (objective in ('direct_sales','brand_awareness','hybrid')),
  constraint choice_window_check check (target_window_end > target_window_start),
  constraint choice_deadline_check check
    (decision_deadline is null or decision_deadline <= target_window_end),
  constraint choice_budget_check check
    (choice_set_budget_amount is null or choice_set_budget_amount >= 0),
  constraint choice_downside_check check
    (downside_limit_amount is null or downside_limit_amount >= 0),
  constraint choice_audience_check check
    (target_audience_description is null or
     (target_audience_description=btrim(target_audience_description) and
      char_length(target_audience_description) between 1 and 1000)),
  constraint choice_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint choice_confirmation_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500),
  constraint choice_revision_unique unique(choice_set_id,revision_no),
  constraint choice_parent_unique unique(supersedes_id)
);
create unique index choice_one_root_idx
  on biz.ppl_choice_set_revisions(choice_set_id) where supersedes_id is null;

create table biz.ppl_choice_set_targets (
  id bigint generated always as identity primary key,
  choice_set_revision_id bigint not null
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  client_ref text not null,
  slot_id bigint references biz.broadcast_slots(id) on delete restrict,
  window_label text,
  weight numeric(9,8),
  primary_target boolean not null,
  commission_model_assumption text,
  source_ref text,
  confirmation_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint target_client_ref_check
    check (client_ref ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint target_slot_or_window_check check
    ((slot_id is not null and window_label is null and commission_model_assumption is null) or
     (slot_id is null and window_label is not null)),
  constraint target_window_label_check check
    (window_label is null or
     (window_label=btrim(window_label) and char_length(window_label) between 1 and 120)),
  constraint target_weight_check check (weight is null or (weight > 0 and weight <= 1)),
  constraint target_commission_check check
    (commission_model_assumption is null or commission_model_assumption in
      ('정률','반특','완특','직매입','반반특','정액')),
  constraint target_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint target_confirmation_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500),
  constraint target_client_ref_unique unique(choice_set_revision_id,client_ref)
);
create unique index target_one_primary_idx
  on biz.ppl_choice_set_targets(choice_set_revision_id) where primary_target;

create table biz.ppl_choice_set_events (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null references biz.ppl_choice_sets(id) on delete restrict,
  choice_set_revision_id bigint not null
    references biz.ppl_choice_set_revisions(id) on delete restrict,
  event_type text not null,
  related_offer_revision_id bigint,
  reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint choice_event_type_check check (event_type in
    ('opened','revised','evaluating','negotiating','awaiting_info','declined',
     'booked','expired','cancelled','reopened')),
  constraint choice_event_reason_check check
    (reason=btrim(reason) and char_length(reason) between 1 and 1000)
);
create index choice_events_current_idx
  on biz.ppl_choice_set_events(choice_set_id,created_at desc,id desc);

create table biz.ppl_offer_options (
  id bigint generated always as identity primary key,
  choice_set_id bigint not null,
  vendor_id bigint not null,
  option_key text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint option_choice_vendor_fk foreign key(choice_set_id,vendor_id)
    references biz.ppl_choice_sets(id,vendor_id) on delete restrict,
  constraint option_key_check check
    (option_key ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint option_key_unique unique(choice_set_id,option_key)
);

create table biz.ppl_offer_revisions (
  id bigint generated always as identity primary key,
  option_id bigint not null references biz.ppl_offer_options(id) on delete restrict,
  revision_no integer not null,
  supersedes_id bigint references biz.ppl_offer_revisions(id) on delete restrict,
  quote_expiry date,
  source_quoted_amount numeric(18,0),
  quoted_base_amount numeric(18,0),
  quote_vat_basis text not null,
  quoted_vat_amount numeric(18,0),
  nonrecoverable_vat_amount numeric(18,0),
  agency_fee numeric(18,0),
  production_cost numeric(18,0),
  other_cost numeric(18,0),
  currency text not null,
  state text not null,
  source_document_sha256 text,
  source_ref text,
  revision_reason text not null,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint offer_revision_no_check check (revision_no > 0),
  constraint offer_vat_basis_check check
    (quote_vat_basis in ('included','excluded','not_applicable','unknown')),
  constraint offer_currency_check check (currency='KRW'),
  constraint offer_state_check check
    (state in ('draft','confirmed','withdrawn','expired')),
  constraint offer_money_nonnegative_check check (
    (source_quoted_amount is null or source_quoted_amount >= 0) and
    (quoted_base_amount is null or quoted_base_amount >= 0) and
    (quoted_vat_amount is null or quoted_vat_amount >= 0) and
    (nonrecoverable_vat_amount is null or nonrecoverable_vat_amount >= 0) and
    (agency_fee is null or agency_fee >= 0) and
    (production_cost is null or production_cost >= 0) and
    (other_cost is null or other_cost >= 0)),
  constraint offer_nonrecoverable_vat_check check (
    nonrecoverable_vat_amount is null or quoted_vat_amount is null or
    nonrecoverable_vat_amount <= quoted_vat_amount),
  constraint offer_vat_tuple_check check (
    quote_vat_basis='unknown' or
    (quote_vat_basis='included' and source_quoted_amount is not null and
      quoted_base_amount is not null and quoted_vat_amount is not null and
      nonrecoverable_vat_amount is not null and
      source_quoted_amount=quoted_base_amount+quoted_vat_amount) or
    (quote_vat_basis='excluded' and source_quoted_amount is not null and
      quoted_base_amount is not null and quoted_vat_amount is not null and
      nonrecoverable_vat_amount is not null and
      source_quoted_amount=quoted_base_amount) or
    (quote_vat_basis='not_applicable' and source_quoted_amount is not null and
      quoted_base_amount is not null and quoted_vat_amount=0 and
      nonrecoverable_vat_amount=0 and source_quoted_amount=quoted_base_amount)),
  constraint offer_source_hash_check check
    (source_document_sha256 is null or source_document_sha256 ~ '^[0-9a-f]{64}$'),
  constraint offer_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint offer_revision_reason_check check
    (revision_reason=btrim(revision_reason) and
     char_length(revision_reason) between 1 and 500),
  constraint offer_revision_unique unique(option_id,revision_no),
  constraint offer_parent_unique unique(supersedes_id)
);
create unique index offer_one_root_idx
  on biz.ppl_offer_revisions(option_id) where supersedes_id is null;

create table biz.ppl_offer_deliverables (
  id bigint generated always as identity primary key,
  offer_revision_id bigint not null
    references biz.ppl_offer_revisions(id) on delete restrict,
  client_ref text not null,
  channel_id bigint not null references biz.channels(id) on delete restrict,
  program_id bigint references biz.tv_shows(id) on delete restrict,
  program_resolution text not null,
  program_title_raw text,
  program_resolution_reason text,
  proposed_air_start timestamptz not null,
  proposed_air_end timestamptz not null,
  placement_mode text not null,
  integration_level text not null,
  duration_seconds integer,
  exposure_count integer,
  product_used_by_cast boolean,
  brand_name_spoken boolean,
  close_up_guaranteed boolean,
  category_exclusivity text,
  replay_included boolean,
  ott_included boolean,
  online_clip_included boolean,
  clip_usage_rights text,
  make_good_terms text,
  cancellation_terms text,
  guarantee_text text,
  notes text,
  created_by uuid not null,
  created_at timestamptz not null default app.ppl_reference_created_at(),
  constraint deliverable_client_ref_check
    check (client_ref ~ '^[a-z][a-z0-9_-]{0,63}$'),
  constraint deliverable_program_check check (
    (program_resolution='canonical' and program_id is not null and
      program_title_raw is null and program_resolution_reason is null) or
    (program_resolution='keep_raw' and program_id is null and
      program_title_raw is not null and program_resolution_reason is not null and
      program_title_raw=btrim(program_title_raw) and
      char_length(program_title_raw) between 1 and 120 and
      program_resolution_reason=btrim(program_resolution_reason) and
      char_length(program_resolution_reason) between 1 and 500)),
  constraint deliverable_air_check check (proposed_air_end > proposed_air_start),
  constraint deliverable_placement_check check
    (placement_mode in ('studio','prerecorded','live_remote','package','other')),
  constraint deliverable_integration_check check
    (integration_level in ('mention','close_up','demonstration','storyline','other')),
  constraint deliverable_duration_check check
    (duration_seconds is null or duration_seconds between 1 and 86400),
  constraint deliverable_exposure_check check
    (exposure_count is null or exposure_count between 1 and 1000),
  constraint deliverable_optional_text_check check (
    (category_exclusivity is null or
      (category_exclusivity=btrim(category_exclusivity) and
       char_length(category_exclusivity) between 1 and 500)) and
    (clip_usage_rights is null or
      (clip_usage_rights=btrim(clip_usage_rights) and
       char_length(clip_usage_rights) between 1 and 500)) and
    (make_good_terms is null or
      (make_good_terms=btrim(make_good_terms) and
       char_length(make_good_terms) between 1 and 500)) and
    (cancellation_terms is null or
      (cancellation_terms=btrim(cancellation_terms) and
       char_length(cancellation_terms) between 1 and 500)) and
    (guarantee_text is null or
      (guarantee_text=btrim(guarantee_text) and
       char_length(guarantee_text) between 1 and 500)) and
    (notes is null or
      (notes=btrim(notes) and char_length(notes) between 1 and 500))),
  constraint deliverable_client_ref_unique unique(offer_revision_id,client_ref)
);

create table biz.ppl_offer_constraint_facts (
  id bigint generated always as identity primary key,
  offer_revision_id bigint not null
    references biz.ppl_offer_revisions(id) on delete restrict,
  constraint_code text not null,
  value text not null,
  scope_type text not null,
  target_id bigint references biz.ppl_choice_set_targets(id) on delete restrict,
  deliverable_id bigint references biz.ppl_offer_deliverables(id) on delete restrict,
  source_ref text,
  confirmation_reason text not null,
  confirmed_by uuid not null,
  confirmed_at timestamptz not null default app.ppl_reference_created_at(),
  constraint offer_constraint_code_check check (constraint_code in
    ('inventory_available','timing_operationally_usable','regulatory_approved',
     'target_audience_fit','price_promotion_compatible','competing_promotion_clear',
     'category_exclusivity_clear','required_deliverables_complete',
     'make_good_refund_adequate','outcome_measurable')),
  constraint offer_constraint_value_check check (value in ('pass','fail','unknown')),
  constraint offer_constraint_scope_check check (
    (scope_type='offer' and target_id is null and deliverable_id is null) or
    (scope_type='target' and target_id is not null and deliverable_id is null) or
    (scope_type='deliverable' and target_id is null and deliverable_id is not null)),
  constraint offer_constraint_source_ref_check check
    (source_ref is null or
     (source_ref=btrim(source_ref) and char_length(source_ref) between 1 and 500)),
  constraint offer_constraint_reason_check check
    (confirmation_reason=btrim(confirmation_reason) and
     char_length(confirmation_reason) between 1 and 500)
);
create unique index offer_constraint_scope_unique_idx
  on biz.ppl_offer_constraint_facts(
    offer_revision_id,constraint_code,scope_type,
    coalesce(target_id,deliverable_id,0)
  );

alter table biz.ppl_choice_set_events
  add constraint choice_event_offer_revision_fk
  foreign key(related_offer_revision_id)
  references biz.ppl_offer_revisions(id) on delete restrict;

create table app.command_receipts (
  actor uuid not null,
  operation text not null,
  request_id uuid not null,
  hash_contract text not null,
  payload_sha256 text not null,
  success_envelope jsonb not null,
  created_at timestamptz not null default transaction_timestamp(),
  primary key(actor,operation,request_id),
  constraint receipt_operation_check check (operation in
    ('create_ppl_vendor','revise_ppl_vendor','create_ppl_choice_set',
     'revise_ppl_choice_set','record_ppl_offer_revision',
     'record_ppl_manual_scenarios','create_ppl_formula_version',
     'approve_ppl_formula_version','create_ppl_risk_policy',
     'approve_ppl_risk_policy','activate_ppl_policy_pair',
     'record_ppl_initial_format_ruling',
     'seal_ppl_offer_evaluation','record_ppl_owner_decision',
     'approve_ppl_offer_import')),
  constraint receipt_hash_contract_check check (hash_contract='pg-jsonb-text-v1'),
  constraint receipt_payload_hash_check check (payload_sha256 ~ '^[0-9a-f]{64}$'),
  constraint receipt_envelope_check check (
    success_envelope->>'schema_version'='1' and
    success_envelope->>'request_id'=request_id::text and
    success_envelope->'replayed'='false'::jsonb and
    jsonb_typeof(success_envelope->'data')='object' and
    jsonb_typeof(success_envelope->'warnings')='array')
);
alter table app.command_receipts enable row level security;
revoke all on app.command_receipts from public, anon, authenticated;
create function biz.ppl_block_mutation() returns trigger
language plpgsql as $$
begin
  raise exception using errcode='P0001',
    message='PPL_APPEND_ONLY: forbidden: append a new revision instead';
end $$;
revoke execute on function biz.ppl_block_mutation() from public, anon, authenticated;

create function biz.enforce_vendor_revision_chain() returns trigger
language plpgsql as $$
declare p biz.vendor_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no <> 1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.vendor_revisions where id=new.supersedes_id for key share;
    if p.vendor_id <> new.vendor_id or new.revision_no <> p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create function biz.enforce_choice_revision_chain() returns trigger
language plpgsql as $$
declare p biz.ppl_choice_set_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no <> 1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.ppl_choice_set_revisions
     where id=new.supersedes_id for key share;
    if p.choice_set_id <> new.choice_set_id or new.revision_no <> p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create function biz.enforce_offer_revision_chain() returns trigger
language plpgsql as $$
declare p biz.ppl_offer_revisions%rowtype;
begin
  if new.supersedes_id is null then
    if new.revision_no <> 1 then raise exception 'PPL_REVISION_SEQUENCE'; end if;
  else
    select * into strict p from biz.ppl_offer_revisions
     where id=new.supersedes_id for key share;
    if p.option_id <> new.option_id or new.revision_no <> p.revision_no+1 then
      raise exception 'PPL_REVISION_SEQUENCE';
    end if;
  end if;
  return new;
end $$;

create trigger vendor_revision_chain before insert on biz.vendor_revisions
for each row execute function biz.enforce_vendor_revision_chain();
create trigger choice_revision_chain before insert on biz.ppl_choice_set_revisions
for each row execute function biz.enforce_choice_revision_chain();
create trigger offer_revision_chain before insert on biz.ppl_offer_revisions
for each row execute function biz.enforce_offer_revision_chain();

create function biz.enforce_target_set() returns trigger
language plpgsql as $$
declare n integer; weighted integer; total numeric(9,8);
begin
  select count(*),count(weight),coalesce(sum(weight),0)
    into n,weighted,total
    from biz.ppl_choice_set_targets
   where choice_set_revision_id=new.choice_set_revision_id;
  if n > 20 or (weighted not in (0,n)) or (weighted=n and total<>1) then
    raise exception 'PPL_INVALID_TARGET_SET';
  end if;
  return null;
end $$;
create constraint trigger target_set_valid
after insert on biz.ppl_choice_set_targets deferrable initially deferred
for each row execute function biz.enforce_target_set();

create function biz.enforce_constraint_scope_identity() returns trigger
language plpgsql
set search_path=biz,app,pg_catalog,pg_temp as $$
declare target_choice bigint; offer_choice bigint; deliverable_offer bigint;
begin
  select o.choice_set_id into offer_choice
    from biz.ppl_offer_revisions r join biz.ppl_offer_options o on o.id=r.option_id
   where r.id=new.offer_revision_id;
  if new.scope_type='target' then
    select c.choice_set_id into target_choice
      from biz.ppl_choice_set_targets t
      join biz.ppl_choice_set_revisions c on c.id=t.choice_set_revision_id
     where t.id=new.target_id;
    if target_choice is distinct from offer_choice then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','대상이 제안의 선택 묶음에 속하지 않습니다.',
        '/body/constraint_facts/target_id');
    end if;
  elsif new.scope_type='deliverable' then
    select offer_revision_id into deliverable_offer
      from biz.ppl_offer_deliverables where id=new.deliverable_id;
    if deliverable_offer is distinct from new.offer_revision_id then
      perform app.raise_ppl_error(
        'PPL_SCOPE_MISMATCH','제공 항목이 제안 개정에 속하지 않습니다.',
        '/body/constraint_facts/deliverable_client_ref');
    end if;
  end if;
  return new;
end $$;
create trigger offer_constraint_scope_identity
before insert on biz.ppl_offer_constraint_facts
for each row execute function biz.enforce_constraint_scope_identity();

create function biz.enforce_choice_event_scope_identity() returns trigger
language plpgsql
set search_path=biz,app,pg_catalog,pg_temp as $$
begin
  if not exists(
    select 1 from biz.ppl_choice_set_revisions r
     where r.id=new.choice_set_revision_id
       and r.choice_set_id=new.choice_set_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','선택 개정이 선택 묶음에 속하지 않습니다.',
      '/body/choice_set_revision_id');
  end if;
  if new.related_offer_revision_id is not null and not exists(
    select 1 from biz.ppl_offer_revisions r
    join biz.ppl_offer_options o on o.id=r.option_id
     where r.id=new.related_offer_revision_id
       and o.choice_set_id=new.choice_set_id) then
    perform app.raise_ppl_error(
      'PPL_SCOPE_MISMATCH','관련 제안이 선택 묶음에 속하지 않습니다.',
      '/body/related_offer_revision_id');
  end if;
  return new;
end $$;
create trigger choice_event_scope_identity
before insert on biz.ppl_choice_set_events
for each row execute function biz.enforce_choice_event_scope_identity();

create view biz.vendor_heads with (security_invoker=true) as
select r.* from biz.vendor_revisions r
where not exists (select 1 from biz.vendor_revisions s where s.supersedes_id=r.id);
create view biz.ppl_choice_set_heads with (security_invoker=true) as
select r.* from biz.ppl_choice_set_revisions r
where not exists (select 1 from biz.ppl_choice_set_revisions s where s.supersedes_id=r.id);
create view biz.ppl_offer_heads with (security_invoker=true) as
select r.* from biz.ppl_offer_revisions r
where not exists (select 1 from biz.ppl_offer_revisions s where s.supersedes_id=r.id);

do $$
declare t text;
begin
  foreach t in array array[
    'vendors','vendor_revisions','ppl_choice_sets','ppl_choice_set_revisions',
    'ppl_choice_set_targets','ppl_choice_set_events','ppl_offer_options',
    'ppl_offer_revisions','ppl_offer_deliverables','ppl_offer_constraint_facts'
  ] loop
    execute format('alter table biz.%I enable row level security',t);
    execute format(
      'create policy read_active_member on biz.%I for select to authenticated using (app.is_active_member())',t);
    execute format('grant select on biz.%I to authenticated',t);
    execute format('revoke insert,update,delete,truncate on biz.%I from authenticated,anon,public',t);
    execute format(
      'create trigger %I before update or delete on biz.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on biz.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

do $$
declare t text;
begin
  foreach t in array array[
    'channels','products','tv_shows','broadcast_slots'
  ] loop
    execute format(
      'create trigger %I before update or delete on biz.%I for each row execute function biz.ppl_block_mutation()',
      t||'_immutable',t);
    execute format(
      'create trigger %I before truncate on biz.%I for each statement execute function biz.ppl_block_mutation()',
      t||'_no_truncate',t);
  end loop;
end $$;

create trigger command_receipts_immutable before update or delete on app.command_receipts
for each row execute function biz.ppl_block_mutation();
create trigger command_receipts_no_truncate before truncate on app.command_receipts
for each statement execute function biz.ppl_block_mutation();
grant select on biz.vendor_heads,biz.ppl_choice_set_heads,biz.ppl_offer_heads to authenticated;
revoke all on all functions in schema app from public,anon,authenticated;
revoke all on function biz.enforce_vendor_revision_chain(),
  biz.enforce_choice_revision_chain(),biz.enforce_offer_revision_chain(),
  biz.enforce_target_set(),biz.enforce_constraint_scope_identity(),
  biz.enforce_choice_event_scope_identity()
  from public,anon,authenticated;
grant execute on function app.is_active_member(),app.is_active_owner()
  to authenticated;
