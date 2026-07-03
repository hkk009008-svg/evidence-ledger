#!/usr/bin/env bash
# Creates the two local users via the GoTrue admin API (local stack only).
# Usage: scripts/seed_users.sh <password1> <password2>
set -euo pipefail
SERVICE_KEY=$(supabase status --output json | python3 -c "import sys,json;print(json.load(sys.stdin)['SERVICE_ROLE_KEY'])")
for arg in "user1@evidence-ledger.local:${1:?password1 required}" \
           "user2@evidence-ledger.local:${2:?password2 required}"; do
  EMAIL="${arg%%:*}"; PASS="${arg#*:}"
  curl -sf -X POST "http://127.0.0.1:54321/auth/v1/admin/users" \
    -H "apikey: ${SERVICE_KEY}" -H "Authorization: Bearer ${SERVICE_KEY}" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${EMAIL}\",\"password\":\"${PASS}\",\"email_confirm\":true}" \
    | python3 -c "import sys,json;print('created:', json.load(sys.stdin)['email'])"
done
