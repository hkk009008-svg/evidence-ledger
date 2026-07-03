-- migration 9: alias validation trigger (T14 owner gate item 2, 2026-07-04)
-- biz.entity_aliases.entity_id is polymorphic over 4 entity tables and carries
-- no FK — an orphaned alias silently resolves to a dangling id. Owner decision:
-- fail-loud validation trigger. Static CASE over the CHECK-constrained
-- entity_type values (20260702000200: channel|product|tv_show|producer) —
-- no dynamic SQL, nothing injectable.
create or replace function biz.validate_alias_target() returns trigger
language plpgsql as $$
declare
  v_exists boolean;
begin
  case new.entity_type
    when 'channel'  then select exists (select 1 from biz.channels  where id = new.entity_id) into v_exists;
    when 'product'  then select exists (select 1 from biz.products  where id = new.entity_id) into v_exists;
    when 'tv_show'  then select exists (select 1 from biz.tv_shows  where id = new.entity_id) into v_exists;
    when 'producer' then select exists (select 1 from biz.producers where id = new.entity_id) into v_exists;
    else
      -- unreachable while the CHECK constraint holds — the fence exists so a
      -- future migration that widens the CHECK without teaching this trigger
      -- the new type fails loud instead of skipping validation. BEFORE-row
      -- triggers fire before CHECK constraints, so raise the same class the
      -- CHECK would (check_violation) to keep one contract for callers.
      raise exception '미확인 entity_type: % (별칭 %)', new.entity_type, new.alias
        using errcode = 'check_violation';
  end case;

  if not v_exists then
    raise exception '미확인 별칭 대상: entity_type=%, entity_id=% — 별칭 ''%'' 이(가) 존재하지 않는 대상을 가리킴 (merge checklist에 추가 필요)',
      new.entity_type, new.entity_id, new.alias;
  end if;
  return new;
end $$;

create trigger entity_aliases_validate_target
  before insert or update on biz.entity_aliases
  for each row execute function biz.validate_alias_target();
