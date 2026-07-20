#!/usr/bin/env bash
# Provision exactly two fixed local owners. Never use against a remote project.
# Usage: scripts/seed_users.sh <password1> <password2>
set -euo pipefail
set +x
umask 077

if [[ $# -ne 2 || -z "$1" || -z "$2" ]]; then
  printf '%s\n' 'usage: scripts/seed_users.sh <password1> <password2>' >&2
  exit 64
fi

readonly API_URL='http://127.0.0.1:54321'
readonly DB_URL='postgresql://postgres:postgres@127.0.0.1:54322/postgres'
readonly EMAIL1='user1@evidence-ledger.local'
readonly EMAIL2='user2@evidence-ledger.local'
readonly PASSWORD1=$1
readonly PASSWORD2=$2

TMP_DIR=$(mktemp -d)
cleanup() {
  rm -f "$TMP_DIR/list.json" "$TMP_DIR/create.json" "$TMP_DIR/auth.headers"
  rmdir "$TMP_DIR"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

SERVICE_KEY=$(
  supabase status --output json |
    python3 -c 'import json,sys; value=json.load(sys.stdin).get("SERVICE_ROLE_KEY"); sys.stdout.write(value if isinstance(value,str) else "")'
)
if [[ -z "$SERVICE_KEY" ]]; then
  printf '%s\n' 'local Supabase service role key unavailable' >&2
  exit 1
fi
readonly AUTH_HEADERS="$TMP_DIR/auth.headers"
printf 'apikey: %s\nAuthorization: Bearer %s\n' \
  "$SERVICE_KEY" "$SERVICE_KEY" >"$AUTH_HEADERS"

parse_list_page() {
  local email=$1
  local response_file=$2
  python3 - "$email" "$response_file" <<'PY'
import json
import sys
import uuid

email, path = sys.argv[1:]
with open(path, encoding="utf-8") as handle:
    payload = json.load(handle)
users = payload.get("users")
if not isinstance(users, list):
    raise SystemExit("invalid local Admin API list response")
matches = [user for user in users if user.get("email") == email]
if len(matches) > 1:
    raise SystemExit("duplicate fixed local email in Admin API response")
canonical = ""
if matches:
    raw = matches[0].get("id")
    try:
        canonical = str(uuid.UUID(raw))
    except (AttributeError, TypeError, ValueError):
        raise SystemExit("invalid local Admin API user UUID")
    if raw != canonical:
        raise SystemExit("noncanonical local Admin API user UUID")
sys.stdout.write(f"{len(users)}\t{canonical}")
PY
}

parse_created_uuid() {
  local email=$1
  local response_file=$2
  python3 - "$email" "$response_file" <<'PY'
import json
import sys
import uuid

email, path = sys.argv[1:]
with open(path, encoding="utf-8") as handle:
    payload = json.load(handle)
if payload.get("email") != email:
    raise SystemExit("local Admin API create response email mismatch")
raw = payload.get("id")
try:
    canonical = str(uuid.UUID(raw))
except (AttributeError, TypeError, ValueError):
    raise SystemExit("invalid local Admin API create UUID")
if raw != canonical:
    raise SystemExit("noncanonical local Admin API create UUID")
sys.stdout.write(canonical)
PY
}

lookup_uuid() {
  local email=$1
  local page=1
  local status page_result page_count page_uuid
  local found_uuid=''

  while :; do
    if ! status=$(curl --disable --noproxy '*' --silent --show-error \
      --output "$TMP_DIR/list.json" --write-out '%{http_code}' \
      --request GET "$API_URL/auth/v1/admin/users?page=$page&per_page=1000" \
      --header "@$AUTH_HEADERS"); then
      printf '%s\n' 'local Admin API user list request failed' >&2
      return 1
    fi
    if [[ "$status" != '200' ]]; then
      printf '%s\n' 'local Admin API user list failed' >&2
      return 1
    fi

    if ! page_result=$(parse_list_page "$email" "$TMP_DIR/list.json"); then
      return 1
    fi
    page_count=${page_result%%$'\t'*}
    page_uuid=${page_result#*$'\t'}
    if [[ -n "$page_uuid" ]]; then
      if [[ -n "$found_uuid" ]]; then
        printf '%s\n' 'duplicate fixed local email across Admin API pages' >&2
        return 1
      fi
      found_uuid=$page_uuid
    fi
    if [[ $page_count -lt 1000 ]]; then
      break
    fi
    page=$((page + 1))
  done
  if [[ -n "$found_uuid" ]]; then
    printf '%s' "$found_uuid"
    return 0
  fi
  return 3
}

lookup_or_create_uuid() {
  local email=$1
  local password=$2
  local status uuid_value lookup_status

  if uuid_value=$(lookup_uuid "$email"); then
    printf '%s' "$uuid_value"
    return 0
  else
    lookup_status=$?
    if [[ $lookup_status -ne 3 ]]; then
      exit "$lookup_status"
    fi
  fi

  if ! status=$(
    printf '%s\0%s\0' "$email" "$password" |
      python3 -c 'import json,sys; email,password=sys.stdin.buffer.read().split(b"\0")[:2]; sys.stdout.write(json.dumps({"email":email.decode(),"password":password.decode(),"email_confirm":True},ensure_ascii=False))' |
      curl --disable --noproxy '*' --silent --show-error \
        --output "$TMP_DIR/create.json" --write-out '%{http_code}' \
        --request POST "$API_URL/auth/v1/admin/users" \
        --header "@$AUTH_HEADERS" \
        --header 'Content-Type: application/json' \
        --data-binary @-
  ); then
    status=''
  fi
  if [[ "$status" != '200' && "$status" != '201' ]]; then
    if uuid_value=$(lookup_uuid "$email"); then
      printf '%s' "$uuid_value"
      return 0
    fi
    printf '%s\n' 'local Admin API user create failed' >&2
    exit 1
  fi
  parse_created_uuid "$email" "$TMP_DIR/create.json"
}

USER1_UUID=$(lookup_or_create_uuid "$EMAIL1" "$PASSWORD1")
USER2_UUID=$(lookup_or_create_uuid "$EMAIL2" "$PASSWORD2")
if [[ "$USER1_UUID" == "$USER2_UUID" ]]; then
  printf '%s\n' 'fixed local emails resolved to the same UUID' >&2
  exit 1
fi

psql "$DB_URL" --no-psqlrc --quiet --set=ON_ERROR_STOP=1 \
  --set=VERBOSITY=terse \
  --set=user1_uuid="$USER1_UUID" --set=user2_uuid="$USER2_UUID" \
  >/dev/null <<'SQL'
begin;
select pg_advisory_xact_lock(hashtextextended('app.members.active_limit',0));
select set_config('app.seed_user1_uuid', :'user1_uuid', true);
select set_config('app.seed_user2_uuid', :'user2_uuid', true);
insert into app.members(user_id,role,active,created_by)
values (:'user1_uuid'::uuid,'owner',true,:'user1_uuid'::uuid),
       (:'user2_uuid'::uuid,'owner',true,:'user1_uuid'::uuid)
on conflict (user_id) do update
set role='owner', active=true, revoked_at=null, revoked_by=null;
do $members$
begin
  if (select count(*) from app.members where active) <> 2 then
    raise exception using errcode='P0001', message='PPL_ACTIVE_MEMBER_COUNT';
  end if;
  if (select count(*) from app.members
       where active and role='owner'
         and user_id in (
           current_setting('app.seed_user1_uuid')::uuid,
           current_setting('app.seed_user2_uuid')::uuid
         )) <> 2 then
    raise exception using errcode='P0001', message='PPL_LOCAL_OWNER_MISMATCH';
  end if;
end
$members$;
commit;
SQL

printf '%s\n' 'local owners ready: 2'
