# scripts/configure_ppl_decision_policy.py
from __future__ import annotations

import argparse
import getpass
import ipaddress
import json
import os
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


def _read(path: Path) -> dict:
    try:
        value = json.loads(
            path.read_text(encoding="utf-8"),
            parse_constant=lambda _value: (_ for _ in ()).throw(ValueError()),
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        raise SystemExit("policy input is unreadable") from None
    expected = {"mode","formula","risk","formula_version_id","risk_policy_id",
                "formula_rule_set_sha256","risk_policy_sha256",
                "expected_activation_id","approval_reason","activation_reason"}
    if not isinstance(value, dict) or set(value) != expected:
        raise SystemExit("invalid policy input keys")
    if value["mode"] not in {"create_and_approve","approve_and_activate"}:
        raise SystemExit("invalid policy mode")
    return value


def _command(body: dict, expected_head_id: int | None) -> dict:
    return {"schema_version": 1, "request_id": str(uuid.uuid4()),
            "expected_head_id": expected_head_id, "body": body}


def _validated_origin(base: str) -> str:
    if (not isinstance(base, str) or not base or base != base.strip() or
            "\\" in base or "?" in base or "#" in base or
            any(character.isspace() or
                unicodedata.category(character) in {"Cc", "Cf"}
                for character in base)):
        raise SystemExit("invalid Supabase origin")
    try:
        parts = urllib.parse.urlsplit(base)
        port = parts.port
        hostname = parts.hostname
        username = parts.username
        password = parts.password
    except (TypeError, ValueError):
        raise SystemExit("invalid Supabase origin") from None
    if (parts.scheme not in {"http", "https"} or not parts.netloc or
            parts.netloc.endswith(":") or
            not hostname or username is not None or password is not None or
            parts.path not in {"", "/"} or parts.query or parts.fragment):
        raise SystemExit("invalid Supabase origin")
    if port is not None and not 1 <= port <= 65535:
        raise SystemExit("invalid Supabase origin")
    if parts.scheme == "http":
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            raise SystemExit("invalid Supabase origin") from None
        if not address.is_loopback:
            raise SystemExit("invalid Supabase origin")
    return f"{parts.scheme}://{parts.netloc}"


class _RedirectRejected(Exception):
    pass


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise _RedirectRejected


def _http_opener():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _RejectRedirects(),
    )


def _rpc(base: str, token: str, operation: str, command: dict) -> dict:
    origin = _validated_origin(base)
    anon_key = os.environ.get("PPL_SUPABASE_ANON_KEY")
    if not anon_key:
        raise SystemExit("PPL_SUPABASE_ANON_KEY is required")
    request = urllib.request.Request(
        origin + "/rest/v1/rpc/" + operation,
        data=json.dumps({"p_command": command}, ensure_ascii=False,
                        sort_keys=True, separators=(",", ":")).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + token, "apikey": anon_key,
                 "Content-Type": "application/json"})
    try:
        with _http_opener().open(request, timeout=30) as response:
            raw = response.read(1_048_577)
            if len(raw) > 1_048_576:
                raise SystemExit("policy RPC response is too large")
            envelope = json.loads(raw.decode("utf-8"))
    except _RedirectRejected:
        raise SystemExit("policy RPC redirect is forbidden") from None
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"policy RPC failed: HTTP {exc.code}") from None
    except (urllib.error.URLError, UnicodeDecodeError, json.JSONDecodeError):
        raise SystemExit("policy RPC returned an unreadable response") from None
    if (not isinstance(envelope, dict) or set(envelope) != {
            "schema_version","request_id","replayed","data","warnings"} or
            envelope["schema_version"] != 1 or
            envelope["request_id"] != command["request_id"] or
            not isinstance(envelope["replayed"], bool) or
            not isinstance(envelope["data"], dict) or
            not isinstance(envelope["warnings"], list) or
            any(not isinstance(warning, dict) or set(warning) != {
                    "code", "field", "message_ko"}
                for warning in envelope["warnings"]) or
            envelope["warnings"] != sorted(
                envelope["warnings"],
                key=lambda item: (
                    item["code"], item["field"] or "", item["message_ko"]
                ))):
        raise SystemExit("invalid policy RPC envelope")
    return envelope["data"]


def _sha(value, key: str) -> str:
    digest = value.get(key)
    if (not isinstance(digest, str) or len(digest) != 64 or
            any(ch not in "0123456789abcdef" for ch in digest)):
        raise SystemExit("invalid policy digest")
    return digest


def _expect_hash(value: dict, key: str, expected: str, label: str) -> None:
    if _sha(value, key) != expected:
        raise SystemExit(f"{label} digest mismatch")


def _formula_scenario_contract(value: dict) -> tuple[str, str, int]:
    if not isinstance(value, dict):
        raise SystemExit("formula must be an object")
    mode = value.get("scenario_mode")
    method = value.get("counterfactual_method")
    scale = value.get("scenario_input_scale")
    if mode not in {"target_lines", "direct_campaign_contribution"}:
        raise SystemExit("invalid formula scenario mode")
    if method not in {
            "owner_manual_without_ppl", "matched_internal",
            "pre_post_window", "other_owner_approved"}:
        raise SystemExit("invalid formula counterfactual method")
    if isinstance(scale, bool) or not isinstance(scale, int) or not 0 <= scale <= 12:
        raise SystemExit("invalid formula scenario input scale")
    return mode, method, scale


def _formula_result(value: dict, expected: tuple[str, str, int]) -> None:
    if set(value) != {
            "formula_version_id", "version_label", "scenario_mode",
            "counterfactual_method", "scenario_input_scale",
            "rule_set_sha256", "formula_rule_ids"}:
        raise SystemExit("invalid formula create result keys")
    actual = (value["scenario_mode"], value["counterfactual_method"],
              value["scenario_input_scale"])
    if actual != expected:
        raise SystemExit("formula scenario contract mismatch")


def _exact_result(value: dict, keys: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != keys:
        raise SystemExit(f"invalid {label} result keys")


def run(value: dict, base: str, token: str) -> dict:
    if value["mode"] == "create_and_approve":
        if value["formula"] is None or value["risk"] is None or any(
                value[key] is not None for key in (
                    "formula_version_id","risk_policy_id",
                    "expected_activation_id")):
            raise SystemExit("create mode fields are inconsistent")
        # Both owner packets independently pin these reviewed expected
        # digests. Validate them before any RPC, then compare both server
        # create responses before the first approval mutation.
        formula_hash = _sha(value, "formula_rule_set_sha256")
        risk_hash = _sha(value, "risk_policy_sha256")
        expected_scenario = _formula_scenario_contract(value["formula"])
        formula = _rpc(base, token, "create_ppl_formula_version",
                       _command(value["formula"], None))
        _formula_result(formula, expected_scenario)
        _expect_hash(
            formula, "rule_set_sha256", formula_hash, "formula create",
        )
        risk = _rpc(base, token, "create_ppl_risk_policy",
                    _command(value["risk"], None))
        _exact_result(risk, {
            "risk_policy_id", "version_label", "policy_sha256"
        }, "risk create")
        _expect_hash(risk, "policy_sha256", risk_hash, "risk create")
        formula_id = formula["formula_version_id"]
        risk_id = risk["risk_policy_id"]
        formula_approval = _rpc(base, token, "approve_ppl_formula_version", _command({
            "formula_version_id": formula_id, "rule_set_sha256": formula_hash,
            "approval_reason": value["approval_reason"]}, formula_id))
        _exact_result(formula_approval, {
            "formula_version_id", "formula_approval_id", "rule_set_sha256",
            "distinct_active_owner_approval_count"
        }, "formula approval")
        _expect_hash(
            formula_approval, "rule_set_sha256", formula_hash,
            "formula approval",
        )
        risk_approval = _rpc(base, token, "approve_ppl_risk_policy", _command({
            "risk_policy_id": risk_id, "policy_sha256": risk_hash,
            "approval_reason": value["approval_reason"]}, risk_id))
        _exact_result(risk_approval, {
            "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
            "distinct_active_owner_approval_count"
        }, "risk approval")
        _expect_hash(
            risk_approval, "policy_sha256", risk_hash, "risk approval",
        )
        return {"mode":"first_owner_complete","formula_version_id":formula_id,
                "risk_policy_id":risk_id}
    if value["formula"] is not None or value["risk"] is not None or any(
            value[key] is None for key in (
                "formula_version_id","risk_policy_id",
                "formula_rule_set_sha256","risk_policy_sha256")):
        raise SystemExit("activation mode fields are inconsistent")
    formula_id = value["formula_version_id"]; risk_id = value["risk_policy_id"]
    formula_hash = _sha(value, "formula_rule_set_sha256")
    risk_hash = _sha(value, "risk_policy_sha256")
    f_approval = _rpc(base, token, "approve_ppl_formula_version", _command({
        "formula_version_id":formula_id,"rule_set_sha256":formula_hash,
        "approval_reason":value["approval_reason"]},formula_id))
    _exact_result(f_approval, {
        "formula_version_id", "formula_approval_id", "rule_set_sha256",
        "distinct_active_owner_approval_count"
    }, "formula approval")
    _expect_hash(
        f_approval, "rule_set_sha256", formula_hash, "formula approval",
    )
    r_approval = _rpc(base, token, "approve_ppl_risk_policy", _command({
        "risk_policy_id":risk_id,"policy_sha256":risk_hash,
        "approval_reason":value["approval_reason"]},risk_id))
    _exact_result(r_approval, {
        "risk_policy_id", "risk_policy_approval_id", "policy_sha256",
        "distinct_active_owner_approval_count"
    }, "risk approval")
    _expect_hash(r_approval, "policy_sha256", risk_hash, "risk approval")
    if (f_approval.get("distinct_active_owner_approval_count") != 2 or
            r_approval.get("distinct_active_owner_approval_count") != 2):
        raise SystemExit("two distinct active-owner approvals are required")
    activation = _rpc(base, token, "activate_ppl_policy_pair", _command({
        "formula_version_id":formula_id,"risk_policy_id":risk_id,
        "formula_rule_set_sha256":formula_hash,"risk_policy_sha256":risk_hash,
        "activation_reason":value["activation_reason"]},
        value["expected_activation_id"]))
    _exact_result(activation, {
        "policy_activation_id", "supersedes_activation_id",
        "formula_version_id", "risk_policy_id", "activated_at"
    }, "activation")
    return {"mode":"activated","formula_version_id":formula_id,
            "risk_policy_id":risk_id,
            "policy_activation_id":activation["policy_activation_id"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--supabase-url", required=True)
    args = parser.parse_args(argv)
    value = _read(args.input)
    token = os.environ.get("PPL_OWNER_ACCESS_TOKEN") or getpass.getpass(
        "Owner access token: ")
    if not token:
        raise SystemExit("owner access token is required")
    print(json.dumps(run(value,args.supabase_url,token),sort_keys=True,
                     separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
