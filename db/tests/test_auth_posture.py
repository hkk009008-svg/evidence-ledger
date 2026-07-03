"""Pins the auth security posture against the local Supabase stack.

This is a smoke test, not a DB test: it hits the running GoTrue API at
http://127.0.0.1:54321 rather than using the `db` fixture. It exists to catch
the regression from ea1aec7, where `[auth.email] enable_signup = false` in
supabase/config.toml was set to satisfy a "no self-signup" finding — but the
Supabase CLI maps that key to GOTRUE_EXTERNAL_EMAIL_ENABLED, which disables the
ENTIRE email provider (including password login: 422 email_provider_disabled),
not just signup. Self-signup is independently blocked by the top-level
`[auth] enable_signup = false` (GOTRUE_DISABLE_SIGNUP=true).

The two probes below deliberately do NOT depend on seeded users existing: any
`supabase db reset` wipes auth.users, and users are reseeded manually via
scripts/seed_users.sh. Both probes use inputs guaranteed to fail auth, and
assert on the *error code* the server returns, which distinguishes a healthy
posture (provider on, signup off) from the regression.
"""
import json
import urllib.error
import urllib.request

# Local Supabase stack. The anon key is the standard, publicly documented local
# demo key baked into every `supabase start` — it is NOT a secret and is safe to
# hardcode for local-only tests. conftest.py has no key helper (it talks to
# Postgres directly), so a commented module-level constant is the convention here.
AUTH_URL = "http://127.0.0.1:54321"
ANON_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJpc3MiOiJzdXBhYmFzZS1kZW1vIiwicm9sZSI6ImFub24iLCJleHAiOjE5ODM4MTI5OTZ9."
    "CRXP1A7WOeoJeXxjNni43kdQwgnWNReilDMblYTn_I0"
)


def _post_json(path, payload):
    """POST JSON to the local auth API; return (status_code, decoded_body dict).

    GoTrue returns its structured error body (with error_code) on 4xx, so we
    must read the body off HTTPError rather than letting urllib raise blindly.
    """
    req = urllib.request.Request(
        f"{AUTH_URL}{path}",
        data=json.dumps(payload).encode(),
        headers={"apikey": ANON_KEY, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_email_provider_is_enabled_password_login_reachable():
    """Probe 1 — the email provider must be ON so seeded users can log in.

    We send a nonexistent user + wrong password. A healthy provider gets far
    enough to check credentials and returns `invalid_credentials`. The
    regression short-circuits earlier with `email_provider_disabled`, before any
    credential check — that is the exact failure we are pinning against.
    """
    status, body = _post_json(
        "/auth/v1/token?grant_type=password",
        {"email": "nobody-smoke-probe@evidence-ledger.invalid",
         "password": "definitely-the-wrong-password"},
    )
    error_code = body.get("error_code")
    assert error_code != "email_provider_disabled", (
        "Email provider is DISABLED — password login is broken (GOTRUE returned "
        f"email_provider_disabled, status {status}). This is the ea1aec7 regression: "
        "set `[auth.email] enable_signup = true` in supabase/config.toml. The CLI maps "
        "that key to GOTRUE_EXTERNAL_EMAIL_ENABLED, so `false` kills the whole email "
        "provider, not just signup. Restart the stack after fixing."
    )
    assert error_code == "invalid_credentials", (
        "Expected error_code 'invalid_credentials' from a wrong-password login "
        f"(proving the provider is on and credentials were checked); got {error_code!r} "
        f"with status {status}. Full body: {body!r}"
    )


def test_self_signup_is_disabled():
    """Probe 2 — self-signup must stay OFF (Codex security posture).

    A fresh fake email + valid-length password must be rejected with
    `signup_disabled`, enforced by `[auth] enable_signup = false`
    (GOTRUE_DISABLE_SIGNUP=true).
    """
    status, body = _post_json(
        "/auth/v1/signup",
        {"email": "fresh-smoke-probe-abc@evidence-ledger.invalid",
         "password": "a-valid-length-password-123"},
    )
    error_code = body.get("error_code")
    assert error_code == "signup_disabled", (
        "Self-signup is NOT blocked — the security posture regressed. Expected "
        f"error_code 'signup_disabled' from POST /auth/v1/signup; got {error_code!r} "
        f"with status {status}. Ensure `[auth] enable_signup = false` "
        f"(GOTRUE_DISABLE_SIGNUP=true) in supabase/config.toml. Full body: {body!r}"
    )
