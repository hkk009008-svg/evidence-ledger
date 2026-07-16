# PPL Offer Task 6 — Milestone Acceptance and Truth Sync Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` and
> `superpowers:verification-before-completion`. Steps use checkbox (`- [ ]`)
> syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`7393fdca4cb1a957c5a6ec5b1ff277a09666d42c5ee470f6535dd0c5e0e8dc34`.

**Status:** **DISPATCH BLOCKED on Tasks 1, 2, 3, and 5 committed GO, plus one
accepted Gate-D disposition.** If Gate D is `manual_csv_xlsx`, Task 4 must be
committed GO. If Gate D is `manual_only`, Task 4 is recorded exactly
`SKIPPED-NOT-APPLICABLE (owner selected manual_only)` and acceptance must prove
that import capability, import RPC, import UI, and file path are absent. Both
accepted outcomes dispatch this task. This task cannot turn planned docs into
shipped claims; it proves an already implemented stack from a reset synthetic
environment.

**Goal:** Prove the complete auth/create/revise/scenario/seal/decide/recover/
evidence flow, cross-runtime contract parity, absence of provider/accounting
side effects, and then synchronize truth docs to exactly what passed.

## Files

- Create: `scripts/extract_ppl_offer_api_golden.py`
- Create: `scripts/build_ppl_swift_fixture_bridge.py`
- Create: `tests/unit/test_ppl_offer_api_golden.py`
- Create: `tests/unit/test_ppl_swift_fixture_bridge.py`
- Create: `tests/fixtures/ppl_offer_api_v1/normal-command.json`
- Create: `tests/fixtures/ppl_offer_api_v1/normal-response.json`
- Create: `tests/fixtures/ppl_offer_api_v1/replay-response.json`
- Create: `tests/fixtures/ppl_offer_api_v1/empty-read.json`
- Create: `tests/fixtures/ppl_offer_api_v1/stale-head-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/policy-inactive-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/unknown-field-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/payload-limit-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/confirmed-absent.json`
- Create: `tests/fixtures/ppl_offer_api_v1/comparison-missing-scenario.json`
- Create: `db/tests/test_ppl_offer_m1_e2e.py`
- Create: `import/tests/test_ppl_offer_contract_parity.py`
- Create: `ios/EvidenceLedger/Tests/PplDecisionContractParityTests.swift`
- Modify: `ARCHITECTURE.md`
- Modify: `OPERATIONS.md`
- Modify: `docs/MANUAL.md`
- Modify: `README.md`
- Modify: `docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-milestone1.md`
- Create only under gitignored scratch:
  `.superpowers/sdd/ppl-offer-decision-m1-2026-07-17.md`

## Step 1: Commit one canonical synthetic fixture set

- [ ] Create `scripts/extract_ppl_offer_api_golden.py` with this complete body.
  It parses only the named API §6 fenced blocks, rejects duplicate JSON keys,
  checks the frozen hash, and writes canonical synthetic UTF-8 bytes. It has no
  network, DB, workbook, credential, or environment-secret access.

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

API_SHA256 = "7393fdca4cb1a957c5a6ec5b1ff277a09666d42c5ee470f6535dd0c5e0e8dc34"
SECTIONS = {
    "6.1 Normal command request and response": ("normal-command.json", "normal-response.json"),
    "6.2 Replay response": ("replay-response.json",),
    "6.3 Empty/null read": ("empty-read.json",),
    "6.4 Stale head": ("stale-head-error.json",),
    "6.5 Policy inactive": ("policy-inactive-error.json",),
    "6.6 Unknown field": ("unknown-field-error.json",),
    "6.7 Payload limit": ("payload-limit-error.json",),
    "6.8 Confirmed-absent recovery": ("confirmed-absent.json",),
    "6.9 Missing-scenario comparison": ("comparison-missing-scenario.json",),
}

class GoldenError(RuntimeError): pass

def _object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise GoldenError(f"duplicate JSON key: {key}")
        value[key] = item
    return value

def _synthetic(value, path="/"):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"name_ko", "title", "label_ko"} and isinstance(item, str) and "합성" not in item:
                raise GoldenError(f"non-synthetic label at {path}{key}")
            _synthetic(item, f"{path}{key}/")
    elif isinstance(value, list):
        for index, item in enumerate(value): _synthetic(item, f"{path}{index}/")
    elif isinstance(value, str) and "://" in value and not value.startswith("synthetic://"):
        raise GoldenError(f"non-synthetic reference at {path}")

def extract(api: pathlib.Path, out: pathlib.Path) -> None:
    raw = api.read_bytes()
    if hashlib.sha256(raw).hexdigest() != API_SHA256:
        raise GoldenError("API SHA-256 mismatch")
    text = raw.decode("utf-8")
    heading_re = re.compile(r"^### (6\.[1-9] .+)$", re.MULTILINE)
    headings = list(heading_re.finditer(text))
    found = [match.group(1) for match in headings]
    if found != list(SECTIONS):
        raise GoldenError(f"missing, duplicate, or reordered §6 headings: {found!r}")
    payloads = {}
    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else text.find("\n## 7.", match.end())
        section = text[match.end():end]
        blocks = re.findall(r"```json\n(.*?)\n```", section, flags=re.DOTALL)
        names = SECTIONS[match.group(1)]
        if len(blocks) != len(names):
            raise GoldenError(f"wrong JSON block count for {match.group(1)}")
        for name, block in zip(names, blocks, strict=True):
            try: value = json.loads(block, object_pairs_hook=_object, parse_constant=lambda value: (_ for _ in ()).throw(GoldenError(f"non-JSON constant: {value}")))
            except (json.JSONDecodeError, UnicodeError) as error: raise GoldenError(f"invalid JSON in {name}: {error}") from error
            _synthetic(value)
            payloads[name] = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    expected = {name for names in SECTIONS.values() for name in names}
    if set(payloads) != expected: raise GoldenError("fixture inventory mismatch")
    out.mkdir(parents=True, exist_ok=True)
    extras = {path.name for path in out.glob("*.json")} - expected
    if extras: raise GoldenError(f"unexpected existing fixture(s): {sorted(extras)}")
    for name in sorted(payloads): (out / name).write_bytes(payloads[name])

def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", type=pathlib.Path, default=pathlib.Path("docs/domain/ppl-offer-api-v1.md"))
    parser.add_argument("--out", type=pathlib.Path, default=pathlib.Path("tests/fixtures/ppl_offer_api_v1"))
    args = parser.parse_args(argv)
    try: extract(args.api, args.out)
    except GoldenError as error: print(f"PPL golden extraction failed: {error}", file=sys.stderr); return 1
    print(f"wrote 10 synthetic fixtures to {args.out}"); return 0

if __name__ == "__main__": raise SystemExit(main())
```

- [ ] Create `tests/unit/test_ppl_offer_api_golden.py` with this complete body:

```python
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/extract_ppl_offer_api_golden.py"
TRACKED = ROOT / "tests/fixtures/ppl_offer_api_v1"

def _load():
    spec = importlib.util.spec_from_file_location("extract_ppl_offer_api_golden", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module; spec.loader.exec_module(module)
    return module

def test_extractor_matches_all_tracked_fixtures_byte_for_byte(tmp_path):
    module = _load(); module.extract(ROOT / "docs/domain/ppl-offer-api-v1.md", tmp_path)
    expected = {name for names in module.SECTIONS.values() for name in names}
    assert {path.name for path in TRACKED.glob("*.json")} == expected
    assert {path.name for path in tmp_path.glob("*.json")} == expected
    for name in sorted(expected):
        assert (tmp_path/name).read_bytes() == (TRACKED/name).read_bytes()
        assert (tmp_path/name).read_bytes().endswith(b"\n")

def test_every_fixture_is_synthetic_closed_json():
    module = _load()
    for path in sorted(TRACKED.glob("*.json")):
        value=json.loads(path.read_text("utf-8"),object_pairs_hook=module._object)
        module._synthetic(value); assert json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" == path.read_text("utf-8")

def test_missing_scenario_comparison_pins_nullable_cross_field_invariant():
    value=json.loads((TRACKED/"comparison-missing-scenario.json").read_text("utf-8"))
    item=value["data"]["items"][0]
    assert item["scenario_set_id"] is None
    assert item["manual_policy_action"] == "NEEDS_INFO"
    assert [field["code"] for field in item["missing_fields"]] == ["missing_scenario"]

def test_hash_mismatch_and_extra_output_fail_closed(tmp_path):
    module=_load(); api=tmp_path/"api.md"; api.write_bytes((ROOT/"docs/domain/ppl-offer-api-v1.md").read_bytes()+b"\n")
    try: module.extract(api,tmp_path/"out")
    except module.GoldenError as error: assert "SHA-256 mismatch" in str(error)
    else: raise AssertionError("changed API was accepted")
    out=tmp_path/"extra";out.mkdir();(out/"extra.json").write_text("{}\n",encoding="utf-8")
    try: module.extract(ROOT/"docs/domain/ppl-offer-api-v1.md",out)
    except module.GoldenError as error: assert "unexpected existing" in str(error)
    else: raise AssertionError("extra fixture was accepted")
```

- [ ] Red gate, after adding only the test file:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit/test_ppl_offer_api_golden.py -q
```

Expected pre-implementation failure is collection-time
`FileNotFoundError: .../scripts/extract_ppl_offer_api_golden.py`; there must be no
`SyntaxError`, fixture-construction exception, or import of DB/network modules.
After adding the script, run it once to materialize exactly the ten tracked
synthetic fixtures, then the same test must pass.

DB contract tests load those same files through `jsonb`; Python imports them as
fixtures; Swift test resolves the test-bundle fixture directory and decodes the
same bytes. No runtime maintains a separate hand-written golden.

## Step 2: Write complete synthetic E2E fixture

- [ ] Create `db/tests/test_ppl_offer_m1_e2e.py` with the following complete
  helpers and test. It imports only stdlib/pytest/psycopg and calls public RPCs;
  no Task-3/Task-4 test helper is a hidden dependency. The formula/risk objects
  are copied byte-for-byte from Task 3's reviewed **test-only synthetic** gate
  fixture after Gate B/C GO; they never become a production owner ruling. If the
  Task-3 reviewed fixture differs from this block, update this block in the same
  Task-3 commit before Task 6 dispatch—never improvise during acceptance.

```python
from __future__ import annotations
import concurrent.futures, json, os, pathlib, uuid
import psycopg, pytest

OWNER1="11111111-1111-4111-8111-111111111111";OWNER2="22222222-2222-4222-8222-222222222222";OUTSIDER="33333333-3333-4333-8333-333333333333";NONMEMBER="44444444-4444-4444-8444-444444444444"
ROOT=pathlib.Path(__file__).resolve().parents[2]
CONSTRAINTS=("inventory_available","timing_operationally_usable","regulatory_approved","target_audience_fit","price_promotion_compatible","competing_promotion_clear","category_exclusivity_clear","required_deliverables_complete","make_good_refund_adequate","outcome_measurable")
GOLDEN_NAMES=("normal-command.json","normal-response.json","replay-response.json","empty-read.json","stale-head-error.json","policy-inactive-error.json","unknown-field-error.json","payload-limit-error.json","confirmed-absent.json","comparison-missing-scenario.json")

def cmd(body,head=None,request_id=None): return {"schema_version":1,"request_id":request_id or str(uuid.uuid4()),"expected_head_id":head,"body":body}
def auth(conn,user):
    conn.execute("set role authenticated");conn.execute("select set_config('request.jwt.claim.sub',%s,false)",(user,));conn.execute("select set_config('request.jwt.claims',%s,false)",(json.dumps({"sub":user,"email":f"{user[:8]}@synthetic.test"}),))
def reset(conn): conn.execute("reset role");conn.execute("select set_config('request.jwt.claim.sub','',false)");conn.execute("select set_config('request.jwt.claims','',false)")
def rpc(conn,name,payload): return conn.execute(f"select biz.{name}(%s::jsonb)",(json.dumps(payload,separators=(",",":")),)).fetchone()[0]
def add_member(conn,user,role="owner"): conn.execute("insert into app.members(user_id,role,active,created_by) values(%s,%s,true,%s)",(user,role,OWNER1))
def data(value,keys): assert value["schema_version"]==1 and set(value)=={"schema_version","request_id","replayed","data","warnings"} and value["warnings"]==[] and set(value["data"])==set(keys);return value["data"]
def denied(error,code): assert code in str(error.value)

@pytest.mark.parametrize("name",GOLDEN_NAMES)
def test_api_golden_is_lossless_through_postgres_jsonb(db,name):
    raw=(ROOT/"tests/fixtures/ppl_offer_api_v1"/name).read_text("utf-8")
    projected=db.execute("select %s::jsonb",(raw,)).fetchone()[0]
    assert projected==json.loads(raw)

def seed_references(conn):
    channel=conn.execute("insert into biz.channels(code,name_ko) values('SYN','합성 채널') returning id").fetchone()[0]
    product=conn.execute("insert into biz.products(name_ko) values('합성 상품') returning id").fetchone()[0]
    show=conn.execute("insert into biz.tv_shows(name_ko,broadcaster_ko) values('합성 프로그램','합성 송출사') returning id").fetchone()[0]
    slots=[]
    for day in (1,2,3): slots.append(conn.execute("insert into biz.broadcast_slots(broadcast_date,start_time,channel_id,product_id,tv_show_id,commission_model,source,source_ref,entered_by) values(%s,'03:00',%s,%s,%s,'정률','form',%s,'합성 소유자') returning id",(f"2026-12-0{day}",channel,product,show,f"synthetic://slot/{day}" )).fetchone()[0])
    return channel,product,show,slots

def vendor_choice(conn,product,slot):
    vendor=data(rpc(conn,"create_ppl_vendor",cmd({"vendor_key":"vendor_synthetic","name_ko":"합성 공급자","vendor_type":"other","contact_note":None,"source_ref":"synthetic://vendor","confirmation_reason":"합성 최초 기록"},request_id="10000000-0000-4000-8000-000000000001")),{"vendor_id","vendor_revision_id","revision_no","vendor_key","active"})
    choice_body={"choice_set_key":"choice_synthetic","vendor_id":vendor["vendor_id"],"product_id":product,"title":"합성 제안 비교","objective":"direct_sales","target_window_start":"2026-12-01T03:00:00Z","target_window_end":"2026-12-04T03:00:00Z","decision_deadline":"2026-11-30T03:00:00Z","choice_set_budget_amount":"3000","downside_limit_amount":"1000","experimental_allowed":True,"target_audience_description":"합성 대상","source_ref":"synthetic://choice","confirmation_reason":"합성 최초 기록","targets":[{"client_ref":"target_a","slot_id":slot,"window_label":None,"weight":"1","primary_target":True,"commission_model_assumption":None,"source_ref":"synthetic://target","confirmation_reason":"합성 대상 확인"}]}
    choice=data(rpc(conn,"create_ppl_choice_set",cmd(choice_body,request_id="10000000-0000-4000-8000-000000000002")),{"choice_set_id","choice_set_revision_id","revision_no","lifecycle_status","target_ids"})
    return vendor,choice

def deliverable(channel,show,ref,index): return {"client_ref":ref,"channel_id":channel,"program":{"mode":"canonical","program_id":show,"raw_title":None,"reason":None},"proposed_air_start":f"2026-12-0{index}T03:00:00Z","proposed_air_end":f"2026-12-0{index}T04:00:00Z","placement_mode":"studio","integration_level":"demonstration","duration_seconds":60,"exposure_count":1,"product_used_by_cast":True,"brand_name_spoken":True,"close_up_guaranteed":True,"category_exclusivity":None,"replay_included":False,"ott_included":False,"online_clip_included":False,"clip_usage_rights":None,"make_good_terms":"합성 보완 조건","cancellation_terms":"합성 취소 조건","guarantee_text":"합성 보장","notes":"합성 제공 항목"}
def offer_body(choice,channel,show,key,index,amount,package=1,mode="create",option_id=None,offer_id=None):
    ds=[deliverable(channel,show,f"{key}_d{i+1}",index) for i in range(package)]
    facts=[{"constraint_code":code,"value":"pass","scope_type":"offer","target_id":None,"deliverable_client_ref":None,"source_ref":f"synthetic://constraint/{code}","confirmation_reason":"합성 사실 확인"} for code in CONSTRAINTS]
    return {"mode":mode,"choice_set_id":choice["choice_set_id"],"option_id":option_id,"offer_revision_id":offer_id,"option_key":key,"quote_expiry":"2026-12-31","source_quoted_amount":amount,"quoted_base_amount":amount,"quote_vat_basis":"not_applicable","quoted_vat_amount":"0","nonrecoverable_vat_amount":"0","agency_fee":"0","production_cost":"0","other_cost":"0","currency":"KRW","state":"confirmed","source_document_sha256":None,"source_ref":f"synthetic://offer/{key}","revision_reason":"합성 제안 기록","deliverables":ds,"constraint_facts":facts}
def create_offers(conn,choice,channel,show):
    result=[]
    for index,(key,amount,package) in enumerate((("option_a","1000",1),("option_b","1100",2),("option_c","1200",1)),1):
        result.append(data(rpc(conn,"record_ppl_offer_revision",cmd(offer_body(choice,channel,show,key,index,amount,package),request_id=f"20000000-0000-4000-8000-00000000000{index}")),{"choice_set_id","option_id","offer_revision_id","revision_no","state","deliverable_ids","constraint_fact_ids"}))
    old=result[0];revised=data(rpc(conn,"record_ppl_offer_revision",cmd(offer_body(choice,channel,show,"option_a",1,"900",1,"revise",old["option_id"],old["offer_revision_id"]),head=old["offer_revision_id"],request_id="20000000-0000-4000-8000-000000000004")),{"choice_set_id","option_id","offer_revision_id","revision_no","state","deliverable_ids","constraint_fact_ids"})
    assert revised["revision_no"]==2 and conn.execute("select count(*) from biz.ppl_offer_revisions where option_id=%s",(old["option_id"],)).fetchone()[0]==2;result[0]=revised;return result

def formula_body(): return {"version_label":"formula_synthetic_acceptance","formula_doc_sha256":"a"*64,"target_metric_code":"synthetic_metric","scenario_input_net_of_returns":True,"package_allocation_mode":"owner_synthetic_mode","timing_basis":"owner_synthetic_timing","scenario_mode":"target_lines","counterfactual_method":"owner_manual_without_ppl","scenario_input_scale":6,"rules":[{"rule_key":"rule_synthetic","commission_model":"정률","formula_kind":"linear_rate","metric_code":"synthetic_metric","unit_code":"krw","rate":"0.1","contribution_per_unit":None,"scale":6,"rounding_mode":"half_up","rounding_point":"final_only","final_money_scale":0,"threshold_basis":"post_round","break_even_unit_rounding":"not_applicable"}],"owner_ruling_ref":"synthetic://task3-gate-fixture"}
def risk_body(): return {"version_label":"risk_synthetic_acceptance","choice_set_budget_amount":"3000","monthly_budget_amount":"3000","downside_limit_amount":"1000","experimental_budget_amount":"1000","risk_reserve_amount":"0","manual_buy_allowed":False,"pilot_booking_allowed":True,"business_timezone":"Asia/Seoul","monthly_budget_basis":"booked_at_calendar_month","action_truth_table":[{"precedence":1,"condition_code":"calculation_available","comparison":"is_true","threshold_source":None,"action":"TEST"}],"owner_ruling_ref":"synthetic://task3-gate-fixture"}
def activate_policy(conn):
    formula=data(rpc(conn,"create_ppl_formula_version",cmd(formula_body(),request_id="30000000-0000-4000-8000-000000000001")),{"formula_version_id","version_label","rule_set_sha256","formula_rule_ids","scenario_mode","counterfactual_method","scenario_input_scale"});risk=data(rpc(conn,"create_ppl_risk_policy",cmd(risk_body(),request_id="30000000-0000-4000-8000-000000000002")),{"risk_policy_id","version_label","policy_sha256"})
    for owner,n in ((OWNER1,1),(OWNER2,2)):
        reset(conn);auth(conn,owner)
        data(rpc(conn,"approve_ppl_formula_version",cmd({"formula_version_id":formula["formula_version_id"],"rule_set_sha256":formula["rule_set_sha256"],"approval_reason":"합성 승인"},head=formula["formula_version_id"],request_id=f"30000000-0000-4000-8000-00000000001{n}")),{"formula_version_id","formula_approval_id","rule_set_sha256","distinct_active_owner_approval_count"})
        data(rpc(conn,"approve_ppl_risk_policy",cmd({"risk_policy_id":risk["risk_policy_id"],"policy_sha256":risk["policy_sha256"],"approval_reason":"합성 승인"},head=risk["risk_policy_id"],request_id=f"30000000-0000-4000-8000-00000000002{n}")),{"risk_policy_id","risk_policy_approval_id","policy_sha256","distinct_active_owner_approval_count"})
    reset(conn);auth(conn,OWNER1)
    activation=data(rpc(conn,"activate_ppl_policy_pair",cmd({"formula_version_id":formula["formula_version_id"],"risk_policy_id":risk["risk_policy_id"],"formula_rule_set_sha256":formula["rule_set_sha256"],"risk_policy_sha256":risk["policy_sha256"],"activation_reason":"합성 활성화"},request_id="30000000-0000-4000-8000-000000000030")),{"policy_activation_id","supersedes_activation_id","formula_version_id","risk_policy_id","activated_at"})
    return formula,risk,activation

def scenario(conn,choice,offer,formula,index):
    baseline=f"baseline_{index}";body={"choice_set_revision_id":choice["choice_set_revision_id"],"offer_revision_id":offer["offer_revision_id"],"formula_version_id":formula["formula_version_id"],"scenario_mode":formula["scenario_mode"],"uncertainty_rationale":"합성 하방·기준·상방","baselines":[{"client_ref":baseline,"target_id":choice["target_ids"][0]["target_id"],"formula_rule_id":formula["formula_rule_ids"][0],"counterfactual_method":formula["counterfactual_method"],"metric_code":"synthetic_metric","unit_code":"krw","source_ref":f"synthetic://baseline/{index}","assumption_rationale":"합성 가정"}],"values":[{"baseline_client_ref":baseline,"scenario":name,"value":value} for name,value in (("downside","900"),("base","1200"),("upside","1500"))],"confirmation_reason":"합성 시나리오 확인"}
    return data(rpc(conn,"record_ppl_manual_scenarios",cmd(body,head=offer["offer_revision_id"],request_id=f"40000000-0000-4000-8000-00000000000{index}")),{"scenario_set_id","choice_set_revision_id","offer_revision_id","formula_version_id","scenario_mode","baseline_ids","scenario_value_ids"})

def read_rpc(conn,name,request):
    value=rpc(conn,name,request);assert set(value)=={"schema_version","data","warnings"} and value["schema_version"]==1;return value
def write_swift_artifact(response):
    raw=os.environ.get("PPL_E2E_OUTPUT");
    if not raw:return
    candidate=pathlib.Path(raw);assert candidate.is_absolute() and not candidate.is_symlink();allowed=(ROOT/".superpowers/sdd/ppl-offer-decision-m1").resolve();path=candidate.resolve();assert allowed in path.parents;assert not any(parent.is_symlink() for parent in (candidate,*candidate.parents) if parent!=pathlib.Path("/"));path.parent.mkdir(parents=True,exist_ok=True)
    artifact={"artifact_schema_version":1,"contract_version":"ppl-offer-api-v1","source":"synthetic_db_e2e","comparison_response":response}
    path.write_text(json.dumps(artifact,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")

def test_ppl_offer_m1_end_to_end(db):
    add_member(db,OWNER1);add_member(db,OWNER2);add_member(db,OUTSIDER,"viewer");channel,product,show,slots=seed_references(db);auth(db,OWNER1)
    vendor,choice=vendor_choice(db,product,slots[0]);offers=create_offers(db,choice,channel,show);formula,risk,activation=activate_policy(db)
    for index,offer in enumerate(offers,1):scenario(db,choice,offer,formula,index)
    seal_id="50000000-0000-4000-8000-000000000001";sealed=rpc(db,"seal_ppl_offer_evaluation",cmd({"choice_set_id":choice["choice_set_id"],"choice_set_revision_id":choice["choice_set_revision_id"]},head=choice["choice_set_revision_id"],request_id=seal_id));assert sealed["replayed"] is False and len(sealed["data"]["items"])==3
    replay=rpc(db,"seal_ppl_offer_evaluation",cmd({"choice_set_id":choice["choice_set_id"],"choice_set_revision_id":choice["choice_set_revision_id"]},head=choice["choice_set_revision_id"],request_id=seal_id));assert replay["replayed"] is True and replay["data"]==sealed["data"]
    recovered=read_rpc(db,"get_ppl_command_result",{"schema_version":1,"operation":"seal_ppl_offer_evaluation","request_id":seal_id});assert recovered["data"]["state"]=="applied" and recovered["data"]["response"]["request_id"]==seal_id and recovered["data"]["response"]["data"]==sealed["data"]
    absent=read_rpc(db,"get_ppl_command_result",{"schema_version":1,"operation":"seal_ppl_offer_evaluation","request_id":"50000000-0000-4000-8000-999999999999"});assert absent["data"]=={"state":"confirmed_absent","response":None}
    batch=sealed["data"];assert db.execute("select count(*) from decision.evaluation_batches where id=%s",(batch["evaluation_batch_id"],)).fetchone()[0]==1;assert db.execute("select count(*) from trust.evidence where kind='ppl_offer_evaluation' and payload->>'evaluation_batch_id'=%s",(str(batch["evaluation_batch_id"]),)).fetchone()[0]==1
    old=offers[0];later=data(rpc(db,"record_ppl_offer_revision",cmd(offer_body(choice,channel,show,"option_a",1,"800",1,"revise",old["option_id"],old["offer_revision_id"]),head=old["offer_revision_id"],request_id="50000000-0000-4000-8000-000000000002")),{"choice_set_id","option_id","offer_revision_id","revision_no","state","deliverable_ids","constraint_fact_ids"})
    reset(db);asof=db.execute("select decision._seal_ppl_offer_evaluation_at(%s,%s,%s,%s)",(choice["choice_set_id"],choice["choice_set_revision_id"],batch["decision_cutoff_at"],OWNER1)).fetchone()[0];assert asof["snapshot_sha256"]==batch["snapshot_sha256"] and [i["offer_revision_id"] for i in asof["items"]]==[i["offer_revision_id"] for i in batch["items"]]
    auth(db,OWNER1);stale=cmd({"evaluation_batch_id":batch["evaluation_batch_id"],"offer_evaluation_id":batch["items"][0]["offer_evaluation_id"],"offer_revision_id":old["offer_revision_id"],"owner_action":"accept_test","reason":"합성 결정"},head=batch["evaluation_batch_id"],request_id="50000000-0000-4000-8000-000000000003")
    with pytest.raises(psycopg.errors.RaiseException) as error: rpc(db,"record_ppl_owner_decision",stale)
    denied(error,"PPL_STALE_EVALUATION");scenario(db,choice,later,formula,4);fresh=rpc(db,"seal_ppl_offer_evaluation",cmd({"choice_set_id":choice["choice_set_id"],"choice_set_revision_id":choice["choice_set_revision_id"]},head=choice["choice_set_revision_id"],request_id="50000000-0000-4000-8000-000000000004"))["data"]
    assert {item["manual_policy_action"] for item in fresh["items"]}=={"TEST"}
    dsn=f"postgresql://postgres:postgres@127.0.0.1:54322/{db.info.dbname}"
    for index in (1,2):
        item=fresh["items"][index-1]
        with psycopg.connect(dsn,autocommit=False) as probe:
            auth(probe,OWNER1)
            outcome=rpc(probe,"record_ppl_owner_decision",cmd({"evaluation_batch_id":fresh["evaluation_batch_id"],"offer_evaluation_id":item["offer_evaluation_id"],"offer_revision_id":item["offer_revision_id"],"owner_action":"accept_test","reason":"합성 단독 적격 확인"},head=fresh["evaluation_batch_id"],request_id=f"59000000-0000-4000-8000-00000000000{index}"))
            assert outcome["data"]["booking"]["booking_mode"]=="pilot"
            probe.rollback()
    assert db.execute("select count(*) from biz.ppl_bookings").fetchone()[0]==0
    def decide(index):
        request_id=f"60000000-0000-4000-8000-00000000000{index}";item=fresh["items"][index-1]
        try:
            with psycopg.connect(dsn,autocommit=True) as conn: auth(conn,OWNER1);return request_id,rpc(conn,"record_ppl_owner_decision",cmd({"evaluation_batch_id":fresh["evaluation_batch_id"],"offer_evaluation_id":item["offer_evaluation_id"],"offer_revision_id":item["offer_revision_id"],"owner_action":"accept_test","reason":"합성 동시 결정"},head=fresh["evaluation_batch_id"],request_id=request_id)),None
        except psycopg.Error as error:return request_id,None,str(error)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: outcomes=list(pool.map(decide,(1,2)))
    winners=[value for value in outcomes if value[1] is not None];assert len(winners)==1 and "PPL_" in next(value[2] for value in outcomes if value[2] is not None)
    winning_id,winning,_=winners[0];assert winning["data"]["booking"]["booking_mode"]=="pilot"
    booking_count,committed=db.execute("select count(*),coalesce(sum(committed_amount),0) from biz.ppl_bookings").fetchone();assert booking_count==1 and committed<=1000
    item=next(i for i in fresh["items"] if i["offer_evaluation_id"]==winning["data"]["offer_evaluation_id"]);replayed=rpc(db,"record_ppl_owner_decision",cmd({"evaluation_batch_id":fresh["evaluation_batch_id"],"offer_evaluation_id":item["offer_evaluation_id"],"offer_revision_id":item["offer_revision_id"],"owner_action":"accept_test","reason":"합성 동시 결정"},head=fresh["evaluation_batch_id"],request_id=winning_id));assert replayed["replayed"] is True and replayed["data"]==winning["data"]
    comparison=read_rpc(db,"get_ppl_offer_comparison",{"schema_version":1,"evaluation_batch_id":fresh["evaluation_batch_id"],"limit":1,"after":None});assert len(comparison["data"]["items"])==1 and comparison["data"]["next_cursor"] is not None
    evidence=read_rpc(db,"get_ppl_offer_evidence",{"schema_version":1,"evaluation_batch_id":fresh["evaluation_batch_id"],"section":"ledger","limit":1,"after":None});history=read_rpc(db,"get_ppl_revision_history",{"schema_version":1,"entity_type":"offer","entity_id":later["option_id"],"limit":1,"after":None});assert evidence["data"]["items"] and history["data"]["items"] and history["data"]["items"][0]["id"]==later["offer_revision_id"]
    reset(db);auth(db,OUTSIDER);caps=db.execute("select biz.get_ppl_decision_capabilities()").fetchone()[0];assert caps["data"]["member_state"]=="viewer" and caps["data"]["can_mutate"] is False
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as viewer_error:rpc(db,"record_ppl_owner_decision",stale)
    denied(viewer_error,"PPL_NOT_OWNER")
    reset(db);auth(db,NONMEMBER);nonmember=db.execute("select biz.get_ppl_decision_capabilities()").fetchone()[0];assert nonmember["data"]["member_state"]=="nonmember" and nonmember["data"]["can_read"] is False and nonmember["data"]["can_mutate"] is False
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as nonmember_error:read_rpc(db,"list_ppl_choice_set_cards",{"schema_version":1,"statuses":None,"limit":1,"after":None})
    denied(nonmember_error,"PPL_NOT_MEMBER")
    reset(db);auth(db,OWNER1)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):db.execute("update decision.offer_evaluations set manual_policy_action=manual_policy_action where id=%s",(fresh["items"][0]["offer_evaluation_id"],))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):db.execute("update biz.ppl_offer_revisions set revision_reason=revision_reason where id=%s",(later["offer_revision_id"],))
    reset(db);db.execute("set role anon")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("select biz.get_ppl_decision_capabilities()")
    reset(db);assert db.execute("select count(*) from biz.ppl_placements").fetchone()[0]==0 and db.execute("select count(*) from biz.ppl_allocations").fetchone()[0]==0
    auth(db,OWNER1);full=read_rpc(db,"get_ppl_offer_comparison",{"schema_version":1,"evaluation_batch_id":fresh["evaluation_batch_id"],"limit":50,"after":None})
    ids=[item["offer_evaluation_id"] for item in full["data"]["items"]];assert len(ids)==3 and len(set(ids))==3 and full["data"]["next_cursor"] is None
    write_swift_artifact(full)
```

The E2E red gate is exact and must fail on the first absent production RPC, not
on syntax or fixture construction:

```bash
PPL_E2E_OUTPUT="$PWD/.superpowers/sdd/ppl-offer-decision-m1/e2e-comparison.json" \
  /Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_m1_e2e.py -q
```

Expected before Tasks 1–3/5 exist:
`psycopg.errors.UndefinedFunction: function biz.create_ppl_vendor(jsonb) does
not exist`. Any `SyntaxError`, missing helper, invalid synthetic fixture, or
collection error is a test-authoring failure and does not satisfy red.

### Step 2A: Bind Gate D to an executable parity test

- [ ] Create `import/tests/test_ppl_offer_contract_parity.py` with the complete
  branch below. `PPL_GATE_D` has exactly two accepted values. The
  `manual_only` branch imports no Task-4 module and proves every production
  import surface is absent. The `manual_csv_xlsx` branch is collected only
  after Task 4 GO; it loads the signed synthetic CSV and asserts its persisted
  quote, deliverable, constraint, and scenario values equal the values written
  through the public manual command lane. Neither branch invokes a real file,
  provider, or credential.

```python
from __future__ import annotations

import csv
import dataclasses
import importlib.util
import json
import os
import pathlib
import sys

import pytest

pytest_plugins = ["db.tests.conftest"]

ROOT = pathlib.Path(__file__).resolve().parents[2]
GATE_D = os.environ.get("PPL_GATE_D")
if GATE_D not in {"manual_only", "manual_csv_xlsx"}:
    raise RuntimeError(
        "PPL_GATE_D must be exactly manual_only or manual_csv_xlsx"
    )
WIRE_FORMAT_STATUS = GATE_D
OWNER1 = "11111111-1111-4111-8111-111111111111"
OWNER2 = "22222222-2222-4222-8222-222222222222"
RULING_SHA256 = "d" * 64
RULING_REF = "synthetic://gate-d/accepted-owner-ruling"


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _reset_auth(db):
    db.execute("reset role")
    db.execute("select set_config('request.jwt.claim.sub','',false)")
    db.execute("select set_config('request.jwt.claims','',false)")


def _auth(db, owner: str):
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (owner,))
    db.execute(
        "select set_config('request.jwt.claims',%s,false)",
        (json.dumps({"sub": owner, "email": f"{owner[:8]}@synthetic.test"}),),
    )


def _record_gate_d_and_read_capabilities(db):
    _reset_auth(db)
    for owner in (OWNER1, OWNER2):
        db.execute(
            "insert into app.members(user_id,role,active,created_by) "
            "values(%s,'owner',true,%s)",
            (owner, OWNER1),
        )
    for index, owner in enumerate((OWNER1, OWNER2), 1):
        _reset_auth(db)
        _auth(db, owner)
        command = {
            "schema_version": 1,
            "request_id": f"70000000-0000-4000-8000-{index:012d}",
            "expected_head_id": None,
            "body": {
                "format_status": WIRE_FORMAT_STATUS,
                "ruling_sha256": RULING_SHA256,
                "ruling_ref": RULING_REF,
            },
        }
        response = db.execute(
            "select biz.record_ppl_initial_format_ruling(%s::jsonb)",
            (json.dumps(command, separators=(",", ":")),),
        ).fetchone()[0]
        assert set(response) == {
            "schema_version", "request_id", "replayed", "data", "warnings",
        }
        assert response["schema_version"] == 1
        assert response["request_id"] == command["request_id"]
        assert response["replayed"] is False and response["warnings"] == []
        assert response["data"] == {
            "initial_format_ruling_id": response["data"]["initial_format_ruling_id"],
            "format_status": WIRE_FORMAT_STATUS,
            "ruling_sha256": RULING_SHA256,
            "distinct_active_owner_approval_count": index,
        }
    _reset_auth(db)
    _auth(db, OWNER1)
    capabilities = db.execute(
        "select biz.get_ppl_decision_capabilities()"
    ).fetchone()[0]
    assert set(capabilities) == {"schema_version", "data", "warnings"}
    assert capabilities["schema_version"] == 1 and capabilities["warnings"] == []
    assert set(capabilities["data"]) == {
        "contract_version", "feature_status", "member_state", "can_read",
        "can_mutate", "can_approve_policy", "active_formula_version_id",
        "active_risk_policy_id", "active_policy_activation_id",
        "initial_format_status",
    }
    assert capabilities["data"]["member_state"] == "owner"
    assert capabilities["data"]["initial_format_status"] == WIRE_FORMAT_STATUS
    return capabilities["data"]


def test_gate_d_surface_is_exact(db):
    task4_created = [
        ROOT / "import/ppl_offers/__init__.py",
        ROOT / "import/ppl_offers/contracts.py",
        ROOT / "import/ppl_offers/parse.py",
        ROOT / "import/ppl_offers/review.py",
        ROOT / "import/ppl_offers/load.py",
        ROOT / "import/ppl_offers/cli.py",
        ROOT / "scripts/approve_ppl_offer_import.py",
        ROOT / "tests/unit/test_approve_ppl_offer_import.py",
        ROOT / "import/tests/make_ppl_offer_fixture.py",
        ROOT / "import/tests/test_ppl_offer_parse.py",
        ROOT / "import/tests/test_ppl_offer_review.py",
        ROOT / "import/tests/test_ppl_offer_import.py",
        ROOT / "import/tests/test_ppl_offer_cli.py",
        ROOT / "supabase/migrations/20260717000700_ppl_offer_import_evidence.sql",
    ]
    api = (ROOT / "docs/domain/ppl-offer-api-v1.md").read_text("utf-8")
    swift = "\n".join(
        path.read_text("utf-8")
        for path in (ROOT / "ios/EvidenceLedger/Sources").rglob("*.swift")
    )
    capabilities = _record_gate_d_and_read_capabilities(db)
    if GATE_D == "manual_only":
        assert capabilities["initial_format_status"] == "manual_only"
        assert all(not path.exists() for path in task4_created)
        for forbidden in ("PplOfferImportView", "PplOfferImportApproval",
                          "approvePplOfferImport"):
            assert forbidden not in swift
        assert db.execute(
            "select to_regprocedure('biz.approve_ppl_offer_import(jsonb)')"
        ).fetchone()[0] is None
        # The frozen API contract remains the superset contract in both Gate-D
        # outcomes. v1 exposes no per-operation capability array, so the
        # manual_only status plus the absent RPC and exact Task-4 created-path
        # inventory is the closed proof that import is not capable.
        assert "approve_ppl_offer_import" in api
    else:
        assert capabilities["initial_format_status"] == "manual_csv_xlsx"
        assert all(path.exists() for path in task4_created)
        assert db.execute(
            "select to_regprocedure('biz.approve_ppl_offer_import(jsonb)')"
        ).fetchone()[0] is not None
        assert "approve_ppl_offer_import" in api
        assert "manual_csv_xlsx" in api


@pytest.mark.skipif(GATE_D != "manual_csv_xlsx",
                    reason="Gate D manual_only: Task 4 SKIPPED-NOT-APPLICABLE")
def test_signed_file_and_manual_command_persist_identical_facts(db, tmp_path):
    sys.path.insert(0, str(ROOT / "import"))
    from ppl_offers.cli import _compact, _reference_snapshot
    from ppl_offers.load import execute_load
    from ppl_offers.parse import parse_path, read_reference_manifest
    from ppl_offers.review import consume_review, expected_review_rows, review_bytes

    e2e = _load(ROOT / "db/tests/test_ppl_offer_m1_e2e.py", "ppl_e2e_helpers")
    fixture = _load(ROOT / "import/tests/make_ppl_offer_fixture.py",
                    "ppl_import_fixture_helpers")

    assert _record_gate_d_and_read_capabilities(db)[
        "initial_format_status"
    ] == "manual_csv_xlsx"
    channel, product, show, slots = e2e.seed_references(db)
    e2e.auth(db, e2e.OWNER1)
    vendor = e2e.data(e2e.rpc(db, "create_ppl_vendor", e2e.cmd({
        "vendor_key": "vendor_demo", "name_ko": "합성 공급자",
        "vendor_type": "other", "contact_note": None,
        "source_ref": "synthetic://vendor/parity",
        "confirmation_reason": "합성 비교 공급자",
    })), {"vendor_id", "vendor_revision_id", "revision_no", "vendor_key", "active"})
    formula, _, _ = e2e.activate_policy(db)

    manifest_path = tmp_path / "references.json"
    manifest_path.write_bytes(_compact(_reference_snapshot(db)))
    manifest = read_reference_manifest(manifest_path)

    rows = fixture.make_rows()
    for row in rows:
        row["vendor_key"] = "vendor_demo"
        row["vendor_name_ko"] = "합성 공급자"
        scenario = json.loads(row["scenario_json"])
        scenario["baselines"][0]["formula_rule_key"] = "rule_synthetic"
        row["scenario_json"] = json.dumps(
            scenario, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    source = fixture.write_csv(tmp_path / "synthetic-offers.csv", rows)
    parsed = parse_path(source, manifest)
    signed = tuple(dataclasses.replace(row, decision="ACCEPT")
                   for row in expected_review_rows(parsed))
    review = tmp_path / "review.csv"
    review.write_bytes(review_bytes(signed))
    bundle = consume_review(source, review, manifest)

    approval = e2e.data(e2e.rpc(db, "approve_ppl_offer_import", e2e.cmd({
        "import_contract_version": "ppl-offer-import-v1",
        "source_sha256": bundle.parsed.source_sha256,
        "normalized_review_sha256": bundle.normalized_review_sha256,
        "normalized_payload_sha256": bundle.normalized_payload_sha256,
        "safe_basename": bundle.parsed.safe_basename,
        "accepted_option_count": bundle.accepted_option_count,
        "accepted_deliverable_count": bundle.accepted_deliverable_count,
        "warning_count": bundle.warning_count, "rejected_count": 0,
        "approval_reason": "합성 파일 비교 승인",
    })), {"import_approval_id", "import_contract_version", "source_sha256",
          "normalized_review_sha256", "normalized_payload_sha256"})
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{db.info.dbname}"
    imported = execute_load(source, review, manifest_path,
                            approval["import_approval_id"], dsn)

    manual_choice = e2e.data(e2e.rpc(db, "create_ppl_choice_set", e2e.cmd({
        "choice_set_key": "choice_manual_parity", "vendor_id": vendor["vendor_id"],
        "product_id": product, "title": "합성 선택 묶음", "objective": "direct_sales",
        "target_window_start": "2026-12-02T00:00:00Z",
        "target_window_end": "2026-12-31T00:00:00Z",
        "decision_deadline": "2026-12-01T00:00:00Z",
        "choice_set_budget_amount": "10000", "downside_limit_amount": "1000",
        "experimental_allowed": True, "target_audience_description": "합성 대상 설명",
        "source_ref": "synthetic://choice", "confirmation_reason": "합성 선택 확인",
        "targets": [{"client_ref": "target_demo", "slot_id": None,
                     "window_label": "합성 기간", "weight": "1",
                     "primary_target": True, "commission_model_assumption": "정률",
                     "source_ref": "synthetic://target",
                     "confirmation_reason": "합성 대상 확인"}],
    })), {"choice_set_id", "choice_set_revision_id", "revision_no",
          "lifecycle_status", "target_ids"})
    manual_body = {
        "mode": "create", "choice_set_id": manual_choice["choice_set_id"],
        "option_id": None, "offer_revision_id": None, "option_key": "option_demo",
        "quote_expiry": "2026-11-30", "source_quoted_amount": "1100",
        "quoted_base_amount": "1000", "quote_vat_basis": "included",
        "quoted_vat_amount": "100", "nonrecoverable_vat_amount": "0",
        "agency_fee": "10", "production_cost": "20", "other_cost": "30",
        "currency": "KRW", "state": "confirmed", "source_document_sha256": None,
        "source_ref": "synthetic://option", "revision_reason": "합성 제안 최초 기록",
        "deliverables": [{
            "client_ref": "deliverable_1", "channel_id": channel,
            "program": {"mode": "canonical", "program_id": show,
                        "raw_title": None, "reason": None},
            "proposed_air_start": "2026-12-02T00:00:00Z",
            "proposed_air_end": "2026-12-02T01:00:00Z",
            "placement_mode": "studio", "integration_level": "mention",
            "duration_seconds": 30, "exposure_count": 1,
            "product_used_by_cast": False, "brand_name_spoken": True,
            "close_up_guaranteed": False, "category_exclusivity": "합성 독점",
            "replay_included": False, "ott_included": False,
            "online_clip_included": False, "clip_usage_rights": "합성 권리",
            "make_good_terms": "합성 보상", "cancellation_terms": "합성 취소",
            "guarantee_text": "합성 보장", "notes": "합성 메모",
        }],
        "constraint_facts": [{
            "constraint_code": "inventory_available", "value": "pass",
            "scope_type": "offer", "target_id": None,
            "deliverable_client_ref": None, "source_ref": "synthetic://constraint",
            "confirmation_reason": "합성 제약 확인",
        }],
    }
    manual = e2e.data(e2e.rpc(db, "record_ppl_offer_revision",
                                   e2e.cmd(manual_body)),
                      {"choice_set_id", "option_id", "offer_revision_id", "revision_no",
                       "state", "deliverable_ids", "constraint_fact_ids"})
    import_id = imported.offer_revision_ids[0]
    manual_id = manual["offer_revision_id"]
    manual_scenario_body = {
        "choice_set_revision_id": manual_choice["choice_set_revision_id"],
        "offer_revision_id": manual_id,
        "formula_version_id": formula["formula_version_id"],
        "scenario_mode": formula["scenario_mode"],
        "uncertainty_rationale": "합성 불확실성",
        "baselines": [{
            "client_ref": "baseline_demo",
            "target_id": manual_choice["target_ids"][0]["target_id"],
            "formula_rule_id": formula["formula_rule_ids"][0],
            "counterfactual_method": formula["counterfactual_method"],
            "metric_code": "synthetic_metric", "unit_code": "krw",
            "source_ref": "synthetic://baseline",
            "assumption_rationale": "합성 기준선",
        }],
        "values": [
            {"baseline_client_ref": "baseline_demo", "scenario": "downside", "value": "900"},
            {"baseline_client_ref": "baseline_demo", "scenario": "base", "value": "1200"},
            {"baseline_client_ref": "baseline_demo", "scenario": "upside", "value": "1500"},
        ],
        "confirmation_reason": "합성 시나리오 확인",
    }
    e2e.data(e2e.rpc(db, "record_ppl_manual_scenarios",
                     e2e.cmd(manual_scenario_body, head=manual_id)),
             {"scenario_set_id", "choice_set_revision_id", "offer_revision_id",
              "formula_version_id", "scenario_mode", "baseline_ids",
              "scenario_value_ids"})

    revision_sql = """select source_quoted_amount::text,quoted_base_amount::text,
      quote_vat_basis,quoted_vat_amount::text,nonrecoverable_vat_amount::text,
      agency_fee::text,production_cost::text,other_cost::text,currency,state,
      source_ref,revision_reason from biz.ppl_offer_revisions where id=%s"""
    deliverable_sql = """select c.code,d.program_resolution,s.name_ko,
      to_char(d.proposed_air_start at time zone 'UTC','YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'),
      to_char(d.proposed_air_end at time zone 'UTC','YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'),
      d.placement_mode,d.integration_level,d.duration_seconds,d.exposure_count,
      d.product_used_by_cast,d.brand_name_spoken,d.close_up_guaranteed,
      d.category_exclusivity,d.replay_included,d.ott_included,
      d.online_clip_included,d.clip_usage_rights,d.make_good_terms,
      d.cancellation_terms,d.guarantee_text,d.notes
      from biz.ppl_offer_deliverables d join biz.channels c on c.id=d.channel_id
      left join biz.tv_shows s on s.id=d.program_id where d.offer_revision_id=%s
      order by d.client_ref"""
    constraint_sql = """select constraint_code,value,scope_type,source_ref,
      confirmation_reason from biz.ppl_offer_constraint_facts
      where offer_revision_id=%s order by constraint_code,scope_type,id"""
    scenario_sql = """select s.scenario_mode,s.uncertainty_rationale,
      s.confirmation_reason,b.client_ref,(b.target_id is not null),r.rule_key,
      b.counterfactual_method,b.metric_code,b.unit_code,b.source_ref,
      b.assumption_rationale,v.scenario,v.value::text
      from decision.manual_scenario_sets s
      join decision.manual_scenario_baselines b on b.scenario_set_id=s.id
      left join decision.formula_commission_rules r on r.id=b.formula_rule_id
      join decision.manual_scenario_values v on v.baseline_id=b.id
      where s.offer_revision_id=%s order by b.client_ref,v.scenario"""
    assert db.execute(revision_sql, (import_id,)).fetchone() == db.execute(
        revision_sql, (manual_id,)).fetchone()
    assert db.execute(deliverable_sql, (import_id,)).fetchall() == db.execute(
        deliverable_sql, (manual_id,)).fetchall()
    assert db.execute(constraint_sql, (import_id,)).fetchall() == db.execute(
        constraint_sql, (manual_id,)).fetchall()
    assert db.execute(scenario_sql, (import_id,)).fetchall() == db.execute(
        scenario_sql, (manual_id,)).fetchall()
    assert db.execute("select count(*) from decision.evaluation_batches").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.ppl_placements").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.ppl_allocations").fetchone()[0] == 0
```

The explicit plugin registration reuses the committed scratch-DB fixture from
`db/tests/conftest.py`; the repository root is on pytest's import path and the
namespace package requires no duplicate conftest. Do not silently use the
developer database. Reset removes runtime ruling rows, so the test records two
reserved synthetic owner votes for the already accepted wire status and then
reads capability from the public RPC. Those synthetic votes prove the runtime
transition only: acceptance must separately cite the real shared ruling digest,
reference, and both owner receipts that authorized `PPL_GATE_D`; the environment
variable and this test may not choose or replace that owner outcome.

The branch-specific red gate is:

```bash
PPL_GATE_D=manual_csv_xlsx /Users/hyungkoookkim/evidence-ledger/.venv/bin/python \
  -m pytest import/tests/test_ppl_offer_contract_parity.py -q
# or, for the accepted alternative:
PPL_GATE_D=manual_only /Users/hyungkoookkim/evidence-ledger/.venv/bin/python \
  -m pytest import/tests/test_ppl_offer_contract_parity.py -q
```

Before implementation, `manual_csv_xlsx` fails first on the absent Task-4
surface; `manual_only` fails if any Task-4 production surface exists. A skip of
the parity test is correct only in `manual_only` and is recorded exactly as
`SKIPPED-NOT-APPLICABLE (owner selected manual_only)`.

### Step 2B: Generate, inject, and delete the DB-to-Swift artifact

- [ ] Create `scripts/build_ppl_swift_fixture_bridge.py` with this complete
  body. It accepts only the ten canonical tracked fixtures and the E2E artifact
  emitted above, refuses a pre-existing output, and creates deterministic Swift
  source containing exact base64 bytes. It does not rewrite JSON.

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import pathlib

NAMES = (
    "comparison-missing-scenario.json", "confirmed-absent.json",
    "empty-read.json", "normal-command.json", "normal-response.json",
    "payload-limit-error.json",
    "policy-inactive-error.json", "replay-response.json",
    "stale-head-error.json", "unknown-field-error.json",
)


def _canonical(path: pathlib.Path) -> bytes:
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"),
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    canonical = (json.dumps(value, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":")) + "\n").encode("utf-8")
    if raw != canonical:
        raise ValueError(f"noncanonical fixture: {path.name}")
    return raw


def _validate_scenario_bindings(envelope: dict) -> None:
    if not isinstance(envelope, dict) or set(envelope) != {
        "schema_version", "data", "warnings"
    }:
        raise ValueError("comparison envelope")
    data = envelope["data"]
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("comparison data")
    for item in data["items"]:
        required = {"scenario_set_id", "manual_policy_action", "missing_fields"}
        if not isinstance(item, dict) or not required <= set(item):
            raise ValueError("scenario binding fields")
        fields = item["missing_fields"]
        if not isinstance(fields, list) or any(
            not isinstance(field, dict) for field in fields
        ):
            raise ValueError("scenario binding fields")
        missing_scenario = any(
            field.get("code") == "missing_scenario" for field in fields
        )
        expected_null = (
            item["manual_policy_action"] == "NEEDS_INFO" and missing_scenario
        )
        if (item["scenario_set_id"] is None) != expected_null:
            raise ValueError("scenario binding invariant")


def _swift_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _swift_dictionary(values: dict[str, str]) -> str:
    return "[" + ",".join(
        f"{_swift_string(key)}:{_swift_string(values[key])}"
        for key in sorted(values)
    ) + "]"


def build(fixtures: pathlib.Path, e2e: pathlib.Path, output: pathlib.Path) -> None:
    actual = tuple(sorted(path.name for path in fixtures.glob("*.json")))
    if actual != NAMES:
        raise ValueError(f"fixture inventory mismatch: {actual!r}")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    static_comparison = json.loads(
        _canonical(fixtures / "comparison-missing-scenario.json").decode("utf-8")
    )
    _validate_scenario_bindings(static_comparison)
    artifact_raw = e2e.read_bytes()
    artifact = json.loads(artifact_raw.decode("utf-8"))
    if set(artifact) != {"artifact_schema_version", "contract_version", "source",
                        "comparison_response"}:
        raise ValueError("E2E artifact keys")
    if artifact["artifact_schema_version"] != 1 or artifact["contract_version"] != "ppl-offer-api-v1" or artifact["source"] != "synthetic_db_e2e":
        raise ValueError("E2E artifact identity")
    response = artifact["comparison_response"]
    if not isinstance(response, dict) or set(response) != {"schema_version", "data", "warnings"}:
        raise ValueError("E2E comparison envelope")
    _validate_scenario_bindings(response)
    encoded = {name: base64.b64encode(_canonical(fixtures / name)).decode("ascii")
               for name in NAMES}
    response_raw = (json.dumps(response, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")) + "\n").encode("utf-8")
    source = """// Generated by scripts/build_ppl_swift_fixture_bridge.py; DO NOT COMMIT.\nimport Foundation\n\nenum PplDecisionGeneratedFixtures {\n"""
    source += "    static let names: [String] = " + json.dumps(list(NAMES)) + "\n"
    source += "    static let base64ByName: [String: String] = " + _swift_dictionary(encoded) + "\n"
    source += "    static let e2eComparisonBase64 = " + json.dumps(base64.b64encode(response_raw).decode("ascii")) + "\n"
    source += "    static func data(_ name: String) -> Data { Data(base64Encoded: base64ByName[name]!)! }\n"
    source += "    static var e2eComparison: Data { Data(base64Encoded: e2eComparisonBase64)! }\n}\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(source, encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=pathlib.Path, required=True)
    parser.add_argument("--e2e", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args(argv)
    build(args.fixtures, args.e2e, args.output)
    return 0


if __name__ == "__main__": raise SystemExit(main())
```

- [ ] Create `tests/unit/test_ppl_swift_fixture_bridge.py` with this complete
  body. It contains no network/DB access and requires the host `swiftc` to
  type-check the generated standalone source; a textual substring assertion is
  not accepted as the Swift syntax gate:

```python
import base64
import copy
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT=pathlib.Path(__file__).resolve().parents[2]
SCRIPT=ROOT/"scripts/build_ppl_swift_fixture_bridge.py"
FIXTURES=ROOT/"tests/fixtures/ppl_offer_api_v1"

def load():
    spec=importlib.util.spec_from_file_location("ppl_swift_bridge",SCRIPT);assert spec and spec.loader
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module);return module

def artifact(path,**changes):
    response=json.loads((FIXTURES/"comparison-missing-scenario.json").read_text("utf-8"))
    value={"artifact_schema_version":1,"contract_version":"ppl-offer-api-v1","source":"synthetic_db_e2e","comparison_response":response}
    value.update(changes);path.write_text(json.dumps(value,sort_keys=True,separators=(",",":")),encoding="utf-8");return path

def _assert_swift_typechecks(path):
    swiftc=shutil.which("swiftc")
    assert swiftc is not None, "swiftc is required for the Swift bridge gate"
    result=subprocess.run([
        swiftc,"-typecheck","-module-cache-path",
        str(path.parent/"swift-module-cache"),str(path),
    ],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr

def test_bridge_embeds_exact_bytes_in_sorted_inventory_and_typechecks(tmp_path):
    module=load();output=tmp_path/"Generated.swift";module.build(FIXTURES,artifact(tmp_path/"e2e.json"),output);text=output.read_text("utf-8")
    _assert_swift_typechecks(output)
    assert list(module.NAMES)==sorted(module.NAMES)
    assert "static let base64ByName: [String: String] = [" in text
    assert "static let base64ByName: [String: String] = {" not in text
    for name in module.NAMES:
        encoded=base64.b64encode((FIXTURES/name).read_bytes()).decode("ascii")
        assert json.dumps(name) in text and json.dumps(encoded) in text
    with pytest.raises(FileExistsError):module.build(FIXTURES,tmp_path/"e2e.json",output)

def test_bridge_rejects_inventory_canonical_and_artifact_drift(tmp_path):
    module=load();copied=tmp_path/"fixtures";copied.mkdir()
    for source in FIXTURES.glob("*.json"):(copied/source.name).write_bytes(source.read_bytes())
    (copied/module.NAMES[0]).write_bytes((copied/module.NAMES[0]).read_bytes()+b" ")
    with pytest.raises(ValueError,match="noncanonical"):module.build(copied,artifact(tmp_path/"e1.json"),tmp_path/"a.swift")
    (copied/module.NAMES[0]).unlink()
    with pytest.raises(ValueError,match="inventory"):module.build(copied,tmp_path/"e1.json",tmp_path/"b.swift")
    bad=artifact(tmp_path/"e2.json",source="real")
    with pytest.raises(ValueError,match="identity"):module.build(FIXTURES,bad,tmp_path/"c.swift")
    bad.write_text("{}",encoding="utf-8")
    with pytest.raises(ValueError,match="keys"):module.build(FIXTURES,bad,tmp_path/"d.swift")

def test_bridge_rejects_every_invalid_scenario_binding(tmp_path):
    module=load()
    base=json.loads((FIXTURES/"comparison-missing-scenario.json").read_text("utf-8"))
    invalid=[]
    null_test=copy.deepcopy(base);null_test["data"]["items"][0]["manual_policy_action"]="TEST";invalid.append(null_test)
    null_without_missing=copy.deepcopy(base);null_without_missing["data"]["items"][0]["missing_fields"]=[];invalid.append(null_without_missing)
    bound_with_missing=copy.deepcopy(base);bound_with_missing["data"]["items"][0]["scenario_set_id"]=603;invalid.append(bound_with_missing)
    for index,response in enumerate(invalid):
        source=artifact(tmp_path/f"e{index}.json",comparison_response=response)
        with pytest.raises(ValueError,match="scenario binding invariant"):
            module.build(FIXTURES,source,tmp_path/f"invalid-{index}.swift")
```

- [ ] Create `PplDecisionContractParityTests.swift` with this complete body.
  It consumes all ten exact bytes plus the dynamic comparison. The stable-error
  loop pins code, detail/null, path/null, outer/nested equality, and contract
  hint. Rendering assertions reuse only `PplDecisionPresentation`; there is no
  client-side formula.

```swift
import XCTest
@testable import EvidenceLedger

final class PplDecisionContractParityTests: XCTestCase {
    func testFixtureInventoryAndNormalReplayShapes() throws {
        XCTAssertEqual(Set(PplDecisionGeneratedFixtures.names), Set([
            "normal-command.json", "normal-response.json", "replay-response.json",
            "empty-read.json", "stale-head-error.json", "policy-inactive-error.json",
            "unknown-field-error.json", "payload-limit-error.json",
            "confirmed-absent.json", "comparison-missing-scenario.json",
        ]))
        let command = try JSONDecoder().decode(
            PplRawJSON.self,
            from: PplDecisionGeneratedFixtures.data("normal-command.json"))
        try PplWireShape.object([
            "schema_version":.value,"request_id":.value,
            "expected_head_id":.nullable(.value),
            "body":.object(["vendor_key":.value,"name_ko":.value,
                "vendor_type":.value,"contact_note":.nullable(.value),
                "source_ref":.nullable(.value),"confirmation_reason":.value]),
        ]).validate(command)

        let normal = try JSONDecoder.pplStrict.decode(
            PplCommandEnvelope<PplVendorResult>.self,
            from: PplDecisionGeneratedFixtures.data("normal-response.json"))
        let replay = try JSONDecoder.pplStrict.decode(
            PplCommandEnvelope<PplVendorResult>.self,
            from: PplDecisionGeneratedFixtures.data("replay-response.json"))
        XCTAssertFalse(normal.replayed); XCTAssertTrue(replay.replayed)
        XCTAssertEqual(normal.requestID, replay.requestID)
        XCTAssertEqual(normal.data.vendorID.rawValue, 201)
        XCTAssertEqual(normal.data.vendorRevisionID.rawValue, 202)
        XCTAssertEqual(normal.data.vendorID, replay.data.vendorID)
        XCTAssertEqual(normal.data.vendorRevisionID, replay.data.vendorRevisionID)
        XCTAssertEqual(normal.data.revisionNo, replay.data.revisionNo)
    }

    func testEmptyAndConfirmedAbsentShapes() throws {
        let empty = try JSONDecoder.pplStrict.decode(
            PplReadEnvelope<PplChoiceSetCardPage>.self,
            from: PplDecisionGeneratedFixtures.data("empty-read.json"))
        XCTAssertTrue(empty.data.items.isEmpty); XCTAssertNil(empty.data.nextCursor)
        let absent = try JSONDecoder.pplStrict.decode(
            PplReadEnvelope<PplCommandResult>.self,
            from: PplDecisionGeneratedFixtures.data("confirmed-absent.json"))
        XCTAssertEqual(absent.data.state, .confirmedAbsent); XCTAssertNil(absent.data.response)
    }

    func testEveryStableErrorFixtureFailsClosedWithExactMetadata() throws {
        let expected: [(String, PplErrorCode, String?, Bool)] = [
            ("stale-head-error.json", .staleHead, "/expected_head_id", true),
            ("policy-inactive-error.json", .policyInactive, nil, false),
            ("unknown-field-error.json", .unknownField, "/body/extra", false),
            ("payload-limit-error.json", .payloadLimit, "/body/option_key", true),
        ]
        for (name, code, path, hasDetail) in expected {
            let error = try PplAPIError.decode(PplDecisionGeneratedFixtures.data(name))
            XCTAssertEqual(error.stableCode, code, name)
            XCTAssertEqual(error.path, path, name)
            if case .null=error.detail { XCTAssertFalse(hasDetail,name) }
            else { XCTAssertTrue(hasDetail,name) }
            XCTAssertFalse(error.messageKo.isEmpty, name)
        }
    }

    func testGoldenMissingScenarioComparisonEnforcesNullableBinding() throws {
        let envelope = try JSONDecoder.pplStrict.decode(
            PplReadEnvelope<PplComparison>.self,
            from: PplDecisionGeneratedFixtures.data(
                "comparison-missing-scenario.json"))
        try envelope.data.validateManualContract()
        let item = try XCTUnwrap(envelope.data.items.first)
        XCTAssertNil(item.scenarioSetID)
        XCTAssertEqual(item.manualPolicyAction, .needsInfo)
        XCTAssertEqual(item.missingFields.map(\.code), [.scenario])
    }

    func testDynamicDatabaseComparisonDecodesAndRendersServerValuesOnly() throws {
        let envelope = try JSONDecoder.pplStrict.decode(
            PplReadEnvelope<PplComparison>.self,
            from: PplDecisionGeneratedFixtures.e2eComparison)
        try envelope.data.validateManualContract()
        XCTAssertEqual(envelope.schemaVersion, 1)
        XCTAssertEqual(envelope.data.items.count, 3)
        for item in envelope.data.items {
            XCTAssertFalse(PplDecisionPresentation.quote(item).isEmpty)
            XCTAssertFalse(PplDecisionPresentation.action(item).isEmpty)
        }
    }
}
```

If Task 5's reviewed presentation helper names differ, Task 5 must be amended
before GO so the two literal bodies agree; Task 6 must not invent an adapter.
The generated source is never staged. The exact run order and cleanup are in
Step 3.

## Step 3: Reset and run acceptance

Use this exact volume-preserving sequence from the repository root. `supabase
stop` without `--no-backup` preserves the named local volumes; `supabase start`
reuses them; `supabase db reset --local --no-seed` recreates the database from
tracked migrations without loading a real seed. `supabase stop --no-backup`,
`docker volume rm`, `docker system prune`, and any key/token export are forbidden.
The E2E writes its one dynamic response into gitignored scratch, the bridge is
generated only after that response exists, XcodeGen discovers it through the
existing recursive test source, and the shell trap deletes it on success,
failure, or interrupt. A linked worktree may not contain `.venv`; the sequence
accepts an explicit absolute `PPL_PYTHON`, otherwise uses the current checkout
venv when present, then falls back to the main checkout beside the absolute Git
common directory. It validates that interpreter before any destructive local-DB
reset, including a literal `PYTHONOPTIMIZE=1` rejection probe and an explicit
non-optimized/version check that cannot disappear under `-O`. It invokes the
DB/import suites directly because their legacy wrappers hard-code a
checkout-local `.venv`.

```bash
set -euo pipefail
ROOT="$(env -u GIT_INDEX_FILE git rev-parse --show-toplevel)"
cd "$ROOT"
: "${PPL_GATE_D:?set PPL_GATE_D from the recorded Gate-D owner ruling}"
case "$PPL_GATE_D" in
  manual_only|manual_csv_xlsx) ;;
  *) echo "PPL_GATE_D must be manual_only or manual_csv_xlsx" >&2; exit 2 ;;
esac
export PPL_GATE_D
if [[ -n "${PPL_PYTHON:-}" ]]; then
  PYTHON="$PPL_PYTHON"
elif [[ -x "$ROOT/.venv/bin/python" ]]; then
  PYTHON="$ROOT/.venv/bin/python"
else
  GIT_COMMON_DIR="$(env -u GIT_INDEX_FILE git rev-parse \
    --path-format=absolute --git-common-dir)"
  PYTHON="$(dirname "$GIT_COMMON_DIR")/.venv/bin/python"
fi
case "$PYTHON" in
  /*) ;;
  *) echo "PPL_PYTHON must resolve to an absolute path" >&2; exit 2 ;;
esac
if [[ ! -x "$PYTHON" ]]; then
  echo "validated Python interpreter not found: $PYTHON" >&2
  exit 2
fi
validate_ppl_python() {
  "$PYTHON" -c '
import sys
if sys.flags.optimize != 0:
    raise SystemExit(78)
import psycopg
import pytest
if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11 or newer is required")
'
}
OPTIMIZE_STATUS=0
if PYTHONOPTIMIZE=1 validate_ppl_python; then
  echo "PYTHONOPTIMIZE=1 rejection probe unexpectedly passed" >&2
  exit 2
else
  OPTIMIZE_STATUS=$?
fi
if [[ "$OPTIMIZE_STATUS" -ne 78 ]]; then
  echo "PYTHONOPTIMIZE=1 rejection probe returned $OPTIMIZE_STATUS, expected 78" >&2
  exit 2
fi
validate_ppl_python
supabase stop
supabase start
supabase db reset --local --no-seed

PPL_E2E="$PWD/.superpowers/sdd/ppl-offer-decision-m1/e2e-comparison.json"
PPL_SWIFT_BRIDGE="$PWD/ios/EvidenceLedger/Tests/PplDecisionGeneratedFixtures.swift"
test ! -e "$PPL_SWIFT_BRIDGE"
cleanup_ppl_bridge() { rm -f "$PPL_SWIFT_BRIDGE"; }
trap cleanup_ppl_bridge EXIT INT TERM

rm -f "$PPL_E2E"
PPL_E2E_OUTPUT="$PPL_E2E" "$PYTHON" \
  -m pytest db/tests/test_ppl_offer_m1_e2e.py -q
test -s "$PPL_E2E"
"$PYTHON" \
  scripts/build_ppl_swift_fixture_bridge.py \
  --fixtures tests/fixtures/ppl_offer_api_v1 \
  --e2e "$PPL_E2E" --output "$PPL_SWIFT_BRIDGE"
test -s "$PPL_SWIFT_BRIDGE"

"$PYTHON" -m pytest db/tests -v
PPL_GATE_D="$PPL_GATE_D" "$PYTHON" -m pytest import/tests -v
"$PYTHON" -m pytest \
  tests/unit/test_ppl_offer_api_golden.py \
  tests/unit/test_ppl_swift_fixture_bridge.py \
  tests/unit/test_configure_ppl_decision_policy.py \
  tests/unit/test_ppl_offer_measurement.py -q
cd ios/EvidenceLedger && xcodegen generate
cd ../..
xcodebuild -project ios/EvidenceLedger/EvidenceLedger.xcodeproj \
  -scheme EvidenceLedger \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test
"$PYTHON" scripts/ci_smoke.py
cleanup_ppl_bridge
trap - EXIT INT TERM
test ! -e "$PPL_SWIFT_BRIDGE"
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git status --short --branch
```

The literal `PYTHONOPTIMIZE=1 validate_ppl_python` probe must return exactly 78;
zero or any other status exits 2 before the first `supabase` command. The
following unmodified-environment call makes an acceptance run launched with
`PYTHONOPTIMIZE=1` also exit before `supabase stop`, so reset is unreachable
with optimized assertions.

Every command must exit zero and report zero failures. A stale container, absent
simulator, missing owner gate, missing bridge cleanup, absent dynamic artifact,
or unexpected skip is an actual blocked status, not acceptance. Record the
accepted `PPL_GATE_D` value and the `pytest` pass/skip counts in scratch. In
`manual_csv_xlsx`, the parity test must pass and may not skip; in
`manual_only`, its one file-lane test must be the sole expected skip.

## Step 4: Explicit absence and privilege gates

```bash
rg -n -i 'labangba|naver.*datalab|cookie|captcha|scrap|provider.*(url|key)|service.role' \
  supabase import ios scripts tests
rg -n '\.(insert|update|delete|upsert)\(' ios/EvidenceLedger/Sources
rg -n '\.rpc\(' ios/EvidenceLedger/Sources
rg -n 'app|decision' supabase/config.toml
env -u GIT_INDEX_FILE git ls-files 'data/**' '*.xlsx' \
  'ios/EvidenceLedger/Sources/Config.plist'
```

Review matches contextually. Direct iOS mutation and tracked real-data scans
must be empty. RPC names must equal the contract allowlist. `app`/`decision`
must be absent from the exposed-schema value. Also query effective catalog ACLs
and require: authenticated can execute only approved exact signatures; viewer
mutations fail; receipts/decision tables have no direct client access; all
exposed views are invoker or explicit member-checking definer reads.

Run the executable privilege pins rather than substituting an ad-hoc catalog
spot check:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_rls_grants.py \
  db/tests/test_ppl_offer_api_contract.py \
  db/tests/test_ppl_offer_write_path.py \
  db/tests/test_ppl_offer_evaluation.py -q
rg -n '^\s*exposed_schemas\s*=' supabase/config.toml
```

The contract test enumerates every approved `(schema,function,
identity_arguments)` tuple from `ppl-offer-api-v1`, compares it with effective
catalog privileges, rejects helper/private execute grants, and pins table ACL,
RLS, view-security, and definer posture. The idempotency test pins same-request
replay, changed-payload conflict, stale head, one evidence root, one booking
winner, and confirmed-absent receipt recovery. A missing named test is a
Task-1/2/3 blocker, not permission to replace it with prose.

## Step 5: Independent branch verification

Launch fresh read-only independent verification over the full Tasks 1–5 range.
Require separate verdicts for contract/spec, RLS/grants/view nesting,
authorization-before-parse, receipt privacy/recovery, immutable revisions and
concurrency, VAT/formula/action/rounding, table-specific cutoff, snapshot/hash,
import prevalidation/atomicity/evidence, R-DATA, Swift decimal/recovery/fail-
closed Korean UI, and provider absence. Record GO/NITS/FAIL with file:line and
command output in scratch. Confirm the verifier process actually exits. A
finding in a Task-1–5 file returns to that owning task: amend its single commit,
rerun its gate, obtain fresh GO, and restart Task 6 from reset. A finding in an
uncommitted Task-6 file is fixed before the one Task-6 commit. If review occurs
after that commit, fix only Task-6 files and use `git commit --amend --no-edit`;
never append a focused-fix commit. The complete range must return GO.

## Step 6: Truth sync

Only after fresh evidence:

- change `docs/MANUAL.md` PPL decision sections from `[예정]` to `[사용 가능]`
  only for screens/flows actually demonstrated; keep provider, probability,
  comparables, outcomes, chat, learning, and model work `[예정]`; retain
  `[소유자 확정 전]` for any unruled behavior;
- document exact member provisioning, policy activation, signed import,
  ambiguous-command recovery, reset, and troubleshooting in `OPERATIONS.md`;
- update `ARCHITECTURE.md` topology, read/write paths, invariants, files, and
  fresh command-backed counts; bump both stamps to the verified pre-doc commit;
- update `README.md` as a human-owned comparison workflow, never autonomous
  purchase or probabilistic recommendation;
- check only Tasks 1–6 items actually proven in the master plan.

## Step 7: Single acceptance commit and stop

Stage only the named fixture/test/truth files and master plan; scratch and the
generated Swift bridge must be absent. Create exactly one Task-6 commit. Any
later Task-6-only correction amends it and never appends a second commit:

```bash
test ! -e ios/EvidenceLedger/Tests/PplDecisionGeneratedFixtures.swift
env -u GIT_INDEX_FILE git add scripts/extract_ppl_offer_api_golden.py \
  scripts/build_ppl_swift_fixture_bridge.py \
  tests/unit/test_ppl_offer_api_golden.py \
  tests/unit/test_ppl_swift_fixture_bridge.py tests/fixtures/ppl_offer_api_v1 \
  db/tests/test_ppl_offer_m1_e2e.py \
  import/tests/test_ppl_offer_contract_parity.py \
  ios/EvidenceLedger/Tests/PplDecisionContractParityTests.swift \
  ARCHITECTURE.md OPERATIONS.md docs/MANUAL.md README.md \
  docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-milestone1.md
env -u GIT_INDEX_FILE git commit -m "docs: close PPL offer decision milestone 1"
```

Stop before push/merge. Request separate owner publication authorization. Do
not start provider, market, comparable, outcome, chat, or model work.
