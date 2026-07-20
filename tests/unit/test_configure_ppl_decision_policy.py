# tests/unit/test_configure_ppl_decision_policy.py
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import threading
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/configure_ppl_decision_policy.py"
SPEC = importlib.util.spec_from_file_location("configure_policy", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(MODULE)


def value(mode="create_and_approve"):
    return {"mode":mode,"formula":{
                "scenario_mode":"target_lines",
                "counterfactual_method":"owner_manual_without_ppl",
                "scenario_input_scale":6,
            } if mode.startswith("create") else None,
            "risk":{} if mode.startswith("create") else None,
            "formula_version_id":None if mode.startswith("create") else 1,
            "risk_policy_id":None if mode.startswith("create") else 2,
            "formula_rule_set_sha256":"a"*64,
            "risk_policy_sha256":"b"*64,
            "expected_activation_id":None,"approval_reason":"synthetic approval",
            "activation_reason":"synthetic activation"}


def test_main_rejects_missing_owner_token_before_operation(
        monkeypatch, tmp_path):
    path = tmp_path / "private-policy.json"
    path.write_text(json.dumps(value()), encoding="utf-8")
    monkeypatch.delenv("PPL_OWNER_ACCESS_TOKEN", raising=False)
    monkeypatch.setattr(MODULE.getpass, "getpass", lambda _prompt: "")
    monkeypatch.setattr(
        MODULE, "run",
        lambda *_args, **_kwargs: pytest.fail("operation must not start"),
    )
    with pytest.raises(SystemExit, match="owner access token is required"):
        MODULE.main([
            "--input", str(path),
            "--supabase-url", "https://example.invalid",
        ])


def test_first_owner_sequence_and_no_secret_in_payload(monkeypatch):
    calls=[]
    replies=[{"formula_version_id":1,"version_label":"formula_synthetic",
              "scenario_mode":"target_lines",
              "counterfactual_method":"owner_manual_without_ppl",
              "scenario_input_scale":6,"rule_set_sha256":"a"*64,
              "formula_rule_ids":[10]},
             {"risk_policy_id":2,"version_label":"risk_synthetic",
              "policy_sha256":"b"*64},
             {"formula_version_id":1,"formula_approval_id":11,
              "rule_set_sha256":"a"*64,
              "distinct_active_owner_approval_count":1},
             {"risk_policy_id":2,"risk_policy_approval_id":12,
              "policy_sha256":"b"*64,
              "distinct_active_owner_approval_count":1}]
    monkeypatch.setattr(MODULE,"_rpc",lambda base,token,op,command:
                        (calls.append((op,command)) or replies.pop(0)))
    result=MODULE.run(value(),"https://example.invalid","SECRET")
    assert [c[0] for c in calls]==["create_ppl_formula_version",
        "create_ppl_risk_policy","approve_ppl_formula_version",
        "approve_ppl_risk_policy"]
    assert "SECRET" not in json.dumps(calls)
    assert result == {
        "mode": "first_owner_complete",
        "formula_version_id": 1,
        "risk_policy_id": 2,
    }
    rendered = json.dumps(result, sort_keys=True)
    assert "a" * 64 not in rendered and "b" * 64 not in rendered


def test_main_stdout_omits_body_digests_token_and_input_path(
        monkeypatch, tmp_path, capsys):
    payload = value()
    payload["approval_reason"] = "PRIVATE_BODY_MARKER"
    path = tmp_path / "private-owner-policy.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    replies = [
        {"formula_version_id":1,"version_label":"formula_synthetic",
         "scenario_mode":"target_lines",
         "counterfactual_method":"owner_manual_without_ppl",
         "scenario_input_scale":6,"rule_set_sha256":"a"*64,
         "formula_rule_ids":[10]},
        {"risk_policy_id":2,"version_label":"risk_synthetic",
         "policy_sha256":"b"*64},
        {"formula_version_id":1,"formula_approval_id":11,
         "rule_set_sha256":"a"*64,
         "distinct_active_owner_approval_count":1},
        {"risk_policy_id":2,"risk_policy_approval_id":12,
         "policy_sha256":"b"*64,
         "distinct_active_owner_approval_count":1},
    ]
    monkeypatch.setenv("PPL_OWNER_ACCESS_TOKEN", "PRIVATE_TOKEN")
    monkeypatch.setattr(
        MODULE, "_rpc", lambda *_args, **_kwargs: replies.pop(0),
    )
    assert MODULE.main([
        "--input", str(path),
        "--supabase-url", "https://example.invalid",
    ]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == {
        "mode": "first_owner_complete",
        "formula_version_id": 1,
        "risk_policy_id": 2,
    }
    assert output.err == ""
    for private in (
            "a" * 64, "b" * 64, "PRIVATE_BODY_MARKER",
            "PRIVATE_TOKEN", str(path)):
        assert private not in output.out + output.err


@pytest.mark.parametrize(("bad_side", "expected_calls"), [
    ("formula", ["create_ppl_formula_version"]),
    ("risk", ["create_ppl_formula_version", "create_ppl_risk_policy"]),
])
def test_create_response_digest_mismatch_stops_before_first_approval(
        monkeypatch, bad_side, expected_calls):
    calls = []
    replies = [
        {"formula_version_id":1,"version_label":"formula_synthetic",
         "scenario_mode":"target_lines",
         "counterfactual_method":"owner_manual_without_ppl",
         "scenario_input_scale":6,
         "rule_set_sha256":("c" if bad_side == "formula" else "a")*64,
         "formula_rule_ids":[10]},
        {"risk_policy_id":2,"version_label":"risk_synthetic",
         "policy_sha256":("c" if bad_side == "risk" else "b")*64},
    ]

    def fake_rpc(_base, _token, operation, _command):
        calls.append(operation)
        return replies.pop(0)

    monkeypatch.setattr(MODULE, "_rpc", fake_rpc)
    with pytest.raises(SystemExit, match="digest mismatch"):
        MODULE.run(value(), "https://example.invalid", "SECRET")
    assert calls == expected_calls
    assert not any(operation.startswith("approve_") for operation in calls)


@pytest.mark.parametrize("digest_key", [
    "formula_rule_set_sha256", "risk_policy_sha256",
])
def test_malformed_expected_create_digest_makes_zero_rpcs(
        monkeypatch, digest_key):
    calls = []
    bad = value()
    bad[digest_key] = "bad"
    monkeypatch.setattr(
        MODULE, "_rpc",
        lambda *_args, **_kwargs: calls.append("unexpected"),
    )
    with pytest.raises(SystemExit, match="invalid policy digest"):
        MODULE.run(bad, "https://example.invalid", "SECRET")
    assert calls == []


def test_rpc_uses_exact_named_p_command_argument(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            captured["read_size"] = size
            payload = json.dumps({
                "schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111",
                "replayed":False,"data":{"ok":True},"warnings":[],
            }).encode()
            return payload if size < 0 else payload[:size]

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["body"] = json.loads(request.data)
            captured["timeout"] = timeout
            captured["authorization"] = request.headers["Authorization"]
            captured["apikey"] = request.headers["Apikey"]
            return Response()

    monkeypatch.setattr(MODULE, "_http_opener", lambda: Opener())
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "ANON")
    command = {"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111",
               "expected_head_id":None,"body":{}}
    assert MODULE._rpc("https://example.invalid", "SECRET",
                       "create_ppl_formula_version", command) == {"ok":True}
    assert captured == {
        "url":"https://example.invalid/rest/v1/rpc/create_ppl_formula_version",
        "body":{"p_command":command},"timeout":30,
        "authorization":"Bearer SECRET","apikey":"ANON",
        "read_size":1_048_577,
    }


@pytest.mark.parametrize("origin", [
    None,
    "",
    "https:///missing-authority",
    "https://example.invalid:",
    "http://127.0.0.1:",
    "https://[::1]:",
    "http://example.invalid",
    "http://localhost:54321",
    "https://owner:secret@example.invalid",
    "https://example.invalid/project",
    "https://example.invalid?token=leak",
    "https://example.invalid?",
    "https://example.invalid#fragment",
    "https://example.invalid#",
    r"https:\example.invalid",
    "https://example.invalid:bad",
    "https://exa mple.invalid",
    "https://example\u200b.invalid",
    "https://example\u0085.invalid",
    " https://example.invalid",
    "https://example.invalid\n",
])
def test_dirty_origin_is_rejected_before_opener_construction(
        monkeypatch, origin):
    built = []
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "ANON")
    monkeypatch.setattr(
        MODULE, "_http_opener", lambda: built.append(True),
    )
    command = {
        "schema_version": 1,
        "request_id": "11111111-1111-4111-8111-111111111111",
        "expected_head_id": None,
        "body": {},
    }
    with pytest.raises(SystemExit, match="invalid Supabase origin"):
        MODULE._rpc(origin, "SECRET", "create_ppl_formula_version", command)
    assert built == []


@pytest.mark.parametrize(("origin", "expected"), [
    ("https://example.invalid/", "https://example.invalid"),
    ("http://127.0.0.1:54321/", "http://127.0.0.1:54321"),
    ("http://[::1]:54321", "http://[::1]:54321"),
])
def test_validated_origin_accepts_https_and_literal_loopback(origin, expected):
    assert MODULE._validated_origin(origin) == expected


def test_http_opener_disables_proxies_and_installs_redirect_rejection(
        monkeypatch):
    captured = []
    sentinel = object()

    def fake_build_opener(*handlers):
        captured.extend(handlers)
        return sentinel

    monkeypatch.setattr(
        MODULE.urllib.request, "build_opener", fake_build_opener,
    )
    assert MODULE._http_opener() is sentinel
    assert len(captured) == 2
    assert isinstance(captured[0], MODULE.urllib.request.ProxyHandler)
    assert captured[0].proxies == {}
    assert isinstance(captured[1], MODULE._RejectRedirects)


def test_cross_origin_redirect_sends_no_second_credentialed_request(monkeypatch):
    counts = {"source": 0, "sink": 0}
    source_headers = {}

    class Sink(BaseHTTPRequestHandler):
        def do_POST(self):
            counts["sink"] += 1
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_args):
            pass

    sink = ThreadingHTTPServer(("127.0.0.1", 0), Sink)
    sink_url = f"http://127.0.0.1:{sink.server_port}/sink"

    class Source(BaseHTTPRequestHandler):
        def do_POST(self):
            counts["source"] += 1
            source_headers["authorization"] = self.headers.get("Authorization")
            source_headers["apikey"] = self.headers.get("apikey")
            self.send_response(302)
            self.send_header("Location", sink_url)
            self.end_headers()

        def log_message(self, *_args):
            pass

    source = ThreadingHTTPServer(("127.0.0.1", 0), Source)
    threads = [
        threading.Thread(target=server.serve_forever, daemon=True)
        for server in (source, sink)
    ]
    for thread in threads:
        thread.start()
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "ANON")
    command = {
        "schema_version": 1,
        "request_id": "11111111-1111-4111-8111-111111111111",
        "expected_head_id": None,
        "body": {},
    }
    try:
        with pytest.raises(SystemExit, match="redirect is forbidden"):
            MODULE._rpc(
                f"http://127.0.0.1:{source.server_port}", "SECRET",
                "create_ppl_formula_version", command,
            )
        assert counts == {"source": 1, "sink": 0}
        assert source_headers == {
            "authorization": "Bearer SECRET", "apikey": "ANON",
        }
    finally:
        for server in (source, sink):
            server.shutdown()
            server.server_close()
        for thread in threads:
            thread.join(timeout=5)


def test_second_owner_requires_two_approvals_before_activation(monkeypatch):
    calls=[]; replies=[
        {"formula_version_id":1,"formula_approval_id":11,
         "rule_set_sha256":"a"*64,"distinct_active_owner_approval_count":2},
        {"risk_policy_id":2,"risk_policy_approval_id":12,
         "policy_sha256":"b"*64,"distinct_active_owner_approval_count":2},
        {"policy_activation_id":3,"supersedes_activation_id":None,
         "formula_version_id":1,"risk_policy_id":2,
         "activated_at":"2026-01-01T00:00:00.000000Z"}]
    monkeypatch.setattr(MODULE,"_rpc",lambda base,token,op,command:
                        (calls.append(op) or replies.pop(0)))
    result = MODULE.run(
        value("approve_and_activate"), "https://example.invalid",
        "PRIVATE_TOKEN",
    )
    assert result == {
        "mode": "activated", "formula_version_id": 1,
        "risk_policy_id": 2, "policy_activation_id": 3,
    }
    rendered = json.dumps(result, sort_keys=True)
    assert "a" * 64 not in rendered and "b" * 64 not in rendered
    assert "PRIVATE_TOKEN" not in rendered
    assert calls[-1]=="activate_ppl_policy_pair"


@pytest.mark.parametrize(("mode", "bad_side", "expected_calls"), [
    ("create_and_approve", "formula", [
        "create_ppl_formula_version", "create_ppl_risk_policy",
        "approve_ppl_formula_version",
    ]),
    ("create_and_approve", "risk", [
        "create_ppl_formula_version", "create_ppl_risk_policy",
        "approve_ppl_formula_version", "approve_ppl_risk_policy",
    ]),
    ("approve_and_activate", "formula", [
        "approve_ppl_formula_version",
    ]),
    ("approve_and_activate", "risk", [
        "approve_ppl_formula_version", "approve_ppl_risk_policy",
    ]),
])
def test_approval_digest_mismatch_stops_before_next_mutation_or_activation(
        monkeypatch, mode, bad_side, expected_calls):
    calls = []
    formula_approval_hash = "c" * 64 if bad_side == "formula" else "a" * 64
    risk_approval_hash = "c" * 64 if bad_side == "risk" else "b" * 64
    formula_approval = {
        "formula_version_id":1, "formula_approval_id":11,
        "rule_set_sha256":formula_approval_hash,
        "distinct_active_owner_approval_count":2,
    }
    risk_approval = {
        "risk_policy_id":2, "risk_policy_approval_id":12,
        "policy_sha256":risk_approval_hash,
        "distinct_active_owner_approval_count":2,
    }
    replies = (
        [{"formula_version_id":1,"version_label":"formula_synthetic",
          "scenario_mode":"target_lines",
          "counterfactual_method":"owner_manual_without_ppl",
          "scenario_input_scale":6,"rule_set_sha256":"a"*64,
          "formula_rule_ids":[10]},
         {"risk_policy_id":2,"version_label":"risk_synthetic",
          "policy_sha256":"b"*64},
         formula_approval, risk_approval]
        if mode == "create_and_approve"
        else [formula_approval, risk_approval, {
            "policy_activation_id":3,"supersedes_activation_id":None,
            "formula_version_id":1,"risk_policy_id":2,
            "activated_at":"2026-01-01T00:00:00.000000Z",
        }]
    )

    def fake_rpc(_base, _token, operation, _command):
        calls.append(operation)
        return replies.pop(0)

    monkeypatch.setattr(MODULE, "_rpc", fake_rpc)
    with pytest.raises(SystemExit, match="digest mismatch"):
        MODULE.run(value(mode), "https://example.invalid", "T")
    assert calls == expected_calls


def test_digest_mismatch_and_one_owner_fail_closed(monkeypatch):
    monkeypatch.setattr(MODULE,"_rpc",lambda *args,**kwargs:
                        {"distinct_active_owner_approval_count":1})
    with pytest.raises(SystemExit): MODULE.run(
        value("approve_and_activate"),"https://example.invalid","T")
    bad=value("approve_and_activate"); bad["formula_rule_set_sha256"]="bad"
    with pytest.raises(SystemExit): MODULE.run(bad,"https://example.invalid","T")


def test_module_has_no_database_client_or_secret_output(capsys):
    source=SCRIPT.read_text(encoding="utf-8")
    assert "psycopg" not in source and "service_role" not in source
    assert "PPL_OWNER_ACCESS_TOKEN" in source
    assert "urllib.request.urlopen" not in source
    assert "ProxyHandler({})" in source and "_RejectRedirects" in source
