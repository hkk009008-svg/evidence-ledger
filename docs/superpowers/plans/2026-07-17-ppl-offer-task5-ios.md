# PPL Offer Task 5 — Korean SwiftUI Workflow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development`, `superpowers:test-driven-development`,
> and `superpowers:verification-before-completion`. Steps use checkbox (`- [ ]`)
> syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`7393fdca4cb1a957c5a6ec5b1ff277a09666d42c5ee470f6535dd0c5e0e8dc34`.

**Status:** **DISPATCH BLOCKED on Task 3 GO and Task 4/Gate-D disposition.** DTO,
error, recovery, and fail-closed shell design may be reviewed now; this plan
does not claim an active engine or input format.

**Goal:** Add a capability-gated Korean `PPL 판단` workflow that transports
exact canonical strings/IDs, displays only server-sealed results, recovers
ambiguous commands with the same UUID/envelope, and keeps calculated posture
visually and behaviorally separate from owner action.

**Architecture:** One typed API actor wraps the reviewed RPC allowlist; closed
Codable DTOs mirror v1; `@MainActor @Observable` models own explicit screen
state; a protected journal owns command ambiguity. Swift validates/delivers
input but performs no business formula, action, budget, break-even, scenario,
or ceiling calculation.

## Files

- Create: `ios/EvidenceLedger/Sources/Models/CanonicalDecimal.swift`
- Create: `ios/EvidenceLedger/Sources/Models/PplDecisionWire.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionAPI.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionModel.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDraftValidation.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplPendingCommandJournal.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionViews.swift`
- Create: `ios/EvidenceLedger/Tests/PplDecisionDecodingTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplDecisionModelTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplDecisionPresentationTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplDraftValidationTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplPendingCommandTests.swift`
- Modify: `ios/EvidenceLedger/Sources/EvidenceLedgerApp.swift`

Do not modify `SlotPnl.swift`, `AppConfig.swift`, `Config.plist`,
`Config.sample.plist`, `Info.plist`, `Supa.swift`, or `project.yml`. XcodeGen's
existing recursive `Sources` and `Tests` entries include every file above, so a
worker has no project-file judgment to make.

## Exact transport interfaces

```swift
protocol PplDecisionFetching: Sendable {
    func capabilities() async throws -> PplReadEnvelope<PplDecisionCapabilities>
    func commandResult(_ request: PplCommandResultRequest) async throws -> PplReadEnvelope<PplCommandResult>
    func referenceData(_ request: PplReferenceRequest) async throws -> PplReadEnvelope<PplReferencePage>
    func scenarioRequirements(_ request: PplScenarioRequirementsRequest) async throws -> PplReadEnvelope<PplScenarioRequirementsPage>
    func choiceSetCards(_ request: PplChoiceSetCardsRequest) async throws -> PplReadEnvelope<PplChoiceSetCardPage>
    func comparison(_ request: PplComparisonRequest) async throws -> PplReadEnvelope<PplComparison>
    func evidence(_ request: PplEvidenceRequest) async throws -> PplReadEnvelope<PplEvidencePage>
    func revisionHistory(_ request: PplRevisionHistoryRequest) async throws -> PplReadEnvelope<PplRevisionHistoryPage>
}

protocol PplDecisionMutating: Sendable {
    func createVendor(_ command: PplCommand<PplCreateVendorBody>) async throws -> PplCommandEnvelope<PplVendorResult>
    func reviseVendor(_ command: PplCommand<PplReviseVendorBody>) async throws -> PplCommandEnvelope<PplVendorResult>
    func createChoiceSet(_ command: PplCommand<PplCreateChoiceSetBody>) async throws -> PplCommandEnvelope<PplChoiceSetResult>
    func reviseChoiceSet(_ command: PplCommand<PplReviseChoiceSetBody>) async throws -> PplCommandEnvelope<PplChoiceSetResult>
    func recordOffer(_ command: PplCommand<PplOfferRevisionBody>) async throws -> PplCommandEnvelope<PplOfferRevisionResult>
    func recordScenarios(_ command: PplCommand<PplManualScenariosBody>) async throws -> PplCommandEnvelope<PplScenarioResult>
    func sealEvaluation(_ command: PplCommand<PplSealEvaluationBody>) async throws -> PplCommandEnvelope<PplSealedComparison>
    func recordOwnerDecision(_ command: PplCommand<PplOwnerDecisionBody>) async throws -> PplCommandEnvelope<PplOwnerDecisionResult>
}

protocol PplPendingCommandResubmitting: Sendable {
    func resubmitPersisted(_ pending: PplPendingCommand) async throws -> PplAppliedOutcome
}

enum PplAppliedResult: Sendable {
    case vendor(PplVendorResult), choiceSet(PplChoiceSetResult)
    case offer(PplOfferRevisionResult), scenarios(PplScenarioResult)
    case sealed(PplSealedComparison), ownerDecision(PplOwnerDecisionResult)
    static func decode(_ raw:PplRawJSON,operation:PplCommandOperation) throws -> Self {
        let encoder=JSONEncoder();encoder.outputFormatting=[.sortedKeys,.withoutEscapingSlashes]
        let bytes=try encoder.encode(raw)
        switch operation {
        case .createVendor,.reviseVendor:return .vendor(try JSONDecoder.pplStrict.decode(PplVendorResult.self,from:bytes))
        case .createChoiceSet,.reviseChoiceSet:return .choiceSet(try JSONDecoder.pplStrict.decode(PplChoiceSetResult.self,from:bytes))
        case .recordOffer:return .offer(try JSONDecoder.pplStrict.decode(PplOfferRevisionResult.self,from:bytes))
        case .recordScenarios:return .scenarios(try JSONDecoder.pplStrict.decode(PplScenarioResult.self,from:bytes))
        case .sealEvaluation:
            let value=try JSONDecoder.pplStrict.decode(PplSealedComparison.self,from:bytes);try value.validateManualContract();return .sealed(value)
        case .recordOwnerDecision:return .ownerDecision(try JSONDecoder.pplStrict.decode(PplOwnerDecisionResult.self,from:bytes))
        }
    }
}
struct PplAppliedOutcome: Sendable { let replayed:Bool; let result:PplAppliedResult }
```

Policy create/approve/activate and import approval are deliberately absent.
`PplDecisionAPI` is an actor conforming to both protocols. Its initializer is
`init(client: SupabaseClient = Supa.client, decoder: JSONDecoder = .postgrest)`.
Each method calls exactly the API operation with argument key `p_request` or
`p_command`; no dynamic operation string is accepted outside a private enum.

## Step 1: Write closed scalar and DTO tests first

- [ ] `CanonicalDecimal.swift` contains these exact public value semantics:

```swift
import Foundation

struct PplInt64ID: Codable, Hashable, Sendable, Comparable, Identifiable {
    let rawValue: Int64
    var id: Int64 { rawValue }
    init(_ rawValue: Int64) throws {
        guard rawValue > 0 else { throw PplContractError.invalidID }
        self.rawValue = rawValue
    }
    init(from decoder: Decoder) throws {
        let value = try decoder.singleValueContainer().decode(Int64.self)
        try self.init(value)
    }
    func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer(); try c.encode(rawValue)
    }
    static func < (l: Self, r: Self) -> Bool { l.rawValue < r.rawValue }
}

struct CanonicalDecimalString: Codable, Hashable, Sendable {
    let rawValue: String
    init(_ rawValue: String) throws {
        let pattern = #"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$"#
        guard rawValue.range(of: pattern, options: .regularExpression) != nil,
              rawValue != "-0", Decimal(string: rawValue, locale: Locale(identifier: "en_US_POSIX")) != nil
        else { throw PplContractError.invalidDecimal }
        self.rawValue = rawValue
    }
    init(from decoder: Decoder) throws {
        try self.init(try decoder.singleValueContainer().decode(String.self))
    }
    func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer(); try c.encode(rawValue)
    }
    var decimal: Decimal { Decimal(string: rawValue, locale: Locale(identifier: "en_US_POSIX"))! }
}

enum PplExactKRW {
    static func string(_ value: CanonicalDecimalString?) -> String {
        guard let value else { return "—" }
        let formatter = NumberFormatter()
        formatter.locale = Locale(identifier: "ko_KR")
        formatter.numberStyle = .decimal
        formatter.maximumFractionDigits = 0
        formatter.minimumFractionDigits = 0
        formatter.roundingMode = .down
        return (formatter.string(from: value.decimal as NSDecimalNumber) ?? "검증 실패") + "원"
    }
}
```

No initializer accepts `Double`. Decision code has no `Double` property. The
`.down` formatter does not implement business rounding: server-returned money is
already zero-scale and tests reject a fractional decision-money field.

The raw-string regex above intentionally contains **one** backslash before the
dot: `#"...\.[0-9]+..."#`. In a Swift raw string that produces the regex token
`\.` and therefore matches a literal decimal point. `#"...\\...."#` is
forbidden because it would match a backslash plus an arbitrary character.

- [ ] Add these literal scalar and arbitrary-raw-key tests to
  `PplDecisionDecodingTests.swift`; they are not a prose checklist:

```swift
import XCTest
@testable import EvidenceLedger

final class PplDecisionDecodingTests: XCTestCase {
    private let decoder = JSONDecoder.pplStrict

    private func sealedComparison(
        scenarioSetJSON: String,
        action: String,
        missingFieldsJSON: String
    ) -> Data {
        Data("""
        {"evaluation_batch_id":701,"choice_set_id":101,"choice_set_revision_id":102,
         "formula_version_id":501,"risk_policy_id":511,"policy_activation_id":521,
         "decision_cutoff_at":"2026-01-02T03:04:05Z",
         "snapshot_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
         "snapshot_hash_contract":"pg-jsonb-text-v1","evidence_mode":"manual_scenarios",
         "stale":false,"owner_decision":null,"items":[
          {"offer_evaluation_id":702,"option_id":601,"option_key":"option_demo",
           "offer_revision_id":602,"scenario_set_id":\(scenarioSetJSON),
           "quoted_base_amount":"1000","nonrecoverable_vat_amount":"0",
           "agency_fee":"0","production_cost":"0","other_cost":"0",
           "all_in_cost":"1000","downside_contribution":null,
           "base_contribution":null,"upside_contribution":null,
           "downside_profit":null,"base_profit":null,"upside_profit":null,
           "downside_loss":null,"required_contribution_to_break_even":null,
           "break_even_incremental_settled_sales":null,
           "break_even_incremental_settled_units":null,
           "scenario_based_quote_ceiling":null,"manual_policy_action":"\(action)",
           "reason_codes":["missing_critical_term"],
           "missing_fields":\(missingFieldsJSON),"probability_of_profit":null,
           "quantile_low":null,"quantile_high":null,
           "created_at":"2026-01-02T03:04:05Z"}
         ]}
        """.utf8)
    }

    func testCanonicalDecimalAcceptsExactGrammar() throws {
        for value in ["0", "1", "-1", "0.0", "-0.0", "1.5", "-0.5",
                      "9223372036854775807", "1234567890.000001"] {
            XCTAssertEqual(try CanonicalDecimalString(value).rawValue, value, value)
            let data = try XCTUnwrap("\"\(value)\"".data(using: .utf8))
            XCTAssertEqual(try decoder.decode(CanonicalDecimalString.self, from: data).rawValue,
                           value, value)
        }
    }

    func testCanonicalDecimalRejectsEverythingOutsideGrammar() throws {
        for value in ["", "00", "01", "-01", "+1", ".1", "1.", "1e2",
                      "1E2", "-0", "NaN", "Infinity", "-Infinity",
                      " 1", "1 ", "1\\x5"] {
            XCTAssertThrowsError(try CanonicalDecimalString(value), value)
        }
        for json in ["1", "1.5", "null", "true"] {
            XCTAssertThrowsError(try decoder.decode(
                CanonicalDecimalString.self,
                from: try XCTUnwrap(json.data(using: .utf8))
            ), json)
        }
    }

    func testInt64IDIsLosslessAndPositive() throws {
        let max = Data("9223372036854775807".utf8)
        XCTAssertEqual(try decoder.decode(PplInt64ID.self, from: max).rawValue, Int64.max)
        for json in ["0", "-1", "1.5", "9223372036854775808", "\"1\""] {
            XCTAssertThrowsError(try decoder.decode(PplInt64ID.self, from: Data(json.utf8)), json)
        }
    }

    func testCommandEnvelopeDecodesRequestIDAndTypedIDMappingsFromAPIJSON() throws {
        let choice = try decoder.decode(
            PplCommandEnvelope<PplChoiceSetResult>.self,
            from: Data(#"{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","replayed":false,"data":{"choice_set_id":101,"choice_set_revision_id":102,"revision_no":1,"lifecycle_status":"opened","target_ids":[{"client_ref":"target_demo","target_id":103}]},"warnings":[]}"#.utf8)
        )
        XCTAssertEqual(choice.requestID.rawValue.uuidString.lowercased(),
                       "11111111-1111-4111-8111-111111111111")
        XCTAssertEqual(choice.data.choiceSetID.rawValue, 101)
        XCTAssertEqual(choice.data.choiceSetRevisionID.rawValue, 102)
        XCTAssertEqual(choice.data.targetIDs.map(\.targetID.rawValue), [103])
        XCTAssertEqual(choice.data.targetIDs.map(\.clientRef), ["target_demo"])

        let offer = try decoder.decode(
            PplOfferRevisionResult.self,
            from: Data(#"{"choice_set_id":101,"option_id":601,"offer_revision_id":602,"revision_no":1,"state":"confirmed","deliverable_ids":[{"client_ref":"deliverable_demo","deliverable_id":603}],"constraint_fact_ids":[604]}"#.utf8)
        )
        XCTAssertEqual(offer.deliverableIDs.map(\.deliverableID.rawValue), [603])
        XCTAssertEqual(offer.deliverableIDs.map(\.clientRef), ["deliverable_demo"])

        let scenarios = try decoder.decode(
            PplScenarioResult.self,
            from: Data(#"{"scenario_set_id":603,"choice_set_revision_id":102,"offer_revision_id":602,"formula_version_id":501,"scenario_mode":"target_lines","baseline_ids":[{"client_ref":"baseline_demo","baseline_id":604}],"scenario_value_ids":[605,606,607]}"#.utf8)
        )
        XCTAssertEqual(scenarios.baselineIDs.map(\.baselineID.rawValue), [604])
        XCTAssertEqual(scenarios.baselineIDs.map(\.clientRef), ["baseline_demo"])
        XCTAssertEqual(scenarios.scenarioValueIDs.map(\.rawValue), [605, 606, 607])
    }

    func testSealedComparisonDecodesVATAndSHA256AcronymsFromAPIJSON() throws {
        let json = Data(#"""
        {"evaluation_batch_id":701,"choice_set_id":101,"choice_set_revision_id":102,
         "formula_version_id":501,"risk_policy_id":511,"policy_activation_id":521,
         "decision_cutoff_at":"2026-01-02T03:04:05Z",
         "snapshot_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
         "snapshot_hash_contract":"pg-jsonb-text-v1","evidence_mode":"manual_scenarios",
         "stale":false,"owner_decision":null,"items":[
          {"offer_evaluation_id":702,"option_id":601,"option_key":"option_demo",
           "offer_revision_id":602,"scenario_set_id":603,"quoted_base_amount":"1000",
           "nonrecoverable_vat_amount":"100","agency_fee":null,"production_cost":null,
           "other_cost":null,"all_in_cost":"1100","downside_contribution":null,
           "base_contribution":null,"upside_contribution":null,"downside_profit":null,
           "base_profit":null,"upside_profit":null,"downside_loss":null,
           "required_contribution_to_break_even":null,
           "break_even_incremental_settled_sales":null,
           "break_even_incremental_settled_units":null,
           "scenario_based_quote_ceiling":null,"manual_policy_action":"TEST",
           "reason_codes":[],"missing_fields":[],"probability_of_profit":null,
           "quantile_low":null,"quantile_high":null,"created_at":"2026-01-02T03:04:05Z"}
         ]}
        """#.utf8)
        let value = try decoder.decode(PplSealedComparison.self, from: json)
        XCTAssertEqual(value.snapshotSHA256.rawValue,
                       "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
        XCTAssertEqual(value.items.first?.nonrecoverableVATAmount?.rawValue, "100")
        try value.validateManualContract()
    }

    func testMissingScenarioNullDecodesOnlyWithNeedsInfoAndNamedMissingField() throws {
        let missing = #"[{"code":"missing_scenario","path":"/scenarios","scope_id":602}]"#
        let value = try decoder.decode(
            PplSealedComparison.self,
            from: sealedComparison(
                scenarioSetJSON: "null", action: "NEEDS_INFO",
                missingFieldsJSON: missing))
        XCTAssertNil(value.items.first?.scenarioSetID)
        XCTAssertEqual(value.items.first?.manualPolicyAction, .needsInfo)
        XCTAssertEqual(value.items.first?.missingFields.map(\.code), [.scenario])
        try value.validateManualContract()
    }

    func testScenarioBindingInvariantRejectsEveryInvalidNullCombination() throws {
        let missing = #"[{"code":"missing_scenario","path":"/scenarios","scope_id":602}]"#
        let rows = [
            sealedComparison(
                scenarioSetJSON: "null", action: "TEST",
                missingFieldsJSON: missing),
            sealedComparison(
                scenarioSetJSON: "null", action: "NEEDS_INFO",
                missingFieldsJSON: "[]"),
            sealedComparison(
                scenarioSetJSON: "603", action: "NEEDS_INFO",
                missingFieldsJSON: missing),
        ]
        for data in rows {
            let value = try decoder.decode(PplSealedComparison.self, from: data)
            XCTAssertThrowsError(try value.validateManualContract()) { error in
                XCTAssertEqual(error as? PplContractError,
                               .invalidScenarioBinding)
            }
        }
    }

    func testTypedIDMappingsRejectMalformedScalarShapes() throws {
        let invalidChoice = Data(#"{"choice_set_id":101,"choice_set_revision_id":102,"revision_no":1,"lifecycle_status":"opened","target_ids":[{"client_ref":7,"target_id":103}]}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(PplChoiceSetResult.self, from: invalidChoice))

        let invalidOffer = Data(#"{"choice_set_id":101,"option_id":601,"offer_revision_id":602,"revision_no":1,"state":"confirmed","deliverable_ids":[{"client_ref":"deliverable_demo","deliverable_id":0}],"constraint_fact_ids":[604]}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(PplOfferRevisionResult.self, from: invalidOffer))

        let invalidScenarios = Data(#"{"scenario_set_id":603,"choice_set_revision_id":102,"offer_revision_id":602,"formula_version_id":501,"scenario_mode":"target_lines","baseline_ids":[{"client_ref":"baseline_demo","baseline_id":"604"}],"scenario_value_ids":[605,606,607]}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(PplScenarioResult.self, from: invalidScenarios))
    }

    func testRawKeyPreflightRejectsMissingNestedMappingKey() throws {
        let json = Data(#"{"choice_set_id":101,"choice_set_revision_id":102,"revision_no":1,"lifecycle_status":"opened","target_ids":[{"client_ref":"target_demo"}]}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(PplChoiceSetResult.self, from: json)) { error in
            XCTAssertEqual(error as? PplContractError,
                           .missingKeys(path: "/target_ids/0", keys: ["target_id"]))
        }
    }

    func testRawKeyPreflightRejectsArbitraryUnknownTopLevelKey() throws {
        let json = Data(#"{"schema_version":1,"data":{"state":"confirmed_absent","response":null},"warnings":[],"attacker_key":true}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(
            PplReadEnvelope<PplCommandResult>.self, from: json
        )) { error in
            XCTAssertEqual(error as? PplContractError,
                           .unexpectedKeys(path: "/", keys: ["attacker_key"]))
        }
    }

    func testRawKeyPreflightRejectsArbitraryUnknownNestedKey() throws {
        let json = Data(#"{"schema_version":1,"data":{"state":"confirmed_absent","response":null,"future_key":1},"warnings":[]}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(
            PplReadEnvelope<PplCommandResult>.self, from: json
        )) { error in
            XCTAssertEqual(error as? PplContractError,
                           .unexpectedKeys(path: "/data", keys: ["future_key"]))
        }
    }

    func testTypedCodingKeysCannotHideUnknownRawKey() throws {
        let json = Data(#"{"state":"confirmed_absent","response":null,"zzz":0}"#.utf8)
        XCTAssertThrowsError(try decoder.decode(PplCommandResult.self, from: json))
    }
}
```

Every closed DTO uses the following literal `AnyCodingKey` preflight **before**
asking for its typed `CodingKeys` container. This is the only permitted helper;
checking `KeyedDecodingContainer<CodingKeys>.allKeys` is forbidden because that
container silently omits arbitrary keys that cannot initialize `CodingKeys`.

```swift
struct AnyCodingKey: CodingKey, Hashable, Sendable {
    let stringValue: String
    let intValue: Int?

    init?(stringValue: String) { self.stringValue = stringValue; self.intValue = nil }
    init?(intValue: Int) { self.stringValue = String(intValue); self.intValue = intValue }
    init(_ string: String) { self.stringValue = string; self.intValue = nil }
}

extension Decoder {
    func requireExactly(_ allowed: Set<String>, path: String) throws {
        let raw = try container(keyedBy: AnyCodingKey.self)
        let actual = Set(raw.allKeys.map(\.stringValue))
        let extras = actual.subtracting(allowed).sorted()
        guard extras.isEmpty else {
            throw PplContractError.unexpectedKeys(path: path, keys: extras)
        }
        let missing = allowed.subtracting(actual).sorted()
        guard missing.isEmpty else {
            throw PplContractError.missingKeys(path: path, keys: missing)
        }
    }
}
```

The complete source manifest below applies this exact dynamic-key principle once
to the full raw object graph through `PplWireShape`, then performs typed decode;
no typed `CodingKeys.allKeys` check is used. Optional wire values are still
required keys whose values may be JSON null. The PostgREST decoder decodes outer
`code/details/hint/message`, then nested details, requires nested code equals
message and hint equals `ppl-offer-api-v1`, rejects unknown stable codes, and
keeps the stable code separate from Korean display text.

### Binding full-file DTO patch

- [ ] Create `PplDecisionWire.swift` from the following full-file body. Do not
  replace a closed enum with `String`, an ID with `Int`, or a decimal with
  `Double`. `PplWireShape` walks the raw object graph decoded with
  `AnyCodingKey`, rejects extra/missing keys at every nested level, and only then
  invokes the typed decoder.

```swift
import Foundation

struct AnyCodingKey: CodingKey, Hashable, Sendable {
    let stringValue: String
    let intValue: Int?
    init?(stringValue: String) { self.stringValue=stringValue;intValue=nil }
    init?(intValue: Int) { stringValue=String(intValue);self.intValue=intValue }
    init(_ string: String) { stringValue=string;intValue=nil }
}

indirect enum PplRawJSON: Codable, Equatable, Sendable {
    case object([String: PplRawJSON])
    case array([PplRawJSON])
    case string(String)
    case number(Decimal)
    case bool(Bool)
    case null

    init(from decoder: Decoder) throws {
        if let c = try? decoder.container(keyedBy: AnyCodingKey.self) {
            var value: [String: PplRawJSON] = [:]
            for key in c.allKeys { value[key.stringValue] = try c.decode(Self.self, forKey: key) }
            self = .object(value); return
        }
        if var c = try? decoder.unkeyedContainer() {
            var value: [PplRawJSON] = []
            while !c.isAtEnd { value.append(try c.decode(Self.self)) }
            self = .array(value); return
        }
        let c = try decoder.singleValueContainer()
        if c.decodeNil() { self = .null }
        else if let value = try? c.decode(Bool.self) { self = .bool(value) }
        else if let value = try? c.decode(Decimal.self) { self = .number(value) }
        else { self = .string(try c.decode(String.self)) }
    }

    func encode(to encoder: Encoder) throws {
        switch self {
        case .object(let value): var c = encoder.container(keyedBy: AnyCodingKey.self); for key in value.keys.sorted() { try c.encode(value[key]!, forKey: AnyCodingKey(key)) }
        case .array(let value): var c = encoder.unkeyedContainer(); for item in value { try c.encode(item) }
        case .string(let value): var c = encoder.singleValueContainer(); try c.encode(value)
        case .number(let value): var c = encoder.singleValueContainer(); try c.encode(value)
        case .bool(let value): var c = encoder.singleValueContainer(); try c.encode(value)
        case .null: var c = encoder.singleValueContainer(); try c.encodeNil()
        }
    }
}

indirect enum PplWireShape: Sendable {
    case any
    case value
    case nullable(PplWireShape)
    case array(PplWireShape)
    case object([String: PplWireShape])

    func validate(_ raw: PplRawJSON, path: String = "/") throws {
        switch self {
        case .any: return
        case .value:
            if case .object = raw { throw PplContractError.invalidType(path: path) }
            if case .array = raw { throw PplContractError.invalidType(path: path) }
            if case .null = raw { throw PplContractError.invalidType(path: path) }
        case .nullable(let shape):
            if case .null = raw { return }
            try shape.validate(raw, path: path)
        case .array(let item):
            guard case .array(let values) = raw else { throw PplContractError.invalidType(path: path) }
            for (index, value) in values.enumerated() { try item.validate(value, path: "\(path)/\(index)") }
        case .object(let fields):
            guard case .object(let values) = raw else { throw PplContractError.invalidType(path: path) }
            let actual = Set(values.keys), allowed = Set(fields.keys)
            let extras = actual.subtracting(allowed).sorted()
            guard extras.isEmpty else { throw PplContractError.unexpectedKeys(path: path, keys: extras) }
            let missing = allowed.subtracting(actual).sorted()
            guard missing.isEmpty else { throw PplContractError.missingKeys(path: path, keys: missing) }
            for key in fields.keys.sorted() {
                try fields[key]!.validate(values[key]!, path: path == "/" ? "/\(key)" : "\(path)/\(key)")
            }
        }
    }
}

protocol PplWireDecodable: Decodable { static var wireShape: PplWireShape { get } }

enum PplWireKey {
    // These are every all-uppercase acronym used by a PPL API response DTO
    // decoded through PplStrictDecoder. Words such as `ko` intentionally remain
    // normal camel words because the Swift properties use spellings like `messageKo`.
    private static let acronyms = ["id":"ID", "ids":"IDs", "vat":"VAT", "sha256":"SHA256"]

    static func decodedPropertyName(for wireName: String) -> String {
        let words = wireName.split(separator:"_", omittingEmptySubsequences:false)
        guard words.count > 1, let first = words.first, !first.isEmpty,
              words.dropFirst().allSatisfy({ !$0.isEmpty }) else { return wireName }
        return String(first) + words.dropFirst().map { word in
            if let acronym = acronyms[String(word)] { return acronym }
            return word.prefix(1).uppercased() + String(word.dropFirst())
        }.joined()
    }
}

struct PplStrictDecoder: Sendable {
    func decode<T: PplWireDecodable>(_ type: T.Type, from data: Data) throws -> T {
        let rawDecoder = JSONDecoder(); rawDecoder.nonConformingFloatDecodingStrategy = .throw
        let raw = try rawDecoder.decode(PplRawJSON.self, from: data)
        try T.wireShape.validate(raw)
        let typed = JSONDecoder()
        typed.keyDecodingStrategy = .custom { codingPath in
            AnyCodingKey(PplWireKey.decodedPropertyName(for: codingPath.last!.stringValue))
        }
        typed.nonConformingFloatDecodingStrategy = .throw
        return try typed.decode(T.self, from: data)
    }
}

extension JSONDecoder { static let pplStrict = PplStrictDecoder() }
extension PplInt64ID: PplWireDecodable { static let wireShape: PplWireShape = .value }
extension CanonicalDecimalString: PplWireDecodable { static let wireShape: PplWireShape = .value }

enum PplContractError: Error, Equatable, Sendable {
    case invalidID, invalidDecimal, invalidUUID, invalidTimestamp, invalidDate, invalidSHA256
    case invalidSchema, invalidRecoveryShape, invalidErrorEnvelope, invalidManualProbability, invalidMoneyScale
    case invalidScenarioBinding
    case invalidType(path: String)
    case unexpectedKeys(path: String, keys: [String])
    case missingKeys(path: String, keys: [String])
}

struct PplUUID: Codable, Hashable, Sendable {
    let rawValue: UUID
    init(_ value: UUID) { rawValue = value }
    init(from decoder: Decoder) throws {
        let text = try decoder.singleValueContainer().decode(String.self)
        guard text == text.lowercased(), let value = UUID(uuidString: text),
              value.uuidString.lowercased() == text else { throw PplContractError.invalidUUID }
        rawValue = value
    }
    func encode(to encoder: Encoder) throws { var c = encoder.singleValueContainer(); try c.encode(rawValue.uuidString.lowercased()) }
}

private enum PplTemporal {
    static func timestamp(_ value: String) -> Date? {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = value.contains(".")
            ? [.withInternetDateTime, .withFractionalSeconds]
            : [.withInternetDateTime]
        return formatter.date(from: value)
    }
    static func date(_ value: String) -> Date? {
        let formatter = DateFormatter(); formatter.calendar = Calendar(identifier:.gregorian)
        formatter.locale = Locale(identifier:"en_US_POSIX"); formatter.timeZone = TimeZone(secondsFromGMT:0)
        formatter.dateFormat = "yyyy-MM-dd"; formatter.isLenient = false
        guard let parsed = formatter.date(from:value), formatter.string(from:parsed) == value else { return nil }
        return parsed
    }
}
struct PplTimestamp: Codable, Hashable, Sendable {
    let rawValue: String
    init(_ value: String) throws { guard value.range(of: #"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z$"#, options: .regularExpression) != nil, PplTemporal.timestamp(value) != nil else { throw PplContractError.invalidTimestamp }; rawValue = value }
    init(from decoder: Decoder) throws { try self.init(try decoder.singleValueContainer().decode(String.self)) }
    func encode(to encoder: Encoder) throws { var c = encoder.singleValueContainer(); try c.encode(rawValue) }
    var dateValue: Date { PplTemporal.timestamp(rawValue)! }
}
struct PplDate: Codable, Hashable, Sendable {
    let rawValue: String
    init(_ value: String) throws { guard value.range(of: #"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"#, options: .regularExpression) != nil, PplTemporal.date(value) != nil else { throw PplContractError.invalidDate }; rawValue = value }
    init(from decoder: Decoder) throws { try self.init(try decoder.singleValueContainer().decode(String.self)) }
    func encode(to encoder: Encoder) throws { var c = encoder.singleValueContainer(); try c.encode(rawValue) }
}
struct PplSHA256: Codable, Hashable, Sendable {
    let rawValue: String
    init(_ value: String) throws { guard value.range(of: #"^[0-9a-f]{64}$"#, options: .regularExpression) != nil else { throw PplContractError.invalidSHA256 }; rawValue = value }
    init(from decoder: Decoder) throws { try self.init(try decoder.singleValueContainer().decode(String.self)) }
    func encode(to encoder: Encoder) throws { var c = encoder.singleValueContainer(); try c.encode(rawValue) }
}

enum PplFeatureStatus: String, Codable, Hashable, Sendable { case infrastructureOnly = "infrastructure_only", policyInactive = "policy_inactive", active }
enum PplMemberState: String, Codable, Hashable, Sendable { case owner, viewer, nonmember, revoked }
enum PplInitialFormatStatus: String, Codable, Hashable, Sendable { case ownerRulingRequired = "owner_ruling_required", manualOnly = "manual_only", manualCSVXLSX = "manual_csv_xlsx" }
enum PplCommandResultState: String, Codable, Hashable, Sendable { case applied, confirmedAbsent = "confirmed_absent" }
enum PplReferenceKind: String, Codable, Hashable, Sendable { case product, eligibleSlot = "eligible_slot", vendor, channel, tvShow = "tv_show" }
enum PplCommissionModel: String, Codable, Hashable, Sendable { case rate = "정률", halfSpecial = "반특", fullSpecial = "완특", directPurchase = "직매입", splitSpecial = "반반특", fixed = "정액" }
enum PplFormulaKind: String, Codable, Hashable, Sendable { case linearRate = "linear_rate", perSettledUnit = "per_settled_unit", directCampaignContribution = "direct_campaign_contribution" }
enum PplRoundingMode: String, Codable, Hashable, Sendable { case halfUp = "half_up", halfEven = "half_even", truncate }
enum PplRoundingPoint: String, Codable, Hashable, Sendable { case perLine = "per_line", finalOnly = "final_only" }
enum PplLifecycleStatus: String, Codable, Hashable, Sendable { case opened, revised, evaluating, negotiating, awaitingInfo = "awaiting_info", declined, booked, expired, cancelled, reopened }
enum PplManualPolicyAction: String, Codable, CaseIterable, Hashable, Sendable { case buy = "BUY", negotiate = "NEGOTIATE", test = "TEST", skip = "SKIP", needsInfo = "NEEDS_INFO" }
enum PplOwnerAction: String, Codable, CaseIterable, Hashable, Sendable { case acceptBuy = "accept_buy", acceptTest = "accept_test", negotiate, decline, requestInfo = "request_info", override }
enum PplScenarioMode: String, Codable, Hashable, Sendable { case targetLines = "target_lines", directCampaignContribution = "direct_campaign_contribution" }
enum PplScenario: String, Codable, Hashable, Sendable { case downside, base, upside }
enum PplEvidenceSection: String, Codable, Hashable, Sendable { case inputBindings = "input_bindings", constraints, scenarios, ledger }
enum PplEvidenceKind: String, Codable, Hashable, Sendable { case vendorRevision = "vendor_revision", choiceSetRevision = "choice_set_revision", offerRevision = "offer_revision", target, deliverable, constraint, formulaRule = "formula_rule", riskPolicy = "risk_policy", scenarioBaseline = "scenario_baseline", scenarioValue = "scenario_value", bookingSpend = "booking_spend", trustEvidence = "trust_evidence" }
enum PplHistoryEntity: String, Codable, Hashable, Sendable { case vendor, choiceSet = "choice_set", offer, scenario, evaluation, ownerDecision = "owner_decision", booking }
enum PplHistoryState: String, Codable, Hashable, Sendable {
    case active, inactive, opened, revised, evaluating, negotiating
    case awaitingInfo = "awaiting_info", declined, booked, expired, cancelled, reopened
    case draft, confirmed, withdrawn, sealed, stale
    case acceptBuy = "accept_buy", acceptTest = "accept_test", negotiate, decline
    case requestInfo = "request_info", override
}
enum PplBookingMode: String, Codable, Hashable, Sendable { case full, pilot }
enum PplCommandOperation: String, Codable, CaseIterable, Hashable, Sendable {
    case createVendor = "create_ppl_vendor", reviseVendor = "revise_ppl_vendor"
    case createChoiceSet = "create_ppl_choice_set", reviseChoiceSet = "revise_ppl_choice_set"
    case recordOffer = "record_ppl_offer_revision", recordScenarios = "record_ppl_manual_scenarios"
    case sealEvaluation = "seal_ppl_offer_evaluation", recordOwnerDecision = "record_ppl_owner_decision"
}
enum PplWarningCode: String, Codable, Hashable, Sendable {
    case keepRawProgram = "PPL_WARNING_KEEP_RAW_PROGRAM", missingOptionalTerm = "PPL_WARNING_MISSING_OPTIONAL_TERM"
    case policyInactive = "PPL_WARNING_POLICY_INACTIVE", staleDisplayOnly = "PPL_WARNING_STALE_DISPLAY_ONLY"
    case unsupportedObjective = "PPL_WARNING_UNSUPPORTED_OBJECTIVE"
}
enum PplErrorCode: String, Codable, Hashable, Error, Sendable {
    case schemaUnsupported = "PPL_SCHEMA_UNSUPPORTED", notMember = "PPL_NOT_MEMBER", notOwner = "PPL_NOT_OWNER"
    case unknownField = "PPL_UNKNOWN_FIELD", forbiddenField = "PPL_FORBIDDEN_FIELD", invalidType = "PPL_INVALID_TYPE"
    case invalidEnum = "PPL_INVALID_ENUM", duplicateKey = "PPL_DUPLICATE_KEY", digestMismatch = "PPL_DIGEST_MISMATCH"
    case scopeMismatch = "PPL_SCOPE_MISMATCH", incompatibleAction = "PPL_INCOMPATIBLE_ACTION"
    case invalidCursor = "PPL_INVALID_CURSOR", idempotencyConflict = "PPL_IDEMPOTENCY_CONFLICT"
    case staleHead = "PPL_STALE_HEAD", staleEvaluation = "PPL_STALE_EVALUATION", policyInactive = "PPL_POLICY_INACTIVE"
    case invalidVAT = "PPL_INVALID_VAT", invalidScenario = "PPL_INVALID_SCENARIO", missingInfo = "PPL_MISSING_INFO"
    case hardConstraint = "PPL_HARD_CONSTRAINT", budgetExceeded = "PPL_BUDGET_EXCEEDED", payloadLimit = "PPL_PAYLOAD_LIMIT"
    case notFound = "PPL_NOT_FOUND", invalidTransition = "PPL_INVALID_TRANSITION", importNotApproved = "PPL_IMPORT_NOT_APPROVED"
    case `internal` = "PPL_INTERNAL"
}
enum PplReasonCode: String, Codable, Hashable, Sendable {
    case policyInactive = "policy_inactive", unsupportedObjective = "unsupported_objective", offerExpired = "offer_expired", offerWithdrawn = "offer_withdrawn"
    case hardConstraintFailed = "hard_constraint_failed", hardConstraintUnknown = "hard_constraint_unknown", missingCriticalTerm = "missing_critical_term"
    case invalidVAT = "invalid_vat", invalidScenario = "invalid_scenario", mixedDenominators = "mixed_denominators", denominatorUnavailable = "denominator_unavailable"
    case choiceBudgetExceeded = "choice_budget_exceeded", monthlyBudgetExceeded = "monthly_budget_exceeded", experimentalBudgetUnavailable = "experimental_budget_unavailable"
    case experimentalBudgetExceeded = "experimental_budget_exceeded", downsideCapExceeded = "downside_cap_exceeded", quoteAboveCeiling = "quote_above_ceiling"
    case manualBuyDisabled = "manual_buy_disabled", noQuoteCurablePath = "no_quote_curable_path", calculationAvailable = "calculation_available"
}
enum PplMissingCode: String, Codable, Hashable, Sendable {
    case activeFormula = "missing_active_formula", activeRiskPolicy = "missing_active_risk_policy", offerAmount = "missing_offer_amount"
    case vatBasis = "missing_vat_basis", nonQuoteCost = "missing_non_quote_cost", target = "missing_target", deliverable = "missing_deliverable"
    case constraint = "missing_constraint", formulaRule = "missing_formula_rule", scenario = "missing_scenario", baseline = "missing_baseline"
    case metricUnit = "missing_metric_unit", ownerConfirmation = "missing_owner_confirmation", denominator = "missing_denominator"
    case budgetRuling = "missing_budget_ruling", actionRuling = "missing_action_ruling"
}

struct PplWarning: Codable, Hashable, Sendable, PplWireDecodable {
    let code: PplWarningCode; let field: String?; let messageKo: String
    static let wireShape: PplWireShape = .object(["code":.value,"field":.nullable(.value),"message_ko":.value])
}
struct PplMissingField: Codable, Hashable, Sendable, PplWireDecodable {
    let code: PplMissingCode; let path: String; let scopeID: PplInt64ID?
    static let wireShape: PplWireShape = .object(["code":.value,"path":.value,"scope_id":.nullable(.value)])
}
struct PplReadEnvelope<DataValue: PplWireDecodable & Sendable>: Decodable, Sendable, PplWireDecodable {
    let schemaVersion: Int; let data: DataValue; let warnings: [PplWarning]
    static var wireShape: PplWireShape { .object(["schema_version":.value,"data":DataValue.wireShape,"warnings":.array(PplWarning.wireShape)]) }
}
struct PplCommandEnvelope<DataValue: PplWireDecodable & Sendable>: Decodable, Sendable, PplWireDecodable {
    let schemaVersion: Int; let requestID: PplUUID; let replayed: Bool; let data: DataValue; let warnings: [PplWarning]
    static var wireShape: PplWireShape { .object(["schema_version":.value,"request_id":.value,"replayed":.value,"data":DataValue.wireShape,"warnings":.array(PplWarning.wireShape)]) }
}
struct PplRawCommandData: Decodable, Sendable, PplWireDecodable { let raw: PplRawJSON; static let wireShape: PplWireShape = .any; init(from decoder: Decoder) throws { raw = try PplRawJSON(from: decoder) } }

struct PplDecisionCapabilities: Codable, Equatable, Sendable, PplWireDecodable {
    let contractVersion: String; let featureStatus: PplFeatureStatus; let memberState: PplMemberState
    let canRead: Bool; let canMutate: Bool; let canApprovePolicy: Bool
    let activeFormulaVersionID: PplInt64ID?; let activeRiskPolicyID: PplInt64ID?; let activePolicyActivationID: PplInt64ID?
    let initialFormatStatus: PplInitialFormatStatus
    static let wireShape: PplWireShape = .object(["contract_version":.value,"feature_status":.value,"member_state":.value,"can_read":.value,"can_mutate":.value,"can_approve_policy":.value,"active_formula_version_id":.nullable(.value),"active_risk_policy_id":.nullable(.value),"active_policy_activation_id":.nullable(.value),"initial_format_status":.value])
}
struct PplCommandResult: Decodable, Sendable, PplWireDecodable {
    let state: PplCommandResultState; let response: PplCommandEnvelope<PplRawCommandData>?
    static let wireShape: PplWireShape = .object(["state":.value,"response":.nullable(PplCommandEnvelope<PplRawCommandData>.wireShape)])
    enum CodingKeys: String, CodingKey { case state, response }
    init(state:PplCommandResultState,response:PplCommandEnvelope<PplRawCommandData>?) throws { guard (state == .applied) == (response != nil) else { throw PplContractError.invalidRecoveryShape };self.state=state;self.response=response }
    init(from decoder: Decoder) throws { let c = try decoder.container(keyedBy: CodingKeys.self); state = try c.decode(PplCommandResultState.self, forKey:.state); response = try c.decodeIfPresent(PplCommandEnvelope<PplRawCommandData>.self, forKey:.response); guard (state == .applied) == (response != nil) else { throw PplContractError.invalidRecoveryShape } }
}

struct PplReferenceItem: Codable, Hashable, Sendable, PplWireDecodable {
    let id: PplInt64ID; let revisionID: PplInt64ID?; let key: String?; let labelKo: String
    let channelID: PplInt64ID?; let productID: PplInt64ID?; let slotAt: PplTimestamp?; let commissionModel: PplCommissionModel?
    static let wireShape: PplWireShape = .object(["id":.value,"revision_id":.nullable(.value),"key":.nullable(.value),"label_ko":.value,"channel_id":.nullable(.value),"product_id":.nullable(.value),"slot_at":.nullable(.value),"commission_model":.nullable(.value)])
}
struct PplReferencePage: Codable, Sendable, PplWireDecodable {
    let kind: PplReferenceKind; let snapshotAt: PplTimestamp; let items: [PplReferenceItem]; let nextCursor: String?
    static let wireShape: PplWireShape = .object(["kind":.value,"snapshot_at":.value,"items":.array(PplReferenceItem.wireShape),"next_cursor":.nullable(.value)])
}
struct PplScenarioRequirement: Codable, Hashable, Sendable, PplWireDecodable {
    let targetID: PplInt64ID?; let slotID: PplInt64ID?; let ruleID: PplInt64ID; let commissionModel: PplCommissionModel?
    let formulaKind: PplFormulaKind; let metricCode: String; let unitCode: String; let scale: Int
    let roundingMode: PplRoundingMode; let roundingPoint: PplRoundingPoint; let inputAllowed: Bool; let blockedReasonCode: PplReasonCode?
    static let wireShape: PplWireShape = .object(["target_id":.nullable(.value),"slot_id":.nullable(.value),"rule_id":.value,"commission_model":.nullable(.value),"formula_kind":.value,"metric_code":.value,"unit_code":.value,"scale":.value,"rounding_mode":.value,"rounding_point":.value,"input_allowed":.value,"blocked_reason_code":.nullable(.value)])
}
struct PplScenarioRequirementsPage: Codable, Sendable, PplWireDecodable {
    let featureStatus: PplFeatureStatus; let formulaVersionID: PplInt64ID?; let formulaLabel: String?; let scenarioMode: PplScenarioMode?
    let counterfactualMethod: PplCounterfactualMethod?; let scenarioInputScale: Int?
    let snapshotAt: PplTimestamp; let items: [PplScenarioRequirement]; let nextCursor: String?
    static let wireShape: PplWireShape = .object(["feature_status":.value,"formula_version_id":.nullable(.value),"formula_label":.nullable(.value),"scenario_mode":.nullable(.value),"counterfactual_method":.nullable(.value),"scenario_input_scale":.nullable(.value),"snapshot_at":.value,"items":.array(PplScenarioRequirement.wireShape),"next_cursor":.nullable(.value)])
}
struct PplChoiceSetCard: Codable, Hashable, Sendable, PplWireDecodable {
    let choiceSetID: PplInt64ID; let choiceSetRevisionID: PplInt64ID; let choiceSetKey: String; let title: String
    let vendorID: PplInt64ID; let vendorRevisionID: PplInt64ID; let vendorNameKo: String
    let productID: PplInt64ID; let productNameKo: String; let objective: PplObjective; let lifecycleStatus: PplLifecycleStatus
    let optionCount: Int; let latestBatchID: PplInt64ID?; let latestManualPolicyAction: PplManualPolicyAction?; let latestOwnerAction: PplOwnerAction?
    let decisionDeadline: PplTimestamp?; let createdAt: PplTimestamp
    static let wireShape: PplWireShape = .object(["choice_set_id":.value,"choice_set_revision_id":.value,"choice_set_key":.value,"title":.value,"vendor_id":.value,"vendor_revision_id":.value,"vendor_name_ko":.value,"product_id":.value,"product_name_ko":.value,"objective":.value,"lifecycle_status":.value,"option_count":.value,"latest_batch_id":.nullable(.value),"latest_manual_policy_action":.nullable(.value),"latest_owner_action":.nullable(.value),"decision_deadline":.nullable(.value),"created_at":.value])
}
struct PplChoiceSetCardPage: Codable, Sendable, PplWireDecodable {
    let snapshotAt: PplTimestamp; let items: [PplChoiceSetCard]; let nextCursor: String?
    static let wireShape: PplWireShape = .object(["snapshot_at":.value,"items":.array(PplChoiceSetCard.wireShape),"next_cursor":.nullable(.value)])
}
struct PplBooking: Codable, Equatable, Sendable, PplWireDecodable {
    let bookingID: PplInt64ID; let bookingMode: PplBookingMode; let createdAt: PplTimestamp
    static let wireShape: PplWireShape = .object(["booking_id":.value,"booking_mode":.value,"created_at":.value])
}
struct PplOwnerDecisionSummary: Codable, Equatable, Sendable, PplWireDecodable {
    let ownerDecisionID: PplInt64ID; let ownerAction: PplOwnerAction; let reason: String; let createdAt: PplTimestamp; let booking: PplBooking?
    static let wireShape: PplWireShape = .object(["owner_decision_id":.value,"owner_action":.value,"reason":.value,"created_at":.value,"booking":.nullable(PplBooking.wireShape)])
}
struct PplOfferEvaluation: Codable, Hashable, Sendable, PplWireDecodable {
    let offerEvaluationID: PplInt64ID; let optionID: PplInt64ID; let optionKey: String; let offerRevisionID: PplInt64ID; let scenarioSetID: PplInt64ID?
    let quotedBaseAmount: CanonicalDecimalString?; let nonrecoverableVATAmount: CanonicalDecimalString?; let agencyFee: CanonicalDecimalString?; let productionCost: CanonicalDecimalString?; let otherCost: CanonicalDecimalString?
    let allInCost: CanonicalDecimalString?; let downsideContribution: CanonicalDecimalString?; let baseContribution: CanonicalDecimalString?; let upsideContribution: CanonicalDecimalString?
    let downsideProfit: CanonicalDecimalString?; let baseProfit: CanonicalDecimalString?; let upsideProfit: CanonicalDecimalString?; let downsideLoss: CanonicalDecimalString?
    let requiredContributionToBreakEven: CanonicalDecimalString?; let breakEvenIncrementalSettledSales: CanonicalDecimalString?; let breakEvenIncrementalSettledUnits: CanonicalDecimalString?; let scenarioBasedQuoteCeiling: CanonicalDecimalString?
    let manualPolicyAction: PplManualPolicyAction; let reasonCodes: [PplReasonCode]; let missingFields: [PplMissingField]
    let probabilityOfProfit: CanonicalDecimalString?; let quantileLow: CanonicalDecimalString?; let quantileHigh: CanonicalDecimalString?; let createdAt: PplTimestamp
    static let wireShape: PplWireShape = .object(["offer_evaluation_id":.value,"option_id":.value,"option_key":.value,"offer_revision_id":.value,"scenario_set_id":.nullable(.value),"quoted_base_amount":.nullable(.value),"nonrecoverable_vat_amount":.nullable(.value),"agency_fee":.nullable(.value),"production_cost":.nullable(.value),"other_cost":.nullable(.value),"all_in_cost":.nullable(.value),"downside_contribution":.nullable(.value),"base_contribution":.nullable(.value),"upside_contribution":.nullable(.value),"downside_profit":.nullable(.value),"base_profit":.nullable(.value),"upside_profit":.nullable(.value),"downside_loss":.nullable(.value),"required_contribution_to_break_even":.nullable(.value),"break_even_incremental_settled_sales":.nullable(.value),"break_even_incremental_settled_units":.nullable(.value),"scenario_based_quote_ceiling":.nullable(.value),"manual_policy_action":.value,"reason_codes":.array(.value),"missing_fields":.array(PplMissingField.wireShape),"probability_of_profit":.nullable(.value),"quantile_low":.nullable(.value),"quantile_high":.nullable(.value),"created_at":.value])
    func requireManualMode() throws {
        guard probabilityOfProfit == nil, quantileLow == nil, quantileHigh == nil else { throw PplContractError.invalidManualProbability }
        let missingScenario = missingFields.contains { $0.code == .scenario }
        guard (scenarioSetID == nil) ==
                (manualPolicyAction == .needsInfo && missingScenario)
        else { throw PplContractError.invalidScenarioBinding }
        let zeroScaleMoney = [quotedBaseAmount,nonrecoverableVATAmount,agencyFee,productionCost,otherCost,allInCost,downsideContribution,baseContribution,upsideContribution,downsideProfit,baseProfit,upsideProfit,downsideLoss,requiredContributionToBreakEven,breakEvenIncrementalSettledSales,breakEvenIncrementalSettledUnits,scenarioBasedQuoteCeiling]
        guard zeroScaleMoney.compactMap({$0}).allSatisfy({
            !$0.rawValue.contains(".") && $0.rawValue.filter(\.isNumber).count <= 18
        }) else { throw PplContractError.invalidMoneyScale }
    }
}
struct PplComparison: Codable, Sendable, PplWireDecodable {
    let evaluationBatchID: PplInt64ID; let choiceSetID: PplInt64ID; let choiceSetRevisionID: PplInt64ID
    let formulaVersionID: PplInt64ID; let riskPolicyID: PplInt64ID; let policyActivationID: PplInt64ID
    let decisionCutoffAt: PplTimestamp; let snapshotSHA256: PplSHA256; let snapshotHashContract: String; let evidenceMode: String
    let stale: Bool; let ownerDecision: PplOwnerDecisionSummary?; let snapshotAt: PplTimestamp; let items: [PplOfferEvaluation]; let nextCursor: String?
    static let wireShape: PplWireShape = .object(["evaluation_batch_id":.value,"choice_set_id":.value,"choice_set_revision_id":.value,"formula_version_id":.value,"risk_policy_id":.value,"policy_activation_id":.value,"decision_cutoff_at":.value,"snapshot_sha256":.value,"snapshot_hash_contract":.value,"evidence_mode":.value,"stale":.value,"owner_decision":.nullable(PplOwnerDecisionSummary.wireShape),"snapshot_at":.value,"items":.array(PplOfferEvaluation.wireShape),"next_cursor":.nullable(.value)])
    func validateManualContract() throws { guard snapshotHashContract == "pg-jsonb-text-v1", evidenceMode == "manual_scenarios" else { throw PplContractError.invalidSchema }; try items.forEach { try $0.requireManualMode() } }
}
struct PplSealedComparison: Codable, Sendable, PplWireDecodable {
    let evaluationBatchID: PplInt64ID; let choiceSetID: PplInt64ID; let choiceSetRevisionID: PplInt64ID
    let formulaVersionID: PplInt64ID; let riskPolicyID: PplInt64ID; let policyActivationID: PplInt64ID
    let decisionCutoffAt: PplTimestamp; let snapshotSHA256: PplSHA256; let snapshotHashContract: String; let evidenceMode: String
    let stale: Bool; let ownerDecision: PplOwnerDecisionSummary?; let items: [PplOfferEvaluation]
    static let wireShape: PplWireShape = .object(["evaluation_batch_id":.value,"choice_set_id":.value,"choice_set_revision_id":.value,"formula_version_id":.value,"risk_policy_id":.value,"policy_activation_id":.value,"decision_cutoff_at":.value,"snapshot_sha256":.value,"snapshot_hash_contract":.value,"evidence_mode":.value,"stale":.value,"owner_decision":.nullable(PplOwnerDecisionSummary.wireShape),"items":.array(PplOfferEvaluation.wireShape)])
    func validateManualContract() throws { guard snapshotHashContract == "pg-jsonb-text-v1", evidenceMode == "manual_scenarios" else { throw PplContractError.invalidSchema }; try items.forEach { try $0.requireManualMode() } }
}
struct PplEvidenceItem: Codable, Hashable, Sendable, PplWireDecodable {
    let id: PplInt64ID; let kind: PplEvidenceKind; let revisionID: PplInt64ID?; let scopeID: PplInt64ID?; let code: String?; let valueText: String?; let sourceRef: String?; let confirmedByMember: Bool; let confirmedAt: PplTimestamp?; let contentSHA256: PplSHA256?; let chainHash: PplSHA256?; let createdAt: PplTimestamp
    static let wireShape: PplWireShape = .object(["id":.value,"kind":.value,"revision_id":.nullable(.value),"scope_id":.nullable(.value),"code":.nullable(.value),"value_text":.nullable(.value),"source_ref":.nullable(.value),"confirmed_by_member":.value,"confirmed_at":.nullable(.value),"content_sha256":.nullable(.value),"chain_hash":.nullable(.value),"created_at":.value])
}
struct PplEvidencePage: Codable, Sendable, PplWireDecodable {
    let evaluationBatchID: PplInt64ID; let section: PplEvidenceSection; let snapshotAt: PplTimestamp; let items: [PplEvidenceItem]; let nextCursor: String?
    static let wireShape: PplWireShape = .object(["evaluation_batch_id":.value,"section":.value,"snapshot_at":.value,"items":.array(PplEvidenceItem.wireShape),"next_cursor":.nullable(.value)])
}
struct PplRevisionHistoryItem: Codable, Hashable, Sendable, PplWireDecodable {
    let id: PplInt64ID; let revisionNo: Int?; let supersedesID: PplInt64ID?; let reason: String; let state: PplHistoryState; let sourceRef: String?; let snapshotSHA256: PplSHA256?; let createdAt: PplTimestamp; let createdByMember: Bool
    static let wireShape: PplWireShape = .object(["id":.value,"revision_no":.nullable(.value),"supersedes_id":.nullable(.value),"reason":.value,"state":.value,"source_ref":.nullable(.value),"snapshot_sha256":.nullable(.value),"created_at":.value,"created_by_member":.value])
}
struct PplRevisionHistoryPage: Codable, Sendable, PplWireDecodable {
    let entityType: PplHistoryEntity; let entityID: PplInt64ID; let snapshotAt: PplTimestamp; let items: [PplRevisionHistoryItem]; let nextCursor: String?
    static let wireShape: PplWireShape = .object(["entity_type":.value,"entity_id":.value,"snapshot_at":.value,"items":.array(PplRevisionHistoryItem.wireShape),"next_cursor":.nullable(.value)])
}

struct PplErrorDetails: Decodable, Sendable, PplWireDecodable {
    let code: PplErrorCode; let detail: PplRawJSON; let messageKo: String; let path: String?
    static let wireShape: PplWireShape = .object(["code":.value,"detail":.any,"message_ko":.value,"path":.nullable(.value)])
}
struct PplPostgRESTError: Decodable, Sendable, PplWireDecodable {
    let code: String; let details: String; let hint: String; let message: String
    static let wireShape: PplWireShape = .object(["code":.value,"details":.value,"hint":.value,"message":.value])
}
struct PplAPIError: Error, Sendable {
    let stableCode: PplErrorCode; let messageKo: String; let path: String?; let detail: PplRawJSON
    static func decode(_ data: Data) throws -> Self {
        let outer = try JSONDecoder.pplStrict.decode(PplPostgRESTError.self, from: data)
        guard outer.hint == "ppl-offer-api-v1", let nested = outer.details.data(using:.utf8) else { throw PplContractError.invalidErrorEnvelope }
        let inner = try JSONDecoder.pplStrict.decode(PplErrorDetails.self, from: nested)
        guard outer.message == inner.code.rawValue, outer.code == "P0001" || outer.code == "42501" else { throw PplContractError.invalidErrorEnvelope }
        return Self(stableCode: inner.code, messageKo: inner.messageKo, path: inner.path, detail: inner.detail)
    }
}
```

The remaining request, command-body, and result declarations are also literal;
put them at the end of that same file. These are the only app operations. Policy
and import operations intentionally have no Swift enum case or method.

```swift
struct PplCommand<Body: Encodable & Sendable>: Encodable, Sendable { let schemaVersion = 1; let requestID: PplUUID; let expectedHeadID: PplInt64ID?; let body: Body }
struct PplPageRequest: Encodable, Sendable { let schemaVersion = 1; let limit: Int; let after: String? }
struct PplCommandResultRequest: Encodable, Sendable { let schemaVersion = 1; let operation: PplCommandOperation; let requestID: PplUUID }
struct PplReferenceFilters: Encodable, Sendable { let query: String?; let channelID: PplInt64ID? }
struct PplReferenceRequest: Encodable, Sendable { let schemaVersion = 1; let kind: PplReferenceKind; let filters: PplReferenceFilters; let limit: Int; let after: String? }
struct PplScenarioRequirementsRequest: Encodable, Sendable { let schemaVersion = 1; let choiceSetRevisionID: PplInt64ID; let offerRevisionID: PplInt64ID; let limit: Int; let after: String? }
struct PplChoiceSetCardsRequest: Encodable, Sendable { let schemaVersion = 1; let statuses: [PplLifecycleStatus]?; let limit: Int; let after: String? }
struct PplComparisonRequest: Encodable, Sendable { let schemaVersion = 1; let evaluationBatchID: PplInt64ID; let limit: Int; let after: String? }
struct PplEvidenceRequest: Encodable, Sendable { let schemaVersion = 1; let evaluationBatchID: PplInt64ID; let section: PplEvidenceSection; let limit: Int; let after: String? }
struct PplRevisionHistoryRequest: Encodable, Sendable { let schemaVersion = 1; let entityType: PplHistoryEntity; let entityID: PplInt64ID; let limit: Int; let after: String? }

enum PplVendorType: String, Codable, CaseIterable, Hashable, Sendable { case broadcaster, producer, agency, other }
struct PplCreateVendorBody: Encodable, Sendable { let vendorKey,nameKo: String; let vendorType: PplVendorType; let contactNote,sourceRef: String?; let confirmationReason: String }
struct PplReviseVendorBody: Encodable, Sendable { let vendorID,vendorRevisionID: PplInt64ID; let vendorKey,nameKo: String; let vendorType: PplVendorType; let contactNote,sourceRef: String?; let confirmationReason: String; let active: Bool; let revisionReason: String }
struct PplVendorResult: Codable, Sendable, PplWireDecodable { let vendorID,vendorRevisionID: PplInt64ID; let revisionNo: Int; let vendorKey: String; let active: Bool; static let wireShape: PplWireShape = .object(["vendor_id":.value,"vendor_revision_id":.value,"revision_no":.value,"vendor_key":.value,"active":.value]) }

enum PplObjective: String, Codable, CaseIterable, Hashable, Sendable { case directSales = "direct_sales", brandAwareness = "brand_awareness", hybrid }
struct PplChoiceTargetBody: Encodable, Sendable { let clientRef: String; let slotID: PplInt64ID?; let windowLabel: String?; let weight: CanonicalDecimalString?; let primaryTarget: Bool; let commissionModelAssumption,sourceRef: String?; let confirmationReason: String }
struct PplCreateChoiceSetBody: Encodable, Sendable { let choiceSetKey: String; let vendorID,productID: PplInt64ID; let title: String; let objective: PplObjective; let targetWindowStart,targetWindowEnd: PplTimestamp; let decisionDeadline: PplTimestamp?; let choiceSetBudgetAmount,downsideLimitAmount: CanonicalDecimalString?; let experimentalAllowed: Bool; let targetAudienceDescription,sourceRef: String?; let confirmationReason: String; let targets: [PplChoiceTargetBody] }
struct PplReviseChoiceSetBody: Encodable, Sendable { let choiceSetID,choiceSetRevisionID: PplInt64ID; let title: String; let objective: PplObjective; let targetWindowStart,targetWindowEnd: PplTimestamp; let decisionDeadline: PplTimestamp?; let choiceSetBudgetAmount,downsideLimitAmount: CanonicalDecimalString?; let experimentalAllowed: Bool; let targetAudienceDescription,sourceRef: String?; let confirmationReason: String; let targets: [PplChoiceTargetBody]; let reopen: Bool; let revisionReason: String }
struct PplTargetIDMapping: Codable, Hashable, Sendable, PplWireDecodable { let clientRef: String; let targetID: PplInt64ID; static let wireShape: PplWireShape = .object(["client_ref":.value,"target_id":.value]) }
struct PplChoiceSetResult: Codable, Sendable, PplWireDecodable { let choiceSetID,choiceSetRevisionID: PplInt64ID; let revisionNo: Int; let lifecycleStatus: PplLifecycleStatus; let targetIDs: [PplTargetIDMapping]; static let wireShape: PplWireShape = .object(["choice_set_id":.value,"choice_set_revision_id":.value,"revision_no":.value,"lifecycle_status":.value,"target_ids":.array(PplTargetIDMapping.wireShape)]) }

enum PplOfferMode: String, Codable, Hashable, Sendable { case create, revise }
enum PplVATBasis: String, Codable, CaseIterable, Hashable, Sendable { case included, excluded, notApplicable = "not_applicable", unknown }
enum PplOfferState: String, Codable, CaseIterable, Hashable, Sendable { case draft, confirmed, withdrawn, expired }
enum PplProgramMode: String, Codable, Hashable, Sendable { case canonical, keepRaw = "keep_raw" }
enum PplPlacementMode: String, Codable, CaseIterable, Hashable, Sendable { case studio, prerecorded, liveRemote = "live_remote", package, other }
enum PplIntegrationLevel: String, Codable, CaseIterable, Hashable, Sendable { case mention, closeUp = "close_up", demonstration, storyline, other }
enum PplConstraintValue: String, Codable, CaseIterable, Hashable, Sendable { case pass, fail, unknown }
enum PplConstraintScope: String, Codable, CaseIterable, Hashable, Sendable { case offer, target, deliverable }
struct PplProgramResolutionBody: Encodable, Sendable { let mode: PplProgramMode; let programID: PplInt64ID?; let rawTitle,reason: String? }
struct PplDeliverableBody: Encodable, Sendable { let clientRef: String; let channelID: PplInt64ID; let program: PplProgramResolutionBody; let proposedAirStart,proposedAirEnd: PplTimestamp; let placementMode: PplPlacementMode; let integrationLevel: PplIntegrationLevel; let durationSeconds,exposureCount: Int?; let productUsedByCast,brandNameSpoken,closeUpGuaranteed: Bool?; let categoryExclusivity: String?; let replayIncluded,ottIncluded,onlineClipIncluded: Bool?; let clipUsageRights,makeGoodTerms,cancellationTerms,guaranteeText,notes: String? }
struct PplConstraintBody: Encodable, Sendable { let constraintCode: String; let value: PplConstraintValue; let scopeType: PplConstraintScope; let targetID: PplInt64ID?; let deliverableClientRef,sourceRef: String?; let confirmationReason: String }
struct PplOfferRevisionBody: Encodable, Sendable { let mode: PplOfferMode; let choiceSetID: PplInt64ID; let optionID,offerRevisionID: PplInt64ID?; let optionKey: String; let quoteExpiry: PplDate?; let sourceQuotedAmount,quotedBaseAmount: CanonicalDecimalString?; let quoteVATBasis: PplVATBasis; let quotedVATAmount,nonrecoverableVATAmount,agencyFee,productionCost,otherCost: CanonicalDecimalString?; let currency: String; let state: PplOfferState; let sourceDocumentSHA256: PplSHA256?; let sourceRef: String?; let revisionReason: String; let deliverables: [PplDeliverableBody]; let constraintFacts: [PplConstraintBody] }
struct PplDeliverableIDMapping: Codable, Hashable, Sendable, PplWireDecodable { let clientRef: String; let deliverableID: PplInt64ID; static let wireShape: PplWireShape = .object(["client_ref":.value,"deliverable_id":.value]) }
struct PplOfferRevisionResult: Codable, Sendable, PplWireDecodable { let choiceSetID,optionID,offerRevisionID: PplInt64ID; let revisionNo: Int; let state: PplOfferState; let deliverableIDs: [PplDeliverableIDMapping]; let constraintFactIDs: [PplInt64ID]; static let wireShape: PplWireShape = .object(["choice_set_id":.value,"option_id":.value,"offer_revision_id":.value,"revision_no":.value,"state":.value,"deliverable_ids":.array(PplDeliverableIDMapping.wireShape),"constraint_fact_ids":.array(.value)]) }

enum PplCounterfactualMethod: String, Codable, Hashable, Sendable { case ownerManualWithoutPPL = "owner_manual_without_ppl", matchedInternal = "matched_internal", prePostWindow = "pre_post_window", otherOwnerApproved = "other_owner_approved" }
struct PplScenarioBaselineBody: Encodable, Sendable { let clientRef: String; let targetID,formulaRuleID: PplInt64ID?; let counterfactualMethod: PplCounterfactualMethod; let metricCode,unitCode: String; let sourceRef: String; let assumptionRationale: String }
struct PplScenarioValueBody: Encodable, Sendable { let baselineClientRef: String; let scenario: PplScenario; let value: CanonicalDecimalString }
struct PplManualScenariosBody: Encodable, Sendable { let choiceSetRevisionID,offerRevisionID,formulaVersionID: PplInt64ID; let scenarioMode: PplScenarioMode; let uncertaintyRationale: String; let baselines: [PplScenarioBaselineBody]; let values: [PplScenarioValueBody]; let confirmationReason: String }
struct PplBaselineIDMapping: Codable, Hashable, Sendable, PplWireDecodable { let clientRef: String; let baselineID: PplInt64ID; static let wireShape: PplWireShape = .object(["client_ref":.value,"baseline_id":.value]) }
struct PplScenarioResult: Codable, Sendable, PplWireDecodable { let scenarioSetID,choiceSetRevisionID,offerRevisionID,formulaVersionID: PplInt64ID; let scenarioMode: PplScenarioMode; let baselineIDs: [PplBaselineIDMapping]; let scenarioValueIDs: [PplInt64ID]; static let wireShape: PplWireShape = .object(["scenario_set_id":.value,"choice_set_revision_id":.value,"offer_revision_id":.value,"formula_version_id":.value,"scenario_mode":.value,"baseline_ids":.array(PplBaselineIDMapping.wireShape),"scenario_value_ids":.array(.value)]) }
struct PplSealEvaluationBody: Encodable, Sendable { let choiceSetID,choiceSetRevisionID: PplInt64ID }
struct PplOwnerDecisionBody: Encodable, Sendable { let evaluationBatchID,offerEvaluationID,offerRevisionID: PplInt64ID; let ownerAction: PplOwnerAction; let reason: String }
struct PplOwnerDecisionResult: Codable, Sendable, PplWireDecodable { let ownerDecisionID,evaluationBatchID,offerEvaluationID,offerRevisionID: PplInt64ID; let ownerAction: PplOwnerAction; let booking: PplBooking?; let lifecycleStatus: PplLifecycleStatus; static let wireShape: PplWireShape = .object(["owner_decision_id":.value,"evaluation_batch_id":.value,"offer_evaluation_id":.value,"offer_revision_id":.value,"owner_action":.value,"booking":.nullable(PplBooking.wireShape),"lifecycle_status":.value]) }
```

The canonical implementation above uses closed two-field mapping DTOs for every
command result mapping: `clientRef` is a Swift `String`, and the mapped value is
a positive `PplInt64ID`. `PplRawJSON` is reserved for error detail and recovery
`data`; no `.any` may appear elsewhere in a server response, and recovery must
immediately be re-decoded by operation as specified below.

## Step 2: Implement exact API methods and ambiguous recovery

- [ ] Create `PplDecisionAPI.swift` with this complete body. It uses a closed
  operation enum, exact `p_request`/`p_command` wrappers, raw persisted command
  bytes, the current Supabase auth session, and stable error decoding. There is
  no arbitrary RPC name, table mutation, service key, or silent error fallback.

```swift
import Foundation
import Supabase

enum PplRPCName: String, Sendable {
    case capabilities = "get_ppl_decision_capabilities", commandResult = "get_ppl_command_result"
    case referenceData = "list_ppl_reference_data", scenarioRequirements = "get_ppl_scenario_requirements"
    case choiceSetCards = "list_ppl_choice_set_cards", comparison = "get_ppl_offer_comparison"
    case evidence = "get_ppl_offer_evidence", revisionHistory = "get_ppl_revision_history"
    case createVendor = "create_ppl_vendor", reviseVendor = "revise_ppl_vendor"
    case createChoiceSet = "create_ppl_choice_set", reviseChoiceSet = "revise_ppl_choice_set"
    case recordOffer = "record_ppl_offer_revision", recordScenarios = "record_ppl_manual_scenarios"
    case sealEvaluation = "seal_ppl_offer_evaluation", recordOwnerDecision = "record_ppl_owner_decision"
}

protocol PplRPCTransport: Sendable {
    func invoke(operation: PplRPCName, argument: String?, exactValueBytes: Data?) async throws -> Data
}

actor PplHTTPRPCTransport: PplRPCTransport {
    private let baseURL: URL
    private let anonKey: String
    private let session: URLSession
    private let accessToken: @Sendable () async throws -> String

    init(baseURL: URL = AppConfig.supabaseURL,
         anonKey: String = AppConfig.anonKey,
         session: URLSession = .shared,
         accessToken: @escaping @Sendable () async throws -> String = {
             try await Supa.client.auth.session.accessToken
         }) {
        self.baseURL = baseURL; self.anonKey = anonKey; self.session = session; self.accessToken = accessToken
    }

    func invoke(operation: PplRPCName, argument: String?, exactValueBytes: Data?) async throws -> Data {
        var request = URLRequest(url: baseURL.appending(path: "rest/v1/rpc/\(operation.rawValue)"))
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("biz", forHTTPHeaderField: "Content-Profile")
        request.setValue("biz", forHTTPHeaderField: "Accept-Profile")
        request.setValue(anonKey, forHTTPHeaderField: "apikey")
        request.setValue("Bearer \(try await accessToken())", forHTTPHeaderField: "Authorization")
        switch (argument, exactValueBytes) {
        case (nil, nil): request.httpBody = Data("{}".utf8)
        case (.some(let key), .some(let bytes)):
            var body = Data("{\"\(key)\":".utf8); body.append(bytes); body.append(Data("}".utf8)); request.httpBody = body
        default: throw PplContractError.invalidType(path: "/rpc_argument")
        }
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else { throw PplContractError.invalidErrorEnvelope }
        guard (200..<300).contains(http.statusCode) else { throw try PplAPIError.decode(data) }
        return data
    }
}

actor PplDecisionAPI: PplDecisionFetching, PplDecisionMutating, PplPendingCommandResubmitting {
    private let transport: any PplRPCTransport
    init(transport: any PplRPCTransport = PplHTTPRPCTransport()) { self.transport = transport }

    private func encode<T: Encodable>(_ value: T) throws -> Data {
        let encoder = JSONEncoder(); encoder.keyEncodingStrategy = .convertToSnakeCase
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(value)
    }
    private func validate(_ schema: Int, warnings: [PplWarning]) throws {
        guard schema == 1 else { throw PplContractError.invalidSchema }
        let order = warnings.map { "\($0.code.rawValue)\u{0}\($0.field ?? "")\u{0}\($0.messageKo)" }
        guard order == order.sorted() else { throw PplContractError.invalidSchema }
    }
    private func read<Request: Encodable, Value: PplWireDecodable & Sendable>(
        _ rpc: PplRPCName, request: Request, as: Value.Type
    ) async throws -> PplReadEnvelope<Value> {
        let data = try await transport.invoke(operation: rpc, argument: "p_request", exactValueBytes: encode(request))
        let envelope = try JSONDecoder.pplStrict.decode(PplReadEnvelope<Value>.self, from: data)
        try validate(envelope.schemaVersion, warnings: envelope.warnings); return envelope
    }
    private func mutate<Body: Encodable & Sendable, Value: PplWireDecodable & Sendable>(
        _ rpc: PplRPCName, operation: PplCommandOperation, command: PplCommand<Body>, as: Value.Type
    ) async throws -> PplCommandEnvelope<Value> {
        let bytes = try encode(command)
        return try await mutateExact(rpc, operation: operation, bytes: bytes, requestID: command.requestID, as: Value.self)
    }
    func mutateExact<Value: PplWireDecodable & Sendable>(
        _ rpc: PplRPCName, operation: PplCommandOperation, bytes: Data, requestID: PplUUID, as: Value.Type
    ) async throws -> PplCommandEnvelope<Value> {
        let data = try await transport.invoke(operation: rpc, argument: "p_command", exactValueBytes: bytes)
        let envelope = try JSONDecoder.pplStrict.decode(PplCommandEnvelope<Value>.self, from: data)
        try validate(envelope.schemaVersion, warnings: envelope.warnings)
        guard envelope.requestID == requestID else { throw PplContractError.invalidRecoveryShape }
        return envelope
    }

    func capabilities() async throws -> PplReadEnvelope<PplDecisionCapabilities> {
        let data = try await transport.invoke(operation: .capabilities, argument: nil, exactValueBytes: nil)
        let envelope = try JSONDecoder.pplStrict.decode(PplReadEnvelope<PplDecisionCapabilities>.self, from: data)
        try validate(envelope.schemaVersion, warnings: envelope.warnings)
        guard envelope.data.contractVersion == "ppl-offer-api-v1" else { throw PplContractError.invalidSchema }
        return envelope
    }
    func commandResult(_ request: PplCommandResultRequest) async throws -> PplReadEnvelope<PplCommandResult> {
        let envelope: PplReadEnvelope<PplCommandResult> = try await read(.commandResult, request: request, as: PplCommandResult.self)
        if let response = envelope.data.response {
            try validate(response.schemaVersion, warnings: response.warnings)
            guard response.requestID == request.requestID, response.replayed
            else { throw PplContractError.invalidRecoveryShape }
            _ = try PplAppliedResult.decode(response.data.raw,operation:request.operation)
        }
        return envelope
    }
    func referenceData(_ r: PplReferenceRequest) async throws -> PplReadEnvelope<PplReferencePage> { let e:PplReadEnvelope<PplReferencePage> = try await read(.referenceData,request:r,as:PplReferencePage.self);guard e.data.kind==r.kind else{throw PplContractError.invalidSchema};return e }
    func scenarioRequirements(_ r: PplScenarioRequirementsRequest) async throws -> PplReadEnvelope<PplScenarioRequirementsPage> { try await read(.scenarioRequirements,request:r,as:PplScenarioRequirementsPage.self) }
    func choiceSetCards(_ r: PplChoiceSetCardsRequest) async throws -> PplReadEnvelope<PplChoiceSetCardPage> { try await read(.choiceSetCards,request:r,as:PplChoiceSetCardPage.self) }
    func comparison(_ r: PplComparisonRequest) async throws -> PplReadEnvelope<PplComparison> { let e:PplReadEnvelope<PplComparison> = try await read(.comparison,request:r,as:PplComparison.self);guard e.data.evaluationBatchID==r.evaluationBatchID else{throw PplContractError.invalidSchema};try e.data.validateManualContract();return e }
    func evidence(_ r: PplEvidenceRequest) async throws -> PplReadEnvelope<PplEvidencePage> { let e:PplReadEnvelope<PplEvidencePage> = try await read(.evidence,request:r,as:PplEvidencePage.self);guard e.data.evaluationBatchID==r.evaluationBatchID && e.data.section==r.section else{throw PplContractError.invalidSchema};return e }
    func revisionHistory(_ r: PplRevisionHistoryRequest) async throws -> PplReadEnvelope<PplRevisionHistoryPage> { let e:PplReadEnvelope<PplRevisionHistoryPage> = try await read(.revisionHistory,request:r,as:PplRevisionHistoryPage.self);guard e.data.entityType==r.entityType && e.data.entityID==r.entityID else{throw PplContractError.invalidSchema};return e }
    func createVendor(_ c:PplCommand<PplCreateVendorBody>) async throws -> PplCommandEnvelope<PplVendorResult> { try await mutate(.createVendor,operation:.createVendor,command:c,as:PplVendorResult.self) }
    func reviseVendor(_ c:PplCommand<PplReviseVendorBody>) async throws -> PplCommandEnvelope<PplVendorResult> { try await mutate(.reviseVendor,operation:.reviseVendor,command:c,as:PplVendorResult.self) }
    func createChoiceSet(_ c:PplCommand<PplCreateChoiceSetBody>) async throws -> PplCommandEnvelope<PplChoiceSetResult> { try await mutate(.createChoiceSet,operation:.createChoiceSet,command:c,as:PplChoiceSetResult.self) }
    func reviseChoiceSet(_ c:PplCommand<PplReviseChoiceSetBody>) async throws -> PplCommandEnvelope<PplChoiceSetResult> { try await mutate(.reviseChoiceSet,operation:.reviseChoiceSet,command:c,as:PplChoiceSetResult.self) }
    func recordOffer(_ c:PplCommand<PplOfferRevisionBody>) async throws -> PplCommandEnvelope<PplOfferRevisionResult> { try await mutate(.recordOffer,operation:.recordOffer,command:c,as:PplOfferRevisionResult.self) }
    func recordScenarios(_ c:PplCommand<PplManualScenariosBody>) async throws -> PplCommandEnvelope<PplScenarioResult> { try await mutate(.recordScenarios,operation:.recordScenarios,command:c,as:PplScenarioResult.self) }
    func sealEvaluation(_ c:PplCommand<PplSealEvaluationBody>) async throws -> PplCommandEnvelope<PplSealedComparison> { let e:PplCommandEnvelope<PplSealedComparison> = try await mutate(.sealEvaluation,operation:.sealEvaluation,command:c,as:PplSealedComparison.self); try e.data.validateManualContract(); return e }
    func recordOwnerDecision(_ c:PplCommand<PplOwnerDecisionBody>) async throws -> PplCommandEnvelope<PplOwnerDecisionResult> { try await mutate(.recordOwnerDecision,operation:.recordOwnerDecision,command:c,as:PplOwnerDecisionResult.self) }
}
```

`PplRPCName` is the closed transport allowlist; no caller can pass a
runtime string. Add this body inside the actor; it is the only byte-preserving
retry entry:

```swift
func resubmitPersisted(_ pending: PplPendingCommand) async throws -> PplAppliedOutcome {
    let bytes = try pending.validatedEnvelopeBytes()
    let id = PplUUID(pending.requestID)
    switch pending.operation {
    case .createVendor: let e=try await mutateExact(.createVendor,operation:.createVendor,bytes:bytes,requestID:id,as:PplVendorResult.self);return .init(replayed:e.replayed,result:.vendor(e.data))
    case .reviseVendor: let e=try await mutateExact(.reviseVendor,operation:.reviseVendor,bytes:bytes,requestID:id,as:PplVendorResult.self);return .init(replayed:e.replayed,result:.vendor(e.data))
    case .createChoiceSet: let e=try await mutateExact(.createChoiceSet,operation:.createChoiceSet,bytes:bytes,requestID:id,as:PplChoiceSetResult.self);return .init(replayed:e.replayed,result:.choiceSet(e.data))
    case .reviseChoiceSet: let e=try await mutateExact(.reviseChoiceSet,operation:.reviseChoiceSet,bytes:bytes,requestID:id,as:PplChoiceSetResult.self);return .init(replayed:e.replayed,result:.choiceSet(e.data))
    case .recordOffer: let e=try await mutateExact(.recordOffer,operation:.recordOffer,bytes:bytes,requestID:id,as:PplOfferRevisionResult.self);return .init(replayed:e.replayed,result:.offer(e.data))
    case .recordScenarios: let e=try await mutateExact(.recordScenarios,operation:.recordScenarios,bytes:bytes,requestID:id,as:PplScenarioResult.self);return .init(replayed:e.replayed,result:.scenarios(e.data))
    case .sealEvaluation: let e=try await mutateExact(.sealEvaluation,operation:.sealEvaluation,bytes:bytes,requestID:id,as:PplSealedComparison.self);try e.data.validateManualContract();return .init(replayed:e.replayed,result:.sealed(e.data))
    case .recordOwnerDecision: let e=try await mutateExact(.recordOwnerDecision,operation:.recordOwnerDecision,bytes:bytes,requestID:id,as:PplOwnerDecisionResult.self);return .init(replayed:e.replayed,result:.ownerDecision(e.data))
    }
}
```

- [ ] Create `PplPendingCommandJournal.swift` with this full body. The file is
  an actor-owned array of at most 20 metadata-only entries, written atomically
  with complete-file protection and mode `0600`. Both its containing directory
  and existing file are checked for symlinks before every read/write; observable
  owner, type, mode, and protection mismatches fail closed.

```swift
import CryptoKit
import Darwin
import Foundation

enum PplJournalError: Error, Equatable, Sendable { case symlink, wrongType, wrongOwner, weakPermissions, weakProtection, corrupt, tooMany, duplicate }

struct PplPendingCommand: Codable, Hashable, Sendable {
    let journalSchemaVersion: Int
    let operation: PplCommandOperation
    let requestID: UUID
    let envelopeBytesBase64: String
    let envelopeSHA256: String
    let createdAt: Date

    init(operation: PplCommandOperation, requestID: UUID, envelopeBytes: Data, createdAt: Date = Date()) throws {
        journalSchemaVersion = 1; self.operation = operation; self.requestID = requestID
        envelopeBytesBase64 = envelopeBytes.base64EncodedString()
        envelopeSHA256 = SHA256.hash(data: envelopeBytes).map { String(format:"%02x",$0) }.joined()
        self.createdAt = createdAt
        _ = try validatedEnvelopeBytes()
    }

    func validatedEnvelopeBytes() throws -> Data {
        guard journalSchemaVersion == 1,
              let bytes = Data(base64Encoded: envelopeBytesBase64),
              SHA256.hash(data: bytes).map({String(format:"%02x",$0)}).joined() == envelopeSHA256
        else { throw PplJournalError.corrupt }
        let raw = try JSONDecoder().decode(PplRawJSON.self, from: bytes)
        guard case .object(let object) = raw,
              Set(object.keys) == Set(["schema_version","request_id","expected_head_id","body"]),
              object["schema_version"] == .number(1),
              object["request_id"] == .string(requestID.uuidString.lowercased())
        else { throw PplJournalError.corrupt }
        return bytes
    }
}

actor PplPendingCommandJournal {
    private let fileURL: URL
    private let fileManager: FileManager

    init(fileURL: URL = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
        .appending(path:"PplPendingCommands-v1.json"), fileManager: FileManager = .default) {
        self.fileURL = fileURL; self.fileManager = fileManager
    }

    private func lstatIfPresent(_ url:URL) throws -> stat? {
        var value=stat()
        if lstat(url.path,&value)==0 {
            guard (value.st_mode & S_IFMT) != S_IFLNK else { throw PplJournalError.symlink }
            return value
        }
        guard errno == ENOENT else { throw PplJournalError.wrongType }
        return nil
    }
    private func requireSafeContainer() throws {
        let directory = fileURL.deletingLastPathComponent()
        if let value = try lstatIfPresent(directory) {
            guard (value.st_mode & S_IFMT) == S_IFDIR else { throw PplJournalError.wrongType }
            guard value.st_uid == getuid() else { throw PplJournalError.wrongOwner }
            guard value.st_mode & 0o077 == 0 else { throw PplJournalError.weakPermissions }
        } else {
            try fileManager.createDirectory(at:directory,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700,.protectionKey:FileProtectionType.complete])
        }
        let directoryAttributes = try fileManager.attributesOfItem(atPath:directory.path)
        guard directoryAttributes[.protectionKey] as? FileProtectionType == .complete
        else { throw PplJournalError.weakProtection }
        var cursor = directory.standardizedFileURL
        while cursor.path != "/" {
            _ = try lstatIfPresent(cursor)
            cursor.deleteLastPathComponent()
        }
    }
    private func validateStoredFile() throws {
        guard let value = try lstatIfPresent(fileURL) else { return }
        guard (value.st_mode & S_IFMT) == S_IFREG else { throw PplJournalError.wrongType }
        guard value.st_uid == getuid() else { throw PplJournalError.wrongOwner }
        guard value.st_mode & 0o077 == 0 else { throw PplJournalError.weakPermissions }
        let attributes = try fileManager.attributesOfItem(atPath:fileURL.path)
        guard attributes[.protectionKey] as? FileProtectionType == .complete
        else { throw PplJournalError.weakProtection }
    }
    private func encoder() -> JSONEncoder { let e=JSONEncoder(); e.outputFormatting=[.sortedKeys,.withoutEscapingSlashes]; e.dateEncodingStrategy = .iso8601; return e }
    private func decoder() -> JSONDecoder { let d=JSONDecoder(); d.dateDecodingStrategy = .iso8601; return d }
    private func load() throws -> [PplPendingCommand] {
        try requireSafeContainer(); guard fileManager.fileExists(atPath:fileURL.path) else { return [] }
        try validateStoredFile(); let value = try decoder().decode([PplPendingCommand].self,from:Data(contentsOf:fileURL,options:.mappedIfSafe))
        guard value.count <= 20, Set(value.map(\.requestID)).count == value.count else { throw PplJournalError.corrupt }
        try value.forEach { _ = try $0.validatedEnvelopeBytes() }; return value
    }
    private func store(_ entries: [PplPendingCommand]) throws {
        guard entries.count <= 20 else { throw PplJournalError.tooMany }
        try requireSafeContainer(); try validateStoredFile()
        let sorted = entries.sorted { left,right in
            left.createdAt == right.createdAt
                ? left.requestID.uuidString < right.requestID.uuidString
                : left.createdAt < right.createdAt
        }
        let data = try encoder().encode(sorted)
        try data.write(to:fileURL,options:[.atomic,.completeFileProtection])
        try fileManager.setAttributes(
            [.posixPermissions:0o600,.protectionKey:FileProtectionType.complete],
            ofItemAtPath:fileURL.path)
        try validateStoredFile()
    }
    func entries() throws -> [PplPendingCommand] { try load() }
    func save(_ entry: PplPendingCommand) throws {
        var value=try load(); guard !value.contains(where:{$0.requestID==entry.requestID}) else { throw PplJournalError.duplicate }
        value.append(entry); try store(value)
    }
    func remove(requestID: UUID) throws { try store(try load().filter{$0.requestID != requestID}) }
}
```

Mutation execution is exactly:

```text
generate one UUID for a deliberate tap
encode the complete command once; persist exact bytes before RPC
submit those exact bytes through typed RPC
on success/replay: validate response request_id, delete journal item, return
on timeout/cancel/launch recovery: show 결과 확인 중; call get_ppl_command_result
  applied -> validate stored response, delete item, return
  confirmed_absent -> resubmit exact saved bytes with same UUID
  transport/unknown -> retain item and unresolved state; no new UUID/success
```

`CancellationError` and `URLError.cancelled` are suppressed only as view-load
cancellation; for a persisted mutation they enter recovery. Tests recreate the
model/journal, simulate lost response, assert one UUID/two network sends maximum,
and prove `confirmed_absent` resubmits byte-identically.

## Step 3: Implement validation without business math

- [ ] Create `PplDraftValidation.swift` with this complete body. Its only
  arithmetic is contract-shape equality/sum/order; it never derives commercial
  outputs. The server remains authoritative.

```swift
import Foundation

struct PplFieldError: Error, Equatable, Hashable, Sendable { let path: String; let messageKo: String }

enum PplDraftValidation {
    private static let key = try! NSRegularExpression(pattern:#"^[a-z][a-z0-9_-]{0,63}$"#)
    private static let money = try! NSRegularExpression(pattern:#"^(0|[1-9][0-9]*)$"#)
    static let fixedConstraints: Set<String> = ["inventory_available","timing_operationally_usable","regulatory_approved","target_audience_fit","price_promotion_compatible","competing_promotion_clear","category_exclusivity_clear","required_deliverables_complete","make_good_refund_adequate","outcome_measurable"]

    private static func matches(_ regex:NSRegularExpression,_ text:String)->Bool { regex.firstMatch(in:text,range:NSRange(text.startIndex...,in:text)) != nil }
    private static func text(_ value:String?,_ path:String,_ limit:Int,required:Bool=true)->[PplFieldError] {
        guard let value else { return required ? [.init(path:path,messageKo:"필수 값입니다.")] : [] }
        return value.isEmpty || value.count>limit || value != value.trimmingCharacters(in:.whitespacesAndNewlines) || value.unicodeScalars.contains("\0")
            ? [.init(path:path,messageKo:"문자 형식을 확인해 주세요.")] : []
    }
    private static func keyText(_ value:String,_ path:String)->[PplFieldError] { matches(key,value) ? [] : [.init(path:path,messageKo:"키 형식을 확인해 주세요.")] }
    private static func moneyText(_ value:CanonicalDecimalString?,_ path:String)->[PplFieldError] { guard let value else{return []}; return matches(money,value.rawValue) && value.rawValue.count <= 18 ? [] : [.init(path:path,messageKo:"원 단위 정수는 최대 18자리로 입력해 주세요.")] }
    private static func decimal(_ value:CanonicalDecimalString?)->Decimal? { value?.decimal }

    static func choice(_ body:PplCreateChoiceSetBody)->[PplFieldError] {
        var e=keyText(body.choiceSetKey,"/body/choice_set_key")+text(body.title,"/body/title",120)+text(body.confirmationReason,"/body/confirmation_reason",500)
        guard (1...20).contains(body.targets.count) else { e.append(.init(path:"/body/targets",messageKo:"대상은 1~20개입니다.")); return e }
        let weights=body.targets.map(\.weight), nonnull=weights.compactMap{$0}
        if !nonnull.isEmpty && nonnull.count != weights.count { e.append(.init(path:"/body/targets",messageKo:"가중치는 모두 입력하거나 모두 비워야 합니다.")) }
        if nonnull.count == weights.count && nonnull.reduce(Decimal.zero,{$0+$1.decimal}) != Decimal(1) { e.append(.init(path:"/body/targets",messageKo:"가중치 합은 정확히 1이어야 합니다.")) }
        if body.targetWindowStart.dateValue >= body.targetWindowEnd.dateValue { e.append(.init(path:"/body/target_window_end",messageKo:"종료는 시작 뒤여야 합니다.")) }
        var refs=Set<String>(); for (i,target) in body.targets.enumerated() {
            e += keyText(target.clientRef,"/body/targets/\(i)/client_ref")
            if !refs.insert(target.clientRef).inserted { e.append(.init(path:"/body/targets/\(i)/client_ref",messageKo:"중복 참조입니다.")) }
            if (target.slotID == nil) == (target.windowLabel == nil) { e.append(.init(path:"/body/targets/\(i)",messageKo:"슬롯 또는 기간 중 하나만 선택해 주세요.")) }
            if target.slotID != nil && target.commissionModelAssumption != nil { e.append(.init(path:"/body/targets/\(i)/commission_model_assumption",messageKo:"슬롯의 수수료 유형은 서버 값을 사용합니다.")) }
            if let w=target.weight, w.rawValue.split(separator:".",omittingEmptySubsequences:false).dropFirst().first?.count ?? 0 > 8 { e.append(.init(path:"/body/targets/\(i)/weight",messageKo:"가중치는 소수 8자리까지입니다.")) }
        }
        if body.targets.filter(\.primaryTarget).count > 1 { e.append(.init(path:"/body/targets",messageKo:"주 대상은 하나까지입니다.")) }
        e += moneyText(body.choiceSetBudgetAmount,"/body/choice_set_budget_amount") + moneyText(body.downsideLimitAmount,"/body/downside_limit_amount")
        return e
    }

    static func choice(_ body:PplReviseChoiceSetBody)->[PplFieldError] {
        var e=text(body.title,"/body/title",120)+text(body.confirmationReason,"/body/confirmation_reason",500)+text(body.revisionReason,"/body/revision_reason",500)
        guard (1...20).contains(body.targets.count) else { e.append(.init(path:"/body/targets",messageKo:"대상은 1~20개입니다.")); return e }
        let weights=body.targets.map(\.weight), nonnull=weights.compactMap{$0}
        if !nonnull.isEmpty && nonnull.count != weights.count { e.append(.init(path:"/body/targets",messageKo:"가중치는 모두 입력하거나 모두 비워야 합니다.")) }
        if nonnull.count == weights.count && nonnull.reduce(Decimal.zero,{$0+$1.decimal}) != Decimal(1) { e.append(.init(path:"/body/targets",messageKo:"가중치 합은 정확히 1이어야 합니다.")) }
        if body.targetWindowStart.dateValue >= body.targetWindowEnd.dateValue { e.append(.init(path:"/body/target_window_end",messageKo:"종료는 시작 뒤여야 합니다.")) }
        var refs=Set<String>(); for (i,target) in body.targets.enumerated() {
            e += keyText(target.clientRef,"/body/targets/\(i)/client_ref")
            if !refs.insert(target.clientRef).inserted { e.append(.init(path:"/body/targets/\(i)/client_ref",messageKo:"중복 참조입니다.")) }
            if (target.slotID == nil) == (target.windowLabel == nil) { e.append(.init(path:"/body/targets/\(i)",messageKo:"슬롯 또는 기간 중 하나만 선택해 주세요.")) }
            if target.slotID != nil && target.commissionModelAssumption != nil { e.append(.init(path:"/body/targets/\(i)/commission_model_assumption",messageKo:"슬롯의 수수료 유형은 서버 값을 사용합니다.")) }
            if let w=target.weight, w.rawValue.split(separator:".",omittingEmptySubsequences:false).dropFirst().first?.count ?? 0 > 8 { e.append(.init(path:"/body/targets/\(i)/weight",messageKo:"가중치는 소수 8자리까지입니다.")) }
        }
        if body.targets.filter(\.primaryTarget).count > 1 { e.append(.init(path:"/body/targets",messageKo:"주 대상은 하나까지입니다.")) }
        e += moneyText(body.choiceSetBudgetAmount,"/body/choice_set_budget_amount") + moneyText(body.downsideLimitAmount,"/body/downside_limit_amount")
        return e
    }

    static func offer(_ body:PplOfferRevisionBody,existingOptionCount:Int)->[PplFieldError] {
        var e=keyText(body.optionKey,"/body/option_key")+text(body.revisionReason,"/body/revision_reason",500)
        if body.mode == .create && !(0..<50).contains(existingOptionCount) { e.append(.init(path:"/body/option_key",messageKo:"선택 묶음의 제안은 최대 50개입니다.")) }
        if body.currency != "KRW" { e.append(.init(path:"/body/currency",messageKo:"통화는 KRW만 지원합니다.")) }
        if body.mode == .create && (body.optionID != nil || body.offerRevisionID != nil) { e.append(.init(path:"/body",messageKo:"신규 제안에는 기존 ID를 넣지 않습니다.")) }
        if body.mode == .revise && (body.optionID == nil || body.offerRevisionID == nil) { e.append(.init(path:"/body",messageKo:"개정할 최신 ID가 필요합니다.")) }
        let amounts:[(CanonicalDecimalString?,String)] = [(body.sourceQuotedAmount,"source_quoted_amount"),(body.quotedBaseAmount,"quoted_base_amount"),(body.quotedVATAmount,"quoted_vat_amount"),(body.nonrecoverableVATAmount,"nonrecoverable_vat_amount"),(body.agencyFee,"agency_fee"),(body.productionCost,"production_cost"),(body.otherCost,"other_cost")]
        for (value,name) in amounts { e += moneyText(value,"/body/\(name)") }
        let source=decimal(body.sourceQuotedAmount),base=decimal(body.quotedBaseAmount),vat=decimal(body.quotedVATAmount),nonrecoverable=decimal(body.nonrecoverableVATAmount)
        switch body.quoteVATBasis {
        case .included: if source == nil || base == nil || vat == nil || nonrecoverable == nil || source! != base!+vat! { e.append(.init(path:"/body/quote_vat_basis",messageKo:"포함 부가세 묶음이 맞지 않습니다.")) }
        case .excluded: if source == nil || base == nil || vat == nil || nonrecoverable == nil || source != base { e.append(.init(path:"/body/quote_vat_basis",messageKo:"별도 부가세 묶음이 맞지 않습니다.")) }
        case .notApplicable: if source == nil || source != base || vat != 0 || nonrecoverable != 0 { e.append(.init(path:"/body/quote_vat_basis",messageKo:"부가세 비대상 묶음이 맞지 않습니다.")) }
        case .unknown: break
        }
        if let nonrecoverable,let vat,nonrecoverable>vat { e.append(.init(path:"/body/nonrecoverable_vat_amount",messageKo:"불공제 부가세가 견적 부가세보다 큽니다.")) }
        guard (1...20).contains(body.deliverables.count) else { e.append(.init(path:"/body/deliverables",messageKo:"제공 항목은 1~20개입니다.")); return e }
        guard (1...200).contains(body.constraintFacts.count) else { e.append(.init(path:"/body/constraint_facts",messageKo:"제약 사실은 1~200개입니다.")); return e }
        var deliverableRefs=Set<String>(); for (i,d) in body.deliverables.enumerated() {
            e += keyText(d.clientRef,"/body/deliverables/\(i)/client_ref")
            if !deliverableRefs.insert(d.clientRef).inserted { e.append(.init(path:"/body/deliverables/\(i)/client_ref",messageKo:"중복 참조입니다.")) }
            if d.proposedAirStart.dateValue >= d.proposedAirEnd.dateValue { e.append(.init(path:"/body/deliverables/\(i)/proposed_air_end",messageKo:"종료는 시작 뒤여야 합니다.")) }
            switch d.program.mode {
            case .canonical: if d.program.programID == nil || d.program.rawTitle != nil || d.program.reason != nil { e.append(.init(path:"/body/deliverables/\(i)/program",messageKo:"등록 프로그램 선택 형식이 맞지 않습니다.")) }
            case .keepRaw:
                if d.program.programID != nil || d.program.rawTitle == nil || d.program.reason == nil { e.append(.init(path:"/body/deliverables/\(i)/program",messageKo:"원문 유지 제목과 사유가 필요합니다.")) }
                if let raw=d.program.rawTitle { e += text(raw,"/body/deliverables/\(i)/program/raw_title",120) }
                if let reason=d.program.reason { e += text(reason,"/body/deliverables/\(i)/program/reason",500) }
            }
        }
        var tuples=Set<String>(); for (i,fact) in body.constraintFacts.enumerated() {
            if !fixedConstraints.contains(fact.constraintCode) { e.append(.init(path:"/body/constraint_facts/\(i)/constraint_code",messageKo:"지원하지 않는 제약 코드입니다.")) }
            switch fact.scopeType {
            case .offer: if fact.targetID != nil || fact.deliverableClientRef != nil { e.append(.init(path:"/body/constraint_facts/\(i)",messageKo:"제안 범위 참조가 맞지 않습니다.")) }
            case .target: if fact.targetID == nil || fact.deliverableClientRef != nil { e.append(.init(path:"/body/constraint_facts/\(i)",messageKo:"대상 범위 참조가 맞지 않습니다.")) }
            case .deliverable: if fact.targetID != nil || fact.deliverableClientRef == nil || !deliverableRefs.contains(fact.deliverableClientRef!) { e.append(.init(path:"/body/constraint_facts/\(i)",messageKo:"제공 항목 참조가 맞지 않습니다.")) }
            }
            let tuple="\(fact.constraintCode)|\(fact.scopeType.rawValue)|\(fact.targetID?.rawValue.description ?? fact.deliverableClientRef ?? "offer")"
            if !tuples.insert(tuple).inserted { e.append(.init(path:"/body/constraint_facts/\(i)",messageKo:"중복 제약 사실입니다.")) }
        }
        return e
    }

    static func scenarios(_ body:PplManualScenariosBody,requirements:PplScenarioRequirementsPage)->[PplFieldError] {
        guard requirements.featureStatus == .active,
              let formula=requirements.formulaVersionID,
              let method=requirements.counterfactualMethod,
              let inputScale=requirements.scenarioInputScale,
              (0...12).contains(inputScale),
              formula == body.formulaVersionID,
              requirements.scenarioMode == body.scenarioMode
        else { return [.init(path:"/body",messageKo:"활성 계산 요구사항을 다시 불러와 주세요.")] }
        var e:[PplFieldError]=[], baselines:[String:PplScenarioBaselineBody]=[:]
        for (index,baseline) in body.baselines.enumerated() {
            if baselines.updateValue(baseline,forKey:baseline.clientRef) != nil { e.append(.init(path:"/body/baselines/\(index)/client_ref",messageKo:"중복 기준선 참조입니다.")) }
        }
        if !(1...20).contains(body.baselines.count) { e.append(.init(path:"/body/baselines",messageKo:"기준선은 1~20개입니다.")) }
        for baseline in body.baselines {
            if baseline.counterfactualMethod != method { e.append(.init(path:"/body/baselines/\(baseline.clientRef)/counterfactual_method",messageKo:"서버가 승인한 기준선 방법과 일치하지 않습니다.")) }
            if body.scenarioMode == .targetLines && (baseline.targetID == nil || baseline.formulaRuleID == nil) { e.append(.init(path:"/body/baselines/\(baseline.clientRef)",messageKo:"대상별 기준선에는 대상과 계산 규칙이 필요합니다.")) }
            if body.scenarioMode == .directCampaignContribution && (baseline.targetID != nil || baseline.formulaRuleID != nil) { e.append(.init(path:"/body/baselines/\(baseline.clientRef)",messageKo:"직접 캠페인 기준선에는 대상과 계산 규칙 ID를 넣지 않습니다.")) }
            let matches=requirements.items.filter { requirement in
                body.scenarioMode == .targetLines
                    ? requirement.ruleID == baseline.formulaRuleID && requirement.targetID == baseline.targetID
                    : baseline.formulaRuleID == nil && baseline.targetID == nil && requirement.targetID == nil && requirement.metricCode == baseline.metricCode && requirement.unitCode == baseline.unitCode
            }
            guard matches.count==1 else { e.append(.init(path:"/body/baselines/\(baseline.clientRef)",messageKo:"서버 요구사항과 일치하지 않습니다.")); continue }
            let requirement=matches[0]; if !requirement.inputAllowed || requirement.metricCode != baseline.metricCode || requirement.unitCode != baseline.unitCode { e.append(.init(path:"/body/baselines/\(baseline.clientRef)",messageKo:"지표·단위 입력이 허용되지 않습니다.")) }
            let values=body.values.filter{$0.baselineClientRef==baseline.clientRef}; if Set(values.map(\.scenario)) != Set([.downside,.base,.upside]) || values.count != 3 { e.append(.init(path:"/body/values",messageKo:"각 기준선에 하방·기준·상방 값이 하나씩 필요합니다.")); continue }
            for value in values { let scale=value.value.rawValue.split(separator:".",omittingEmptySubsequences:false).dropFirst().first?.count ?? 0; if scale>inputScale { e.append(.init(path:"/body/values",messageKo:"서버 허용 소수 자릿수를 초과했습니다.")) } }
            let map=Dictionary(uniqueKeysWithValues:values.map{($0.scenario,$0.value.decimal)}); if map[.downside]! > map[.base]! || map[.base]! > map[.upside]! { e.append(.init(path:"/body/values",messageKo:"하방 ≤ 기준 ≤ 상방 순서여야 합니다.")) }
        }
        if body.values.contains(where:{baselines[$0.baselineClientRef]==nil}) { e.append(.init(path:"/body/values",messageKo:"알 수 없는 기준선 참조입니다.")) }
        return e
    }
}
```

No validation function contains `allInCost`, `profit`, `breakEven`, `ceiling`,
`budget`, `contribution`, or action-selection output. A test grep pins that
absence, and every invalid-draft test asserts the scripted API call count stays
zero.

## Step 4: Implement explicit model states

- [ ] Create `PplDecisionModel.swift` with this complete body. Capability—not a
  local role guess—selects role/state; reads preserve accepted content on
  cancellation and discard old generations. A persisted mutation treats both
  `CancellationError` and `URLError.cancelled` as ambiguous and reconciles; only
  a decoded stable API rejection is confirmed-not-applied and removable.

```swift
import Foundation
import Observation

enum PplLoadState<Value: Sendable>: Sendable { case idle, loading(previous:Value?), empty, loaded(Value), failure(PplDisplayError,previous:Value?) }
enum PplFeatureState: Equatable, Sendable { case unavailable, checking, nonmember, revoked, viewer, ownerFormatPending, ownerPolicyInactive, ownerActive, contractFailure }
enum PplCommandState: Equatable, Sendable { case idle, submitting, reconciling, applied(replayed:Bool), unresolved, failure(PplDisplayError) }
struct PplDisplayError: Error, Equatable, Sendable { let code:String; let messageKo:String
    static let contract = Self(code:"PPL_CLIENT_CONTRACT",messageKo:"검증 실패")
    static let network = Self(code:"PPL_CLIENT_NETWORK",messageKo:"결과 확인 중")
    init(code:String,messageKo:String){self.code=code;self.messageKo=messageKo}
    init(_ error:PplAPIError){code=error.stableCode.rawValue;messageKo=error.messageKo}
}

@MainActor @Observable final class PplDecisionModel {
    private let fetcher:any PplDecisionFetching
    private let resubmitter:any PplPendingCommandResubmitting
    private let journal:PplPendingCommandJournal
    private var cardsGeneration=0
    private var comparisonGeneration=0
    private var referencesGeneration=0
    private var scenarioGeneration=0
    private var evidenceGeneration=0
    private var historyGeneration=0

    var featureState:PplFeatureState = .unavailable
    var capabilities:PplDecisionCapabilities?
    var cards:PplLoadState<[PplChoiceSetCard]> = .idle
    var comparison:PplLoadState<PplComparison> = .idle
    var references:PplLoadState<PplReferencePage> = .idle
    var scenarioRequirements:PplLoadState<PplScenarioRequirementsPage> = .idle
    var evidence:PplLoadState<PplEvidencePage> = .idle
    var history:PplLoadState<PplRevisionHistoryPage> = .idle
    var commandState:PplCommandState = .idle
    var lastAppliedResult:PplAppliedResult?
    var validationErrors:[PplFieldError] = []

    init(fetcher:any PplDecisionFetching,
         resubmitter:any PplPendingCommandResubmitting,
         journal:PplPendingCommandJournal) {
        self.fetcher=fetcher; self.resubmitter=resubmitter; self.journal=journal
    }
    convenience init(api:PplDecisionAPI,journal:PplPendingCommandJournal=PplPendingCommandJournal()) { self.init(fetcher:api,resubmitter:api,journal:journal) }

    var showsDecisionTab:Bool { [.viewer,.ownerFormatPending,.ownerPolicyInactive,.ownerActive].contains(featureState) }
    var canMutate:Bool { featureState == .ownerActive && capabilities?.canMutate == true }
    func referencePage(kind:PplReferenceKind,query:String?=nil,channelID:PplInt64ID?=nil) async throws -> PplReferencePage {
        try await fetcher.referenceData(.init(kind:kind,filters:.init(query:query,channelID:channelID),limit:50,after:nil)).data
    }
    func requirements(choiceRevisionID:PplInt64ID,offerRevisionID:PplInt64ID) async throws -> PplScenarioRequirementsPage {
        try await fetcher.scenarioRequirements(.init(choiceSetRevisionID:choiceRevisionID,offerRevisionID:offerRevisionID,limit:50,after:nil)).data
    }

    func refreshCapabilities() async {
        let prior=featureState; featureState = .checking
        do {
            let value=try await fetcher.capabilities().data; try validateCapabilities(value); capabilities=value
            switch value.memberState {
            case .nonmember: featureState = .nonmember
            case .revoked: featureState = .revoked
            case .viewer: featureState = .viewer
            case .owner:
                if value.initialFormatStatus == .ownerRulingRequired { featureState = .ownerFormatPending }
                else if value.featureStatus != .active { featureState = .ownerPolicyInactive }
                else { featureState = .ownerActive }
            }
        } catch is CancellationError { featureState = capabilities == nil ? .unavailable : prior }
        catch let e as URLError where e.code == .cancelled { featureState = capabilities == nil ? .unavailable : prior }
        catch is PplAPIError { featureState = .contractFailure }
        catch is PplContractError { featureState = .contractFailure }
        catch { featureState = .unavailable }
    }
    private func validateCapabilities(_ value:PplDecisionCapabilities) throws {
        guard value.contractVersion=="ppl-offer-api-v1" else { throw PplContractError.invalidSchema }
        let activeIDCount=[value.activeFormulaVersionID,value.activeRiskPolicyID,
                           value.activePolicyActivationID].compactMap{$0}.count
        switch value.featureStatus {
        case .active: guard activeIDCount==3 else { throw PplContractError.invalidSchema }
        case .infrastructureOnly,.policyInactive:
            guard activeIDCount==0 else { throw PplContractError.invalidSchema }
        }
        switch value.memberState {
        case .nonmember,.revoked:
            guard !value.canRead && !value.canMutate && !value.canApprovePolicy &&
                    activeIDCount == 0 && value.featureStatus != .active
            else { throw PplContractError.invalidSchema }
        case .viewer: guard value.canRead && !value.canMutate && !value.canApprovePolicy else { throw PplContractError.invalidSchema }
        case .owner:
            guard value.canRead && value.canMutate && value.canApprovePolicy
            else { throw PplContractError.invalidSchema }
        }
    }
    private func priorCards()->[PplChoiceSetCard]? { switch cards { case .loaded(let v):return v; case .loading(let v):return v; case .failure(_,let v):return v; default:return nil } }
    private func priorComparison()->PplComparison? { switch comparison { case .loaded(let v):return v; case .loading(let v):return v; case .failure(_,let v):return v; default:return nil } }
    private func prior<Value:Sendable>(_ state:PplLoadState<Value>)->Value? {
        switch state { case .loaded(let v):return v;case .loading(let v):return v;case .failure(_,let v):return v;default:return nil }
    }

    func loadCards(after:String?=nil) async {
        guard capabilities?.canRead == true else { return }
        cardsGeneration += 1; let mine=cardsGeneration, previous=priorCards(); cards = .loading(previous:previous)
        do {
            let page=try await fetcher.choiceSetCards(.init(statuses:nil,limit:50,after:after)).data
            guard mine==cardsGeneration else{return}; let merged=after==nil ? page.items : (previous ?? [])+page.items
            cards=merged.isEmpty ? .empty : .loaded(merged)
        } catch is CancellationError { if mine==cardsGeneration { cards=previous.map { .loaded($0) } ?? .idle } }
        catch let e as URLError where e.code == .cancelled { if mine==cardsGeneration { cards=previous.map { .loaded($0) } ?? .idle } }
        catch let e as PplAPIError { if mine==cardsGeneration { cards = .failure(.init(e),previous:previous) } }
        catch { if mine==cardsGeneration { cards = .failure(.contract,previous:previous) } }
    }
    func loadComparison(batchID:PplInt64ID,after:String?=nil) async {
        comparisonGeneration += 1; let mine=comparisonGeneration, previous=priorComparison(); comparison = .loading(previous:previous)
        do { let value=try await fetcher.comparison(.init(evaluationBatchID:batchID,limit:50,after:after)).data; guard mine==comparisonGeneration else{return}; comparison = .loaded(value) }
        catch is CancellationError { if mine==comparisonGeneration { comparison=previous.map { .loaded($0) } ?? .idle } }
        catch let e as URLError where e.code == .cancelled { if mine==comparisonGeneration { comparison=previous.map { .loaded($0) } ?? .idle } }
        catch let e as PplAPIError { if mine==comparisonGeneration { comparison = .failure(.init(e),previous:previous) } }
        catch { if mine==comparisonGeneration { comparison = .failure(.contract,previous:previous) } }
    }

    func loadReferences(kind:PplReferenceKind,query:String?=nil,channelID:PplInt64ID?=nil,after:String?=nil) async {
        guard capabilities?.canRead == true else{return};referencesGeneration += 1;let mine=referencesGeneration,previous=prior(references);references = .loading(previous:previous)
        do { let value=try await fetcher.referenceData(.init(kind:kind,filters:.init(query:query,channelID:channelID),limit:50,after:after)).data;guard mine==referencesGeneration else{return};references=value.items.isEmpty ? .empty:.loaded(value) }
        catch is CancellationError { if mine==referencesGeneration { references=previous.map{.loaded($0)} ?? .idle } }
        catch let e as URLError where e.code == .cancelled { if mine==referencesGeneration { references=previous.map{.loaded($0)} ?? .idle } }
        catch let e as PplAPIError { if mine==referencesGeneration { references = .failure(.init(e),previous:previous) } }
        catch { if mine==referencesGeneration { references = .failure(.contract,previous:previous) } }
    }
    func loadScenarioRequirements(choiceRevisionID:PplInt64ID,offerRevisionID:PplInt64ID) async {
        guard capabilities?.canRead == true else{return};scenarioGeneration += 1;let mine=scenarioGeneration,previous=prior(scenarioRequirements);scenarioRequirements = .loading(previous:previous)
        do { let value=try await fetcher.scenarioRequirements(.init(choiceSetRevisionID:choiceRevisionID,offerRevisionID:offerRevisionID,limit:50,after:nil)).data;guard mine==scenarioGeneration else{return};scenarioRequirements=value.items.isEmpty ? .empty:.loaded(value) }
        catch is CancellationError { if mine==scenarioGeneration { scenarioRequirements=previous.map{.loaded($0)} ?? .idle } }
        catch let e as URLError where e.code == .cancelled { if mine==scenarioGeneration { scenarioRequirements=previous.map{.loaded($0)} ?? .idle } }
        catch let e as PplAPIError { if mine==scenarioGeneration { scenarioRequirements = .failure(.init(e),previous:previous) } }
        catch { if mine==scenarioGeneration { scenarioRequirements = .failure(.contract,previous:previous) } }
    }
    func loadEvidence(batchID:PplInt64ID,section:PplEvidenceSection,after:String?=nil) async {
        guard capabilities?.canRead == true else{return};evidenceGeneration += 1;let mine=evidenceGeneration,previous=prior(evidence);evidence = .loading(previous:previous)
        do { let value=try await fetcher.evidence(.init(evaluationBatchID:batchID,section:section,limit:50,after:after)).data;guard mine==evidenceGeneration else{return};evidence=value.items.isEmpty ? .empty:.loaded(value) }
        catch is CancellationError { if mine==evidenceGeneration { evidence=previous.map{.loaded($0)} ?? .idle } }
        catch let e as URLError where e.code == .cancelled { if mine==evidenceGeneration { evidence=previous.map{.loaded($0)} ?? .idle } }
        catch let e as PplAPIError { if mine==evidenceGeneration { evidence = .failure(.init(e),previous:previous) } }
        catch { if mine==evidenceGeneration { evidence = .failure(.contract,previous:previous) } }
    }
    func loadHistory(entity:PplHistoryEntity,id:PplInt64ID,after:String?=nil) async {
        guard capabilities?.canRead == true else{return};historyGeneration += 1;let mine=historyGeneration,previous=prior(history);history = .loading(previous:previous)
        do { let value=try await fetcher.revisionHistory(.init(entityType:entity,entityID:id,limit:50,after:after)).data;guard mine==historyGeneration else{return};history=value.items.isEmpty ? .empty:.loaded(value) }
        catch is CancellationError { if mine==historyGeneration { history=previous.map{.loaded($0)} ?? .idle } }
        catch let e as URLError where e.code == .cancelled { if mine==historyGeneration { history=previous.map{.loaded($0)} ?? .idle } }
        catch let e as PplAPIError { if mine==historyGeneration { history = .failure(.init(e),previous:previous) } }
        catch { if mine==historyGeneration { history = .failure(.contract,previous:previous) } }
    }

    func submit(_ command:PplCommand<PplCreateVendorBody>,errors:[PplFieldError]) async { await submitPersisted(operation:.createVendor,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplReviseVendorBody>,errors:[PplFieldError]) async { await submitPersisted(operation:.reviseVendor,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplCreateChoiceSetBody>,errors:[PplFieldError]) async { await submitPersisted(operation:.createChoiceSet,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplReviseChoiceSetBody>,errors:[PplFieldError]) async { await submitPersisted(operation:.reviseChoiceSet,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplOfferRevisionBody>,errors:[PplFieldError]) async { await submitPersisted(operation:.recordOffer,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplManualScenariosBody>,errors:[PplFieldError]) async { await submitPersisted(operation:.recordScenarios,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplSealEvaluationBody>,errors:[PplFieldError]=[]) async { await submitPersisted(operation:.sealEvaluation,command:command,errors:errors) }
    func submit(_ command:PplCommand<PplOwnerDecisionBody>,errors:[PplFieldError]=[]) async { await submitPersisted(operation:.recordOwnerDecision,command:command,errors:errors) }

    private func submitPersisted<Body:Encodable & Sendable>(operation:PplCommandOperation,command:PplCommand<Body>,errors:[PplFieldError]) async {
        validationErrors=errors; guard errors.isEmpty,canMutate else{return}
        let encoder=JSONEncoder();encoder.keyEncodingStrategy = .convertToSnakeCase;encoder.outputFormatting=[.sortedKeys,.withoutEscapingSlashes]
        do {
            let bytes=try encoder.encode(command), entry=try PplPendingCommand(operation:operation,requestID:command.requestID.rawValue,envelopeBytes:bytes)
            try await journal.save(entry);commandState = .submitting
            do { let outcome=try await resubmitter.resubmitPersisted(entry);try await journal.remove(requestID:entry.requestID);lastAppliedResult=outcome.result;commandState = .applied(replayed:outcome.replayed) }
            catch let api as PplAPIError { try await journal.remove(requestID:entry.requestID);commandState = .failure(.init(api)) }
            catch { commandState = .reconciling;await reconcile(entry) }
        } catch { commandState = .failure(.contract) }
    }
    func recoverPendingCommands() async {
        do { for entry in try await journal.entries() { commandState = .reconciling;await reconcile(entry) } }
        catch { commandState = .failure(.contract) }
    }
    private func reconcile(_ entry:PplPendingCommand) async {
        do {
            let request=PplCommandResultRequest(operation:entry.operation,requestID:PplUUID(entry.requestID))
            let result=try await fetcher.commandResult(request).data
            switch result.state {
            case .applied:
                guard let response=result.response else { throw PplContractError.invalidRecoveryShape }
                lastAppliedResult=try PplAppliedResult.decode(response.data.raw,operation:entry.operation)
                try await journal.remove(requestID:entry.requestID);commandState = .applied(replayed:true)
            case .confirmedAbsent:
                do { let outcome=try await resubmitter.resubmitPersisted(entry);try await journal.remove(requestID:entry.requestID);lastAppliedResult=outcome.result;commandState = .applied(replayed:outcome.replayed) }
                catch let api as PplAPIError { try await journal.remove(requestID:entry.requestID);commandState = .failure(.init(api)) }
                catch { commandState = .unresolved }
            }
        } catch { commandState = .unresolved }
    }
}
```

The designated initializer has no production defaults. The production view
creates one `PplDecisionAPI` actor and passes that same actor through
`PplDecisionModel(api: PplDecisionAPI())`; tests pass one scripted actor through
both protocol slots.
`EvidenceLedgerApp` remains the sole auth-state authority: this model never signs
in, signs out, or changes the root authenticated flag.

## Step 5: Build Korean owner flow

- [ ] Create `PplDecisionViews.swift` with this complete body. The only numeric
  relation computed here is a presentation comparison between two already
  sealed server strings; it never selects an action or derives formula, budget,
  break-even, scenario, or ceiling values.

```swift
import SwiftUI

enum PplDecisionPresentation {
    static func quote(_ item:PplOfferEvaluation)->String { PplExactKRW.string(item.quotedBaseAmount) }
    static func action(_ item:PplOfferEvaluation)->String {
        switch item.manualPolicyAction {
        case .buy:return "구매 검토"
        case .test:return "시험 예약 검토"
        case .negotiate:return "협상 필요"
        case .skip:return "진행 보류"
        case .needsInfo:return "정보 필요"
        }
    }
    static func ownerAction(_ value:PplOwnerAction)->String {
        switch value { case .acceptBuy:return "구매 승인";case .acceptTest:return "시험 예약 승인";case .negotiate:return "협상 요청";case .decline:return "진행 안 함";case .requestInfo:return "정보 요청";case .override:return "소유자 예외 결정" }
    }
    static func ceiling(_ item:PplOfferEvaluation)->String {
        guard let quote=item.quotedBaseAmount,let ceiling=item.scenarioBasedQuoteCeiling else{return "상한 비교 불가"}
        if quote.decimal < ceiling.decimal{return "견적이 계산 상한 미만"}
        if quote.decimal == ceiling.decimal{return "견적이 계산 상한과 같음"}
        return "견적이 계산 상한 초과"
    }
    static let ownerActions:[PplOwnerAction] = PplOwnerAction.allCases
}

private func pplVisibleError(_ error:any Error)->PplDisplayError {
    if let api=error as? PplAPIError{return .init(api)}
    if error is PplContractError{return .contract}
    return .init(code:"PPL_CLIENT_NETWORK",messageKo:"참조 자료를 불러오지 못했습니다. 다시 시도해 주세요.")
}
private func pplOptionalText(_ value:String)->String? { value.isEmpty ? nil:value }
private func pplMoney(_ value:String,path:String,errors:inout [PplFieldError])->CanonicalDecimalString? {
    guard !value.isEmpty else{return nil};do{return try CanonicalDecimalString(value)}catch{errors.append(.init(path:path,messageKo:"원 단위 숫자 형식을 확인해 주세요."));return nil}
}
private func pplTimestamp(_ value:String,path:String,errors:inout [PplFieldError])->PplTimestamp? {
    do{return try PplTimestamp(value)}catch{errors.append(.init(path:path,messageKo:"UTC 시각 형식을 확인해 주세요."));return nil}
}
private func pplOptionalTimestamp(_ value:String,path:String,errors:inout [PplFieldError])->PplTimestamp? {
    guard !value.isEmpty else{return nil};return pplTimestamp(value,path:path,errors:&errors)
}
private func pplDecimal(_ value:String,path:String,errors:inout [PplFieldError])->CanonicalDecimalString? {
    guard !value.isEmpty else{return nil};do{return try CanonicalDecimalString(value)}catch{errors.append(.init(path:path,messageKo:"소수 형식을 확인해 주세요."));return nil}
}
private func pplDate(_ value:String,path:String,errors:inout [PplFieldError])->PplDate? {
    guard !value.isEmpty else{return nil};do{return try PplDate(value)}catch{errors.append(.init(path:path,messageKo:"날짜 형식을 확인해 주세요."));return nil}
}
private func pplSHA(_ value:String,path:String,errors:inout [PplFieldError])->PplSHA256? {
    guard !value.isEmpty else{return nil};do{return try PplSHA256(value)}catch{errors.append(.init(path:path,messageKo:"SHA-256 형식을 확인해 주세요."));return nil}
}
private func pplPositiveInt(_ value:String,path:String,errors:inout [PplFieldError])->Int? {
    guard !value.isEmpty else{return nil};guard let number=Int(value),number>0 else{errors.append(.init(path:path,messageKo:"양의 정수를 입력해 주세요."));return nil};return number
}
private func pplID(_ value:String,path:String,errors:inout [PplFieldError])->PplInt64ID? {
    guard let number=Int64(value) else{errors.append(.init(path:path,messageKo:"양의 ID를 입력해 주세요."));return nil};do{return try PplInt64ID(number)}catch{errors.append(.init(path:path,messageKo:"양의 ID를 입력해 주세요."));return nil}
}

private struct PplFormErrors:View {
    let errors:[PplFieldError]
    var body:some View { if !errors.isEmpty { Section("입력 확인"){ForEach(Array(errors.enumerated()),id:\.offset){_,error in Text("\(error.path): \(error.messageKo)").foregroundStyle(.red)}} } }
}
private struct PplReferenceError:View {
    let error:PplDisplayError?
    var body:some View { if let error { Text("\(error.code): \(error.messageKo)").foregroundStyle(.red) } }
}
private struct PplOptionalBoolPicker:View {
    let title:String;@Binding var selection:Bool?
    var body:some View { Picker(title,selection:$selection){Text("선택하지 않음").tag(Optional<Bool>.none);Text("예").tag(Optional(true));Text("아니오").tag(Optional(false))} }
}
private enum PplTargetInputMode:String,CaseIterable,Hashable { case slot="방송 슬롯",window="기간 직접 입력" }
private struct PplTargetDraft:Identifiable {
    let id=UUID();var clientRef="";var mode:PplTargetInputMode?;var slot:PplReferenceItem?;var windowLabel="";var weight="";var primary:Bool?;var commissionModel="";var source="";var reason=""
}
private struct PplDeliverableDraft:Identifiable {
    let id=UUID();var clientRef="";var channel:PplReferenceItem?;var programMode:PplProgramMode?;var program:PplReferenceItem?;var rawTitle="";var rawReason="";var start="";var end="";var placement:PplPlacementMode?;var integration:PplIntegrationLevel?;var duration="";var exposure="";var productUsed:Bool?;var brandSpoken:Bool?;var closeUp:Bool?;var exclusivity="";var replay:Bool?;var ott:Bool?;var onlineClip:Bool?;var clipRights="";var makeGood="";var cancellation="";var guarantee="";var notes=""
}
private struct PplConstraintDraft:Identifiable {
    let id=UUID();let code:String;var value:PplConstraintValue?;var scope:PplConstraintScope?;var targetID="";var deliverableRef="";var source="";var reason=""
}
private extension PplReferenceItem { var revisionReady:Bool { revisionID != nil } }
extension PplReferenceItem: Identifiable {}

struct PplDecisionRootView: View {
    @Bindable var model:PplDecisionModel
    @State private var showVendors=false
    @State private var showChoice=false
    var body:some View {
        NavigationStack {
            Group {
                switch model.featureState {
                case .ownerFormatPending:ContentUnavailableView("입력 방식 확정 필요",systemImage:"person.crop.circle.badge.questionmark",description:Text("소유자 확정 전에는 PPL 판단을 기록할 수 없습니다."))
                case .ownerPolicyInactive:ContentUnavailableView("정책 비활성",systemImage:"lock",description:Text("소유자 확정 계산·위험 정책이 활성화되지 않았습니다."))
                case .viewer,.ownerActive:cardList
                case .checking:ProgressView("권한 확인 중")
                case .contractFailure:ContentUnavailableView("검증 실패",systemImage:"exclamationmark.shield")
                default:ContentUnavailableView("사용 권한 없음",systemImage:"person.crop.circle.badge.xmark")
                }
            }
            .navigationTitle("PPL 판단")
            .toolbar { if model.canMutate { ToolbarItemGroup(placement:.topBarTrailing) { Button("공급자 관리"){showVendors=true}.accessibilityLabel("PPL 공급자 추가 또는 개정");Button("선택 묶음 추가"){showChoice=true}.accessibilityLabel("PPL 선택 묶음 추가") } } }
            .sheet(isPresented:$showVendors){PplVendorList(model:model)}
            .sheet(isPresented:$showChoice){PplChoiceSetForm(model:model,existing:nil)}
            .task { await model.recoverPendingCommands();await model.refreshCapabilities();if model.showsDecisionTab { await model.loadCards() } }
        }
    }
    @ViewBuilder private var cardList:some View {
        switch model.cards {
        case .idle,.loading:ProgressView("목록 불러오는 중")
        case .empty:ContentUnavailableView("선택 묶음 없음",systemImage:"tray")
        case .loaded(let cards),.failure(_,let cards?):List(cards,id:\.choiceSetID){card in NavigationLink(value:card){VStack(alignment:.leading){Text(card.title);Text("\(card.vendorNameKo) · \(card.productNameKo)").font(.caption);Text("제안 \(card.optionCount)개").font(.caption)}}}.navigationDestination(for:PplChoiceSetCard.self){PplChoiceDetailView(model:model,card:$0)}
        case .failure(let error,nil):ContentUnavailableView(error.messageKo,systemImage:"exclamationmark.triangle")
        }
    }
}

struct PplVendorList:View {
    let model:PplDecisionModel
    @State private var vendors:[PplReferenceItem]=[]
    @State private var loadError:PplDisplayError?
    @State private var creating=false
    @State private var editing:PplReferenceItem?
    var body:some View { NavigationStack { List {
        PplReferenceError(error:loadError)
        ForEach(vendors){vendor in
            HStack { VStack(alignment:.leading){Text(vendor.labelKo);Text(vendor.key ?? "키 없음").font(.caption)};Spacer();Button("개정"){editing=vendor}.disabled(!vendor.revisionReady) }
        }
    }.navigationTitle("공급자 관리").toolbar { Button("추가"){creating=true} }
      .task{await load()}
      .sheet(isPresented:$creating,onDismiss:{Task{await load()}}){PplVendorForm(model:model,existing:nil)}
      .sheet(item:$editing,onDismiss:{Task{await load()}}){PplVendorForm(model:model,existing:$0)} } }
    private func load() async {
        do { vendors=try await model.referencePage(kind:.vendor).items;loadError=nil }
        catch is CancellationError { return }
        catch let error as URLError where error.code == .cancelled { return }
        catch { loadError=pplVisibleError(error) }
    }
}

struct PplVendorForm:View {
    @Environment(\.dismiss) private var dismiss
    let model:PplDecisionModel;let existing:PplReferenceItem?
    @State private var key=""
    @State private var name=""
    @State private var contact=""
    @State private var source=""
    @State private var reason=""
    @State private var revisionReason=""
    @State private var type:PplVendorType?
    @State private var active:Bool?
    @State private var formErrors:[PplFieldError]=[]
    var body:some View { NavigationStack { Form {
        PplFormErrors(errors:formErrors)
        TextField("공급자 키",text:$key).accessibilityLabel("공급자 고유 키")
        TextField("공급자 이름",text:$name).accessibilityLabel("공급자 한글 이름")
        Picker("공급자 유형",selection:$type){Text("선택").tag(Optional<PplVendorType>.none);ForEach(PplVendorType.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
        TextField("연락 메모",text:$contact)
        if existing != nil {
            Picker("활성 상태",selection:$active){Text("선택").tag(Optional<Bool>.none);Text("활성").tag(Optional(true));Text("비활성").tag(Optional(false))}
            TextField("개정 사유",text:$revisionReason,axis:.vertical)
        }
        TextField("근거 참조",text:$source).accessibilityLabel("공급자 근거 참조")
        TextField("확인 사유",text:$reason,axis:.vertical).accessibilityLabel("공급자 확인 사유")
    }.navigationTitle(existing == nil ? "공급자 추가":"공급자 개정")
      .onAppear{if let existing,key.isEmpty{name=existing.labelKo;key=existing.key ?? ""}}
      .toolbar { Button("저장"){Task{await save()}}.accessibilityLabel("공급자 저장") } } }
    private func save() async {
        var errors:[PplFieldError]=[]
        if key.isEmpty{errors.append(.init(path:"/body/vendor_key",messageKo:"공급자 키를 입력해 주세요."))}
        if name.isEmpty{errors.append(.init(path:"/body/name_ko",messageKo:"공급자 이름을 입력해 주세요."))}
        guard let type else{formErrors=errors+[.init(path:"/body/vendor_type",messageKo:"공급자 유형을 선택해 주세요.")];return}
        if reason.isEmpty{errors.append(.init(path:"/body/confirmation_reason",messageKo:"확인 사유를 입력해 주세요."))}
        if let existing {
            guard let revision=existing.revisionID else{formErrors=errors+[.init(path:"/expected_head_id",messageKo:"최신 공급자 개정을 다시 불러와 주세요.")];return}
            guard let active else{formErrors=errors+[.init(path:"/body/active",messageKo:"활성 상태를 선택해 주세요.")];return}
            if revisionReason.isEmpty{errors.append(.init(path:"/body/revision_reason",messageKo:"개정 사유를 입력해 주세요."))}
            let body=PplReviseVendorBody(vendorID:existing.id,vendorRevisionID:revision,vendorKey:key,nameKo:name,vendorType:type,contactNote:pplOptionalText(contact),sourceRef:pplOptionalText(source),confirmationReason:reason,active:active,revisionReason:revisionReason)
            await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:revision,body:body),errors:errors)
        } else {
            let body=PplCreateVendorBody(vendorKey:key,nameKo:name,vendorType:type,contactNote:pplOptionalText(contact),sourceRef:pplOptionalText(source),confirmationReason:reason)
            await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:nil,body:body),errors:errors)
        }
        formErrors=model.validationErrors;if case .applied=model.commandState{dismiss()}
    }
}

struct PplChoiceSetForm:View {
    @Environment(\.dismiss) private var dismiss
    let model:PplDecisionModel;let existing:PplChoiceSetCard?
    @State private var vendors:[PplReferenceItem]=[]
    @State private var products:[PplReferenceItem]=[]
    @State private var slots:[PplReferenceItem]=[]
    @State private var vendor:PplReferenceItem?
    @State private var product:PplReferenceItem?
    @State private var key=""
    @State private var title=""
    @State private var start=""
    @State private var end=""
    @State private var deadline=""
    @State private var budget=""
    @State private var downside=""
    @State private var audience=""
    @State private var reason=""
    @State private var source=""
    @State private var revisionReason=""
    @State private var objective:PplObjective?
    @State private var experimental:Bool?
    @State private var reopen:Bool?
    @State private var targets:[PplTargetDraft]=[.init()]
    @State private var loadError:PplDisplayError?
    @State private var formErrors:[PplFieldError]=[]
    var body:some View { NavigationStack { Form {
        PplFormErrors(errors:formErrors);PplReferenceError(error:loadError)
        if existing == nil {
            Picker("공급자",selection:$vendor){Text("선택").tag(Optional<PplReferenceItem>.none);ForEach(vendors){Text($0.labelKo).tag(Optional($0))}}
            Picker("상품",selection:$product){Text("선택").tag(Optional<PplReferenceItem>.none);ForEach(products){Text($0.labelKo).tag(Optional($0))}}
            TextField("선택 묶음 키",text:$key).accessibilityLabel("선택 묶음 고유 키")
        }
        TextField("제목",text:$title)
        Picker("목표",selection:$objective){Text("선택").tag(Optional<PplObjective>.none);ForEach(PplObjective.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
        TextField("시작 UTC",text:$start).accessibilityLabel("대상 기간 시작 UTC");TextField("종료 UTC",text:$end).accessibilityLabel("대상 기간 종료 UTC");TextField("결정 기한 UTC",text:$deadline)
        TextField("예산 원",text:$budget).keyboardType(.numberPad).accessibilityLabel("선택 묶음 예산 원");TextField("하방 한도 원",text:$downside).keyboardType(.numberPad).accessibilityLabel("하방 손실 한도 원")
        Picker("시험 허용",selection:$experimental){Text("선택").tag(Optional<Bool>.none);Text("허용").tag(Optional(true));Text("허용 안 함").tag(Optional(false))}
        TextField("대상 고객 설명",text:$audience,axis:.vertical)
        Section("대상") {
            ForEach($targets){$target in
                VStack(alignment:.leading){
                    TextField("대상 참조 키",text:$target.clientRef)
                    Picker("대상 방식",selection:$target.mode){Text("선택").tag(Optional<PplTargetInputMode>.none);ForEach(PplTargetInputMode.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
                    if target.mode == .slot { Picker("방송 슬롯",selection:$target.slot){Text("선택").tag(Optional<PplReferenceItem>.none);ForEach(slots){Text($0.labelKo).tag(Optional($0))}} }
                    if target.mode == .window { TextField("기간 라벨",text:$target.windowLabel);TextField("수수료 가정",text:$target.commissionModel) }
                    TextField("가중치(모두 입력하거나 모두 비움)",text:$target.weight)
                    Picker("주 대상",selection:$target.primary){Text("선택").tag(Optional<Bool>.none);Text("예").tag(Optional(true));Text("아니오").tag(Optional(false))}
                    TextField("대상 근거 참조",text:$target.source);TextField("대상 확인 사유",text:$target.reason)
                    if targets.count>1 { Button("이 대상 삭제",role:.destructive){targets.removeAll{$0.id==target.id}} }
                }
            }
            Button("대상 추가"){if targets.count<20{targets.append(.init())}}
        }
        if existing != nil {
            Picker("종료된 묶음 다시 열기",selection:$reopen){Text("선택").tag(Optional<Bool>.none);Text("예").tag(Optional(true));Text("아니오").tag(Optional(false))}
            TextField("개정 사유",text:$revisionReason,axis:.vertical)
        }
        TextField("근거 참조",text:$source);TextField("확인 사유",text:$reason,axis:.vertical)
    }.navigationTitle(existing == nil ? "선택 묶음 추가":"선택 묶음 개정")
      .onAppear{if let existing,title.isEmpty{title=existing.title}}
      .task{await loadReferences()}
      .toolbar { Button("저장"){Task{await save()}}.accessibilityLabel("선택 묶음 저장") } } }
    private func loadReferences() async {
        do { vendors=try await model.referencePage(kind:.vendor).items;products=try await model.referencePage(kind:.product).items;slots=try await model.referencePage(kind:.eligibleSlot).items;loadError=nil }
        catch is CancellationError{return}
        catch let error as URLError where error.code == .cancelled{return}
        catch{loadError=pplVisibleError(error)}
    }
    private func save() async {
        var errors:[PplFieldError]=[]
        guard let s=pplTimestamp(start,path:"/body/target_window_start",errors:&errors),let e=pplTimestamp(end,path:"/body/target_window_end",errors:&errors) else{formErrors=errors;return}
        let deadlineValue=pplOptionalTimestamp(deadline,path:"/body/decision_deadline",errors:&errors)
        let budgetValue=pplMoney(budget,path:"/body/choice_set_budget_amount",errors:&errors),downsideValue=pplMoney(downside,path:"/body/downside_limit_amount",errors:&errors)
        guard let objective else{formErrors=errors+[.init(path:"/body/objective",messageKo:"목표를 선택해 주세요.")];return}
        guard let experimental else{formErrors=errors+[.init(path:"/body/experimental_allowed",messageKo:"시험 허용 여부를 선택해 주세요.")];return}
        var builtTargets:[PplChoiceTargetBody]=[]
        for (index,target) in targets.enumerated() {
            guard let mode=target.mode else{errors.append(.init(path:"/body/targets/\(index)/mode",messageKo:"대상 방식을 선택해 주세요."));continue}
            guard let primary=target.primary else{errors.append(.init(path:"/body/targets/\(index)/primary_target",messageKo:"주 대상 여부를 선택해 주세요."));continue}
            let weight=pplDecimal(target.weight,path:"/body/targets/\(index)/weight",errors:&errors)
            var slotID:PplInt64ID?,windowLabel:String?
            switch mode { case .slot:guard let slot=target.slot else{errors.append(.init(path:"/body/targets/\(index)/slot_id",messageKo:"방송 슬롯을 선택해 주세요."));continue};slotID=slot.id
            case .window:guard !target.windowLabel.isEmpty else{errors.append(.init(path:"/body/targets/\(index)/window_label",messageKo:"기간 라벨을 입력해 주세요."));continue};windowLabel=target.windowLabel }
            builtTargets.append(.init(clientRef:target.clientRef,slotID:slotID,windowLabel:windowLabel,weight:weight,primaryTarget:primary,commissionModelAssumption:mode == .window ? pplOptionalText(target.commissionModel):nil,sourceRef:pplOptionalText(target.source),confirmationReason:target.reason))
        }
        guard errors.isEmpty else{formErrors=errors;return}
        if let existing {
            guard let reopen else{formErrors=[.init(path:"/body/reopen",messageKo:"다시 열기 여부를 선택해 주세요.")];return}
            let body=PplReviseChoiceSetBody(choiceSetID:existing.choiceSetID,choiceSetRevisionID:existing.choiceSetRevisionID,title:title,objective:objective,targetWindowStart:s,targetWindowEnd:e,decisionDeadline:deadlineValue,choiceSetBudgetAmount:budgetValue,downsideLimitAmount:downsideValue,experimentalAllowed:experimental,targetAudienceDescription:pplOptionalText(audience),sourceRef:pplOptionalText(source),confirmationReason:reason,targets:builtTargets,reopen:reopen,revisionReason:revisionReason)
            await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:existing.choiceSetRevisionID,body:body),errors:PplDraftValidation.choice(body))
        } else {
            guard let vendor,let product else{formErrors=[.init(path:"/body",messageKo:"공급자와 상품을 선택해 주세요.")];return}
            let body=PplCreateChoiceSetBody(choiceSetKey:key,vendorID:vendor.id,productID:product.id,title:title,objective:objective,targetWindowStart:s,targetWindowEnd:e,decisionDeadline:deadlineValue,choiceSetBudgetAmount:budgetValue,downsideLimitAmount:downsideValue,experimentalAllowed:experimental,targetAudienceDescription:pplOptionalText(audience),sourceRef:pplOptionalText(source),confirmationReason:reason,targets:builtTargets)
            await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:nil,body:body),errors:PplDraftValidation.choice(body))
        }
        formErrors=model.validationErrors;if case .applied=model.commandState{dismiss()}
    }
}

struct PplChoiceDetailView:View {
    @Bindable var model:PplDecisionModel
    let card:PplChoiceSetCard
    @State private var showOffer=false
    @State private var reviseChoice=false
    @State private var showScenario:PplOfferRevisionResult?
    var body:some View { List {
        Section("현재 개정"){LabeledContent("선택 묶음 ID",value:String(card.choiceSetID.rawValue));LabeledContent("개정 ID",value:String(card.choiceSetRevisionID.rawValue));LabeledContent("상태",value:card.lifecycleStatus.rawValue)}
        if model.canMutate { Section("소유자 입력"){Button("선택 묶음 개정"){reviseChoice=true};Button("새 제안 입력"){showOffer=true}.disabled(card.optionCount>=50);if case .offer(let offer)=model.lastAppliedResult { Button("방금 제안 시나리오 입력"){showScenario=offer} };Button("평가 봉인"){Task{let body=PplSealEvaluationBody(choiceSetID:card.choiceSetID,choiceSetRevisionID:card.choiceSetRevisionID);await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:card.choiceSetRevisionID,body:body))}}.accessibilityLabel("서버 계산 결과 봉인") } }
        if let batch=card.latestBatchID { Section("계산 결과"){NavigationLink("비교 보기"){PplComparisonView(model:model,card:card,batchID:batch)};Button("근거 보기"){Task{await model.loadEvidence(batchID:batch,section:.ledger)}}} }
        Section("개정 이력"){Button("이력 불러오기"){Task{await model.loadHistory(entity:.choiceSet,id:card.choiceSetID)}};PplHistoryStateView(state:model.history)}
    }.navigationTitle(card.title).sheet(isPresented:$reviseChoice){PplChoiceSetForm(model:model,existing:card)}.sheet(isPresented:$showOffer){PplOfferForm(model:model,card:card,existing:nil)}.sheet(item:$showScenario){PplScenarioForm(model:model,card:card,offer:$0)} }
}

extension PplOfferRevisionResult: Identifiable { var id:PplInt64ID { offerRevisionID } }

struct PplOfferForm:View {
    @Environment(\.dismiss) private var dismiss
    let model:PplDecisionModel;let card:PplChoiceSetCard;let existing:PplOfferEvaluation?
    @State private var channels:[PplReferenceItem]=[]
    @State private var programsByChannel:[PplInt64ID:[PplReferenceItem]]=[:]
    @State private var key=""
    @State private var quoteExpiry=""
    @State private var sourceAmount=""
    @State private var baseAmount=""
    @State private var vatAmount=""
    @State private var nonrecoverableVAT=""
    @State private var agencyFee=""
    @State private var productionCost=""
    @State private var otherCost=""
    @State private var documentSHA=""
    @State private var source=""
    @State private var reason=""
    @State private var vatBasis:PplVATBasis?
    @State private var offerState:PplOfferState?
    @State private var deliverables:[PplDeliverableDraft]=[.init()]
    @State private var constraints:[PplConstraintDraft]=PplDraftValidation.fixedConstraints.sorted().map{.init(code:$0)}
    @State private var referenceError:PplDisplayError?
    @State private var formErrors:[PplFieldError]=[]
    var body:some View { NavigationStack { Form {
        PplFormErrors(errors:formErrors);PplReferenceError(error:referenceError)
        Section("견적") {
            TextField("제안 키",text:$key);TextField("견적 만료일 YYYY-MM-DD",text:$quoteExpiry)
            TextField("원문 견적 원",text:$sourceAmount).keyboardType(.numberPad);TextField("공급가액 원",text:$baseAmount).keyboardType(.numberPad)
            Picker("부가세 기준",selection:$vatBasis){Text("선택").tag(Optional<PplVATBasis>.none);ForEach(PplVATBasis.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
            TextField("견적 부가세 원",text:$vatAmount).keyboardType(.numberPad);TextField("불공제 부가세 원",text:$nonrecoverableVAT).keyboardType(.numberPad)
            TextField("대행 수수료 원",text:$agencyFee).keyboardType(.numberPad);TextField("제작비 원",text:$productionCost).keyboardType(.numberPad);TextField("그 밖의 비용 원",text:$otherCost).keyboardType(.numberPad)
            Picker("제안 상태",selection:$offerState){Text("선택").tag(Optional<PplOfferState>.none);ForEach(PplOfferState.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
            TextField("원문 문서 SHA-256",text:$documentSHA).textInputAutocapitalization(.never)
        }
        Section("제공 항목") {
            ForEach($deliverables){$draft in
                let programs=draft.channel.flatMap{programsByChannel[$0.id]} ?? []
                VStack(alignment:.leading){
                    TextField("제공 항목 참조 키",text:$draft.clientRef)
                    Picker("채널",selection:$draft.channel){Text("선택").tag(Optional<PplReferenceItem>.none);ForEach(channels){Text($0.labelKo).tag(Optional($0))}}
                    Picker("프로그램 확인 방식",selection:$draft.programMode){Text("선택").tag(Optional<PplProgramMode>.none);Text("등록 프로그램").tag(Optional(PplProgramMode.canonical));Text("원문 유지").tag(Optional(PplProgramMode.keepRaw))}
                    if draft.programMode == .canonical { Picker("등록 프로그램",selection:$draft.program){Text("선택").tag(Optional<PplReferenceItem>.none);ForEach(programs){Text($0.labelKo).tag(Optional($0))}} }
                    if draft.programMode == .keepRaw { TextField("원문 프로그램명",text:$draft.rawTitle);TextField("원문 유지 사유",text:$draft.rawReason) }
                    TextField("제공 시작 UTC",text:$draft.start);TextField("제공 종료 UTC",text:$draft.end)
                    Picker("배치 방식",selection:$draft.placement){Text("선택").tag(Optional<PplPlacementMode>.none);ForEach(PplPlacementMode.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
                    Picker("통합 수준",selection:$draft.integration){Text("선택").tag(Optional<PplIntegrationLevel>.none);ForEach(PplIntegrationLevel.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
                    TextField("노출 시간(초)",text:$draft.duration).keyboardType(.numberPad);TextField("노출 횟수",text:$draft.exposure).keyboardType(.numberPad)
                    PplOptionalBoolPicker(title:"출연자 상품 사용",selection:$draft.productUsed);PplOptionalBoolPicker(title:"브랜드명 발화",selection:$draft.brandSpoken);PplOptionalBoolPicker(title:"클로즈업 보장",selection:$draft.closeUp)
                    TextField("카테고리 독점",text:$draft.exclusivity)
                    PplOptionalBoolPicker(title:"재방송 포함",selection:$draft.replay);PplOptionalBoolPicker(title:"OTT 포함",selection:$draft.ott);PplOptionalBoolPicker(title:"온라인 클립 포함",selection:$draft.onlineClip)
                    TextField("클립 사용권",text:$draft.clipRights);TextField("미이행 보상",text:$draft.makeGood);TextField("취소 조건",text:$draft.cancellation);TextField("보장 문구",text:$draft.guarantee);TextField("메모",text:$draft.notes)
                    if deliverables.count>1 { Button("이 제공 항목 삭제",role:.destructive){deliverables.removeAll{$0.id==draft.id}} }
                }.onChange(of:draft.channel?.id){_,channelID in draft.program=nil;if let channelID{Task{await loadPrograms(channelID)}}}
            }
            Button("제공 항목 추가"){if deliverables.count<20{deliverables.append(.init())}}
        }
        Section("제약 사실 — 소유자가 각 항목을 확인") {
            ForEach($constraints){$fact in
                VStack(alignment:.leading){
                    Text(fact.code).font(.headline)
                    Picker("판정",selection:$fact.value){Text("선택").tag(Optional<PplConstraintValue>.none);ForEach(PplConstraintValue.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
                    Picker("범위",selection:$fact.scope){Text("선택").tag(Optional<PplConstraintScope>.none);ForEach(PplConstraintScope.allCases,id:\.self){Text($0.rawValue).tag(Optional($0))}}
                    if fact.scope == .target { TextField("대상 ID",text:$fact.targetID).keyboardType(.numberPad) }
                    if fact.scope == .deliverable { TextField("제공 항목 참조 키",text:$fact.deliverableRef) }
                    TextField("제약 근거 참조",text:$fact.source);TextField("제약 확인 사유",text:$fact.reason)
                }
            }
        }
        TextField("근거 참조",text:$source);TextField("제안 입력·개정 사유",text:$reason,axis:.vertical)
    }.navigationTitle(existing == nil ? "새 제안 입력":"제안 개정")
      .onAppear{if let existing,key.isEmpty{key=existing.optionKey}}
      .task{await loadChannels()}
      .toolbar { Button("저장"){Task{await save()}}.accessibilityLabel("제안 저장") } } }
    private func loadChannels() async {
        do{channels=try await model.referencePage(kind:.channel).items;referenceError=nil}
        catch is CancellationError{return}
        catch let error as URLError where error.code == .cancelled{return}
        catch{referenceError=pplVisibleError(error)}
    }
    private func loadPrograms(_ channelID:PplInt64ID) async {
        do{programsByChannel[channelID]=try await model.referencePage(kind:.tvShow,channelID:channelID).items;referenceError=nil}
        catch is CancellationError{return}
        catch let error as URLError where error.code == .cancelled{return}
        catch{referenceError=pplVisibleError(error)}
    }
    private func save() async {
        var errors:[PplFieldError]=[]
        let expiry=pplDate(quoteExpiry,path:"/body/quote_expiry",errors:&errors)
        let sourceValue=pplMoney(sourceAmount,path:"/body/source_quoted_amount",errors:&errors),baseValue=pplMoney(baseAmount,path:"/body/quoted_base_amount",errors:&errors),vatValue=pplMoney(vatAmount,path:"/body/quoted_vat_amount",errors:&errors),nonrecoverableValue=pplMoney(nonrecoverableVAT,path:"/body/nonrecoverable_vat_amount",errors:&errors),agencyValue=pplMoney(agencyFee,path:"/body/agency_fee",errors:&errors),productionValue=pplMoney(productionCost,path:"/body/production_cost",errors:&errors),otherValue=pplMoney(otherCost,path:"/body/other_cost",errors:&errors)
        let sha=pplSHA(documentSHA,path:"/body/source_document_sha256",errors:&errors)
        guard let vatBasis else{formErrors=errors+[.init(path:"/body/quote_vat_basis",messageKo:"부가세 기준을 선택해 주세요.")];return}
        guard let offerState else{formErrors=errors+[.init(path:"/body/state",messageKo:"제안 상태를 선택해 주세요.")];return}
        var builtDeliverables:[PplDeliverableBody]=[]
        for (index,draft) in deliverables.enumerated() {
            guard let channel=draft.channel else{errors.append(.init(path:"/body/deliverables/\(index)/channel_id",messageKo:"채널을 선택해 주세요."));continue}
            guard let mode=draft.programMode else{errors.append(.init(path:"/body/deliverables/\(index)/program/mode",messageKo:"프로그램 확인 방식을 선택해 주세요."));continue}
            let program:PplProgramResolutionBody
            switch mode { case .canonical:guard let selected=draft.program else{errors.append(.init(path:"/body/deliverables/\(index)/program/program_id",messageKo:"등록 프로그램을 선택해 주세요."));continue};program = .init(mode:mode,programID:selected.id,rawTitle:nil,reason:nil)
            case .keepRaw:guard !draft.rawTitle.isEmpty,!draft.rawReason.isEmpty else{errors.append(.init(path:"/body/deliverables/\(index)/program",messageKo:"원문 제목과 유지 사유를 입력해 주세요."));continue};program = .init(mode:mode,programID:nil,rawTitle:draft.rawTitle,reason:draft.rawReason) }
            guard let start=pplTimestamp(draft.start,path:"/body/deliverables/\(index)/proposed_air_start",errors:&errors),let end=pplTimestamp(draft.end,path:"/body/deliverables/\(index)/proposed_air_end",errors:&errors) else{continue}
            guard let placement=draft.placement else{errors.append(.init(path:"/body/deliverables/\(index)/placement_mode",messageKo:"배치 방식을 선택해 주세요."));continue}
            guard let integration=draft.integration else{errors.append(.init(path:"/body/deliverables/\(index)/integration_level",messageKo:"통합 수준을 선택해 주세요."));continue}
            builtDeliverables.append(.init(clientRef:draft.clientRef,channelID:channel.id,program:program,proposedAirStart:start,proposedAirEnd:end,placementMode:placement,integrationLevel:integration,durationSeconds:pplPositiveInt(draft.duration,path:"/body/deliverables/\(index)/duration_seconds",errors:&errors),exposureCount:pplPositiveInt(draft.exposure,path:"/body/deliverables/\(index)/exposure_count",errors:&errors),productUsedByCast:draft.productUsed,brandNameSpoken:draft.brandSpoken,closeUpGuaranteed:draft.closeUp,categoryExclusivity:pplOptionalText(draft.exclusivity),replayIncluded:draft.replay,ottIncluded:draft.ott,onlineClipIncluded:draft.onlineClip,clipUsageRights:pplOptionalText(draft.clipRights),makeGoodTerms:pplOptionalText(draft.makeGood),cancellationTerms:pplOptionalText(draft.cancellation),guaranteeText:pplOptionalText(draft.guarantee),notes:pplOptionalText(draft.notes)))
        }
        var builtFacts:[PplConstraintBody]=[]
        for (index,fact) in constraints.enumerated() {
            guard let value=fact.value,let scope=fact.scope else{errors.append(.init(path:"/body/constraint_facts/\(index)",messageKo:"판정과 범위를 직접 선택해 주세요."));continue}
            var targetID:PplInt64ID?,deliverableRef:String?
            switch scope { case .offer:break;case .target:targetID=pplID(fact.targetID,path:"/body/constraint_facts/\(index)/target_id",errors:&errors);case .deliverable:if fact.deliverableRef.isEmpty{errors.append(.init(path:"/body/constraint_facts/\(index)/deliverable_client_ref",messageKo:"제공 항목 참조 키를 입력해 주세요."))}else{deliverableRef=fact.deliverableRef} }
            if fact.reason.isEmpty{errors.append(.init(path:"/body/constraint_facts/\(index)/confirmation_reason",messageKo:"제약 확인 사유를 입력해 주세요."))}
            builtFacts.append(.init(constraintCode:fact.code,value:value,scopeType:scope,targetID:targetID,deliverableClientRef:deliverableRef,sourceRef:pplOptionalText(fact.source),confirmationReason:fact.reason))
        }
        guard errors.isEmpty else{formErrors=errors;return}
        let body=PplOfferRevisionBody(mode:existing == nil ? .create:.revise,choiceSetID:card.choiceSetID,optionID:existing?.optionID,offerRevisionID:existing?.offerRevisionID,optionKey:key,quoteExpiry:expiry,sourceQuotedAmount:sourceValue,quotedBaseAmount:baseValue,quoteVATBasis:vatBasis,quotedVATAmount:vatValue,nonrecoverableVATAmount:nonrecoverableValue,agencyFee:agencyValue,productionCost:productionValue,otherCost:otherValue,currency:"KRW",state:offerState,sourceDocumentSHA256:sha,sourceRef:pplOptionalText(source),revisionReason:reason,deliverables:builtDeliverables,constraintFacts:builtFacts)
        await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:existing?.offerRevisionID,body:body),errors:PplDraftValidation.offer(body,existingOptionCount:card.optionCount))
        formErrors=model.validationErrors;if case .applied=model.commandState{dismiss()}
    }
}

private struct PplScenarioInputDraft {
    var downside=""
    var base=""
    var upside=""
}

struct PplScenarioForm:View {
    @Environment(\.dismiss) private var dismiss
    let model:PplDecisionModel;let card:PplChoiceSetCard;let offer:PplOfferRevisionResult
    @State private var requirements:PplScenarioRequirementsPage?
    @State private var scenarioInputs:[String:PplScenarioInputDraft]=[:]
    @State private var rationale=""
    @State private var source=""
    @State private var loadError:PplDisplayError?
    @State private var formErrors:[PplFieldError]=[]
    var body:some View {
        NavigationStack {
            Form {
                PplFormErrors(errors:formErrors)
                if let requirements {
                    Text("계산식 \(requirements.formulaLabel ?? "-")")
                    Text("시나리오 입력은 소수 \(requirements.scenarioInputScale ?? 0)자리까지")
                    ForEach(Array(requirements.items.enumerated()),id:\.offset){index,row in
                        VStack(alignment:.leading){
                            Text("규칙 \(row.ruleID.rawValue) · \(row.metricCode) · \(row.unitCode)")
                            if row.inputAllowed {
                                Text("입력 가능").foregroundStyle(.primary)
                            } else {
                                Text("입력 불가").foregroundStyle(.red)
                            }
                            TextField("하방",text:inputBinding("baseline_\(index)",\.downside))
                            TextField("기준",text:inputBinding("baseline_\(index)",\.base))
                            TextField("상방",text:inputBinding("baseline_\(index)",\.upside))
                        }
                    }
                    TextField("불확실성 사유",text:$rationale)
                    TextField("근거 참조",text:$source)
                } else if let loadError { ContentUnavailableView(loadError.messageKo,systemImage:"exclamationmark.triangle",description:Text(loadError.code)) }
                else { ProgressView("서버 요구사항 확인 중") }
            }
            .task{await loadRequirements()}
            .toolbar{
                Button("확인 저장"){
                    Task{await save()}
                }.accessibilityLabel("시나리오 명시 확인 저장")
            }
        }
    }
    private func loadRequirements() async {
        do{requirements=try await model.requirements(choiceRevisionID:card.choiceSetRevisionID,offerRevisionID:offer.offerRevisionID);loadError=nil}
        catch is CancellationError{return}
        catch let error as URLError where error.code == .cancelled{return}
        catch{loadError=pplVisibleError(error)}
    }
    private func inputBinding(
        _ ref:String,_ keyPath:WritableKeyPath<PplScenarioInputDraft,String>
    )->Binding<String>{
        Binding(get:{scenarioInputs[ref]?[keyPath:keyPath] ?? ""},set:{value in
            var draft=scenarioInputs[ref] ?? PplScenarioInputDraft()
            draft[keyPath:keyPath]=value
            scenarioInputs[ref]=draft
        })
    }
    private func save() async {
        var errors:[PplFieldError]=[]
        guard let requirements,let formula=requirements.formulaVersionID,let mode=requirements.scenarioMode,let method=requirements.counterfactualMethod,requirements.scenarioInputScale != nil,!requirements.items.isEmpty else{formErrors=[.init(path:"/body",messageKo:"활성 계산 요구사항을 다시 불러와 주세요.")];return}
        if rationale.isEmpty{errors.append(.init(path:"/body/uncertainty_rationale",messageKo:"불확실성 사유를 입력해 주세요."))}
        if source.isEmpty{errors.append(.init(path:"/body/baselines/source_ref",messageKo:"기준선 근거 참조를 입력해 주세요."))}
        var baselines:[PplScenarioBaselineBody]=[]
        var values:[PplScenarioValueBody]=[]
        for (index,row) in requirements.items.enumerated(){
            let ref="baseline_\(index)"
            guard row.inputAllowed else{errors.append(.init(path:"/body/baselines/\(index)",messageKo:"입력이 차단된 요구사항을 먼저 해결해 주세요."));continue}
            let draft=scenarioInputs[ref] ?? PplScenarioInputDraft()
            guard let d=pplDecimal(draft.downside,path:"/body/values/\(ref)/downside",errors:&errors),let b=pplDecimal(draft.base,path:"/body/values/\(ref)/base",errors:&errors),let u=pplDecimal(draft.upside,path:"/body/values/\(ref)/upside",errors:&errors) else{continue}
            baselines.append(.init(clientRef:ref,targetID:mode == .targetLines ? row.targetID:nil,formulaRuleID:mode == .targetLines ? row.ruleID:nil,counterfactualMethod:method,metricCode:row.metricCode,unitCode:row.unitCode,sourceRef:source,assumptionRationale:rationale))
            values += [.init(baselineClientRef:ref,scenario:.downside,value:d),.init(baselineClientRef:ref,scenario:.base,value:b),.init(baselineClientRef:ref,scenario:.upside,value:u)]
        }
        let body=PplManualScenariosBody(choiceSetRevisionID:card.choiceSetRevisionID,offerRevisionID:offer.offerRevisionID,formulaVersionID:formula,scenarioMode:mode,uncertaintyRationale:rationale,baselines:baselines,values:values,confirmationReason:rationale)
        errors += PplDraftValidation.scenarios(body,requirements:requirements);formErrors=errors
        guard errors.isEmpty else{return}
        await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:offer.offerRevisionID,body:body),errors:errors)
        if case .applied=model.commandState{dismiss()}
    }
}

struct PplComparisonView:View {
    @Bindable var model:PplDecisionModel
    let card:PplChoiceSetCard
    let batchID:PplInt64ID
    @State private var reason=""
    @State private var revising:PplOfferEvaluation?
    var body:some View {
        Group {
            switch model.comparison {
            case .idle,.loading:
                ProgressView("계산 결과 불러오는 중")
            case .loaded(let value):
                List {
                    Section("봉인 정보") {
                        LabeledContent("계산식 버전",value:String(value.formulaVersionID.rawValue))
                        LabeledContent("위험 정책",value:String(value.riskPolicyID.rawValue))
                        LabeledContent("활성화",value:String(value.policyActivationID.rawValue))
                        LabeledContent("기준 시각",value:value.decisionCutoffAt.rawValue)
                        Text(value.snapshotSHA256.rawValue).font(.caption.monospaced()).textSelection(.enabled)
                        if let booking=value.ownerDecision?.booking { Text("예약 승인됨 · \(booking.bookingMode.rawValue)") }
                        if value.stale { Text("최신 제안이 바뀌어 소유자 결정을 보낼 수 없습니다.").foregroundStyle(.red) }
                    }
                    ForEach(value.items,id:\.offerEvaluationID) { item in
                        Section(item.optionKey) {
                            LabeledContent("견적",value:PplDecisionPresentation.quote(item))
                            LabeledContent("총비용",value:PplExactKRW.string(item.allInCost))
                            LabeledContent("하방/기준/상방 이익",value:[item.downsideProfit,item.baseProfit,item.upsideProfit].map(PplExactKRW.string).joined(separator:" / "))
                            LabeledContent("손익분기 필요 기여",value:PplExactKRW.string(item.requiredContributionToBreakEven))
                            LabeledContent("계산 상한",value:PplExactKRW.string(item.scenarioBasedQuoteCeiling))
                            Text(PplDecisionPresentation.ceiling(item))
                            LabeledContent("서버 계산 결과",value:PplDecisionPresentation.action(item))
                            ForEach(item.reasonCodes,id:\.self){Text("사유: \($0.rawValue)")}
                            ForEach(item.missingFields,id:\.self){Text("필요: \($0.code.rawValue) · \($0.path)")}
                            if model.canMutate {
                                Button("제안 개정 후 시나리오 재확인"){revising=item}
                                TextField("소유자 결정 사유",text:$reason).accessibilityLabel("소유자 결정 사유")
                                ForEach(PplDecisionPresentation.ownerActions,id:\.self) { action in
                                    Button(PplDecisionPresentation.ownerAction(action)) {
                                        Task {
                                            guard !value.stale else{return}
                                            let body=PplOwnerDecisionBody(evaluationBatchID:value.evaluationBatchID,offerEvaluationID:item.offerEvaluationID,offerRevisionID:item.offerRevisionID,ownerAction:action,reason:reason)
                                            await model.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:value.evaluationBatchID,body:body))
                                        }
                                    }
                                    .disabled(value.stale||reason.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty)
                                    .accessibilityLabel("소유자 결정 \(PplDecisionPresentation.ownerAction(action))")
                                }
                            }
                        }
                    }
                    Section("근거") {
                        Button("근거 불러오기"){Task{await model.loadEvidence(batchID:batchID,section:.ledger)}}
                        PplEvidenceStateView(state:model.evidence)
                    }
                }
            case .empty:
                ContentUnavailableView("결과 없음",systemImage:"tray")
            case .failure(let error,_):
                ContentUnavailableView(error.messageKo,systemImage:"exclamationmark.triangle")
            }
        }
        .navigationTitle("계산 결과와 소유자 결정")
        .task{await model.loadComparison(batchID:batchID)}
        .sheet(item:$revising){PplOfferForm(model:model,card:card,existing:$0)}
    }
}

extension PplOfferEvaluation: Identifiable { var id:PplInt64ID { offerEvaluationID } }
private extension View { @ViewBuilder var caseFailureView:some View { self } }
struct PplHistoryStateView:View { let state:PplLoadState<PplRevisionHistoryPage>;var body:some View { switch state {case .loaded(let page):ForEach(page.items,id:\.id){Text("개정 \($0.revisionNo.map(String.init) ?? "-") · \($0.state)")};case .failure(let error,_):Text(error.messageKo);case .loading:ProgressView();default:EmptyView()} } }
struct PplEvidenceStateView:View { let state:PplLoadState<PplEvidencePage>;var body:some View { switch state {case .loaded(let page):ForEach(page.items,id:\.id){item in VStack(alignment:.leading){Text(item.kind.rawValue);Text(item.sourceRef ?? item.valueText ?? "근거 값 없음").font(.caption)}};case .failure(let error,_):Text(error.messageKo);case .loading:ProgressView();case .empty:Text("근거 없음");default:EmptyView()} } }
```

The `caseFailureView` identity helper only lets the compressed `switch` remain a
single expression; it does not change state. Before implementation, SwiftFormat
may expand lines but must not change behavior. `PplComparisonView` contains no
probability/confidence/quantile label, and only a returned non-null
`ownerDecision.booking` may later be labeled `예약 승인됨` after refresh.

- [ ] Modify `EvidenceLedgerApp.swift` with this exact `ContentTabs` replacement;
  leave the surrounding `EvidenceLedgerApp` auth stream byte-for-byte intact:

```swift
struct ContentTabs: View {
    @State private var pplModel:PplDecisionModel
    init() { let api=PplDecisionAPI();_pplModel=State(initialValue:PplDecisionModel(api:api)) }
    var body: some View {
        TabView {
            BroadcastListView().tabItem { Label("방송", systemImage:"tv") }
            PplMonthlyView().tabItem { Label("PPL", systemImage:"wonsign.circle") }
            if pplModel.showsDecisionTab { PplDecisionRootView(model:pplModel).tabItem { Label("PPL 판단",systemImage:"checklist") } }
        }
        .task { await pplModel.refreshCapabilities() }
    }
}
```

No view contains provider, market, comparable, placement, allocation, purchase
execution, local policy selection, or autonomous recommendation code.

## Step 6: Exact tests

Create `PplDecisionModelTests.swift` with this complete actor-backed suite. It
pins all 15 accepted role/format/status capability tuples plus four invalid
privilege/active-ID drift cases, both cancellation representations, stale
generation discard, empty/failure/previous-content states, and viewer zero-send:

```swift
import XCTest
@testable import EvidenceLedger

private enum ModelTestError:Error { case unexpected }
private enum CapabilityStep:Sendable {
    case value(PplDecisionCapabilities), cancellation, urlCancellation
}

private actor ModelAPI:PplDecisionFetching,PplPendingCommandResubmitting {
    private var capabilitySteps:[CapabilityStep]
    private var cardWaiters:[CheckedContinuation<PplReadEnvelope<PplChoiceSetCardPage>,Error>]=[]
    private(set)var mutationCount=0
    init(_ capabilitySteps:[CapabilityStep]){self.capabilitySteps=capabilitySteps}
    func capabilities() async throws->PplReadEnvelope<PplDecisionCapabilities>{
        guard !capabilitySteps.isEmpty else{throw ModelTestError.unexpected}
        switch capabilitySteps.removeFirst(){
        case .value(let value):return .init(schemaVersion:1,data:value,warnings:[])
        case .cancellation:throw CancellationError()
        case .urlCancellation:throw URLError(.cancelled)
        }
    }
    func choiceSetCards(_ request:PplChoiceSetCardsRequest) async throws->PplReadEnvelope<PplChoiceSetCardPage>{
        try await withCheckedThrowingContinuation{cardWaiters.append($0)}
    }
    func pendingCardCount()->Int{cardWaiters.count}
    func finishCard(_ index:Int,page:PplChoiceSetCardPage){cardWaiters[index].resume(returning:.init(schemaVersion:1,data:page,warnings:[]))}
    func failCard(_ index:Int){cardWaiters[index].resume(throwing:ModelTestError.unexpected)}
    func resubmitPersisted(_ pending:PplPendingCommand) async throws->PplAppliedOutcome{mutationCount += 1;throw ModelTestError.unexpected}
    func commandResult(_ request:PplCommandResultRequest) async throws->PplReadEnvelope<PplCommandResult>{throw ModelTestError.unexpected}
    func referenceData(_ request:PplReferenceRequest) async throws->PplReadEnvelope<PplReferencePage>{throw ModelTestError.unexpected}
    func scenarioRequirements(_ request:PplScenarioRequirementsRequest) async throws->PplReadEnvelope<PplScenarioRequirementsPage>{throw ModelTestError.unexpected}
    func comparison(_ request:PplComparisonRequest) async throws->PplReadEnvelope<PplComparison>{throw ModelTestError.unexpected}
    func evidence(_ request:PplEvidenceRequest) async throws->PplReadEnvelope<PplEvidencePage>{throw ModelTestError.unexpected}
    func revisionHistory(_ request:PplRevisionHistoryRequest) async throws->PplReadEnvelope<PplRevisionHistoryPage>{throw ModelTestError.unexpected}
}

@MainActor final class PplDecisionModelTests:XCTestCase {
    private func id(_ value:Int64)throws->PplInt64ID{try PplInt64ID(value)}
    private func journal()throws->PplPendingCommandJournal{
        let url=FileManager.default.temporaryDirectory.appending(path:"PplDecisionModelTests-\(UUID().uuidString)/pending.json")
        return PplPendingCommandJournal(fileURL:url)
    }
    private func capability(member:PplMemberState,status:PplFeatureStatus,format:PplInitialFormatStatus,read:Bool,mutate:Bool,approve:Bool,active:Bool)throws->PplDecisionCapabilities{
        .init(contractVersion:"ppl-offer-api-v1",featureStatus:status,memberState:member,canRead:read,canMutate:mutate,canApprovePolicy:approve,activeFormulaVersionID:active ? try id(11):nil,activeRiskPolicyID:active ? try id(12):nil,activePolicyActivationID:active ? try id(13):nil,initialFormatStatus:format)
    }
    private func model(_ api:ModelAPI)throws->PplDecisionModel{PplDecisionModel(fetcher:api,resubmitter:api,journal:try journal())}
    private func stamp()throws->PplTimestamp{try PplTimestamp("2026-01-01T00:00:00Z")}
    private func card(_ key:String,id value:Int64)throws->PplChoiceSetCard{
        .init(choiceSetID:try id(value),choiceSetRevisionID:try id(value+100),choiceSetKey:key,title:"합성 \(key)",vendorID:try id(201),vendorRevisionID:try id(202),vendorNameKo:"합성 공급자",productID:try id(301),productNameKo:"합성 상품",objective:.directSales,lifecycleStatus:.opened,optionCount:0,latestBatchID:nil,latestManualPolicyAction:nil,latestOwnerAction:nil,decisionDeadline:nil,createdAt:try stamp())
    }
    private func page(_ cards:[PplChoiceSetCard])throws->PplChoiceSetCardPage{.init(snapshotAt:try stamp(),items:cards,nextCursor:nil)}

    func testNonmemberAndRevokedAcceptEveryGlobalFormatWithClosedCapabilities() async throws {
        let rows:[(PplMemberState,PplFeatureStatus,PplInitialFormatStatus,PplFeatureState)]=[
            (.nonmember,.infrastructureOnly,.ownerRulingRequired,.nonmember),
            (.nonmember,.policyInactive,.manualOnly,.nonmember),
            (.nonmember,.policyInactive,.manualCSVXLSX,.nonmember),
            (.revoked,.infrastructureOnly,.ownerRulingRequired,.revoked),
            (.revoked,.policyInactive,.manualOnly,.revoked),
            (.revoked,.policyInactive,.manualCSVXLSX,.revoked),
        ]
        for (member,status,format,state) in rows {
            let value=try capability(member:member,status:status,format:format,read:false,mutate:false,approve:false,active:false)
            let api=ModelAPI([.value(value)]),subject=try model(api)
            await subject.refreshCapabilities()
            XCTAssertEqual(subject.featureState,state)
            XCTAssertEqual(subject.capabilities,value)
            XCTAssertFalse(subject.showsDecisionTab)
            XCTAssertFalse(subject.canMutate)
        }
    }

    func testViewerAndOwnerCapabilityTuplesMapExactly() async throws {
        let rows:[(PplDecisionCapabilities,PplFeatureState,Bool)]=[
            (try capability(member:.viewer,status:.policyInactive,format:.ownerRulingRequired,read:true,mutate:false,approve:false,active:false),.viewer,false),
            (try capability(member:.viewer,status:.policyInactive,format:.manualOnly,read:true,mutate:false,approve:false,active:false),.viewer,false),
            (try capability(member:.viewer,status:.active,format:.manualCSVXLSX,read:true,mutate:false,approve:false,active:true),.viewer,false),
            (try capability(member:.owner,status:.policyInactive,format:.ownerRulingRequired,read:true,mutate:true,approve:true,active:false),.ownerFormatPending,false),
            (try capability(member:.owner,status:.policyInactive,format:.manualOnly,read:true,mutate:true,approve:true,active:false),.ownerPolicyInactive,false),
            (try capability(member:.owner,status:.policyInactive,format:.manualCSVXLSX,read:true,mutate:true,approve:true,active:false),.ownerPolicyInactive,false),
            (try capability(member:.owner,status:.active,format:.ownerRulingRequired,read:true,mutate:true,approve:true,active:true),.ownerFormatPending,false),
            (try capability(member:.owner,status:.active,format:.manualOnly,read:true,mutate:true,approve:true,active:true),.ownerActive,true),
            (try capability(member:.owner,status:.active,format:.manualCSVXLSX,read:true,mutate:true,approve:true,active:true),.ownerActive,true),
        ]
        for (value,state,mutates) in rows {
            let api=ModelAPI([.value(value)]),subject=try model(api)
            await subject.refreshCapabilities()
            XCTAssertEqual(subject.featureState,state)
            XCTAssertEqual(subject.capabilities,value)
            XCTAssertTrue(subject.showsDecisionTab)
            XCTAssertEqual(subject.canMutate,mutates)
        }
    }

    func testCapabilityRoleInvariantsRejectPrivilegeOrActiveIDDrift() async throws {
        let rows:[PplDecisionCapabilities]=[
            try capability(member:.nonmember,status:.policyInactive,format:.manualOnly,read:true,mutate:false,approve:false,active:false),
            try capability(member:.revoked,status:.active,format:.manualCSVXLSX,read:false,mutate:false,approve:false,active:true),
            try capability(member:.viewer,status:.policyInactive,format:.manualOnly,read:true,mutate:true,approve:false,active:false),
            try capability(member:.owner,status:.policyInactive,format:.manualOnly,read:true,mutate:true,approve:false,active:false),
        ]
        for value in rows {
            let api=ModelAPI([.value(value)]),subject=try model(api)
            await subject.refreshCapabilities()
            XCTAssertEqual(subject.featureState,.contractFailure)
            XCTAssertNil(subject.capabilities)
        }
    }

    func testBothCancellationKindsPreserveAcceptedCapabilityState() async throws {
        let value=try capability(member:.owner,status:.active,format:.manualOnly,read:true,mutate:true,approve:true,active:true)
        let api=ModelAPI([.value(value),.cancellation,.urlCancellation]),subject=try model(api)
        await subject.refreshCapabilities();await subject.refreshCapabilities();XCTAssertEqual(subject.featureState,.ownerActive)
        await subject.refreshCapabilities();XCTAssertEqual(subject.featureState,.ownerActive)
    }

    func testNewerCardGenerationWinsAndOlderResponseIsDiscarded() async throws {
        let value=try capability(member:.viewer,status:.active,format:.manualOnly,read:true,mutate:false,approve:false,active:true)
        let api=ModelAPI([.value(value)]),subject=try model(api);await subject.refreshCapabilities()
        let older=Task{await subject.loadCards()};while await api.pendingCardCount()<1{await Task.yield()}
        let newer=Task{await subject.loadCards()};while await api.pendingCardCount()<2{await Task.yield()}
        await api.finishCard(1,page:try page([card("new",id:2)]));await newer.value
        await api.finishCard(0,page:try page([card("old",id:1)]));await older.value
        guard case .loaded(let cards)=subject.cards else{return XCTFail("loaded state required")}
        XCTAssertEqual(cards.map(\.choiceSetKey),["new"])
    }

    func testEmptyFailureAndPreviousContentStatesAreExplicit() async throws {
        let value=try capability(member:.viewer,status:.active,format:.manualOnly,read:true,mutate:false,approve:false,active:true)
        let api=ModelAPI([.value(value)]),subject=try model(api);await subject.refreshCapabilities()
        let empty=Task{await subject.loadCards()};while await api.pendingCardCount()<1{await Task.yield()};await api.finishCard(0,page:try page([]));await empty.value
        guard case .empty=subject.cards else{return XCTFail("empty state required")}
        let loaded=Task{await subject.loadCards()};while await api.pendingCardCount()<2{await Task.yield()};await api.finishCard(1,page:try page([card("kept",id:3)]));await loaded.value
        let failed=Task{await subject.loadCards()};while await api.pendingCardCount()<3{await Task.yield()};await api.failCard(2);await failed.value
        guard case .failure(_,let previous?)=subject.cards else{return XCTFail("failure with previous content required")}
        XCTAssertEqual(previous.map(\.choiceSetKey),["kept"])
    }

    func testViewerSubmissionRecordsZeroMutationCalls() async throws {
        let value=try capability(member:.viewer,status:.active,format:.manualOnly,read:true,mutate:false,approve:false,active:true)
        let api=ModelAPI([.value(value)]),subject=try model(api);await subject.refreshCapabilities()
        let body=PplCreateVendorBody(vendorKey:"vendor_synthetic",nameKo:"합성 공급자",vendorType:.other,contactNote:nil,sourceRef:"synthetic://vendor",confirmationReason:"합성 확인")
        await subject.submit(.init(requestID:PplUUID(UUID()),expectedHeadID:nil,body:body),errors:[])
        XCTAssertEqual(await api.mutationCount,0);XCTAssertEqual(subject.commandState,.idle)
    }
}
```

Create `PplDecisionPresentationTests.swift` and
`PplDraftValidationTests.swift` from the literal bodies below; no case remains
as prose.

```swift
import XCTest
@testable import EvidenceLedger

final class PplDecisionPresentationTests:XCTestCase {
    private func id(_ value:Int64)throws->PplInt64ID{try PplInt64ID(value)}
    private func money(_ value:String?)throws->CanonicalDecimalString?{try value.map(CanonicalDecimalString.init)}
    private func evaluation(
        _ action:PplManualPolicyAction,quote:String?="100",ceiling:String?="100",
        scenarioBound:Bool=true,missingScenario:Bool=false
    )throws->PplOfferEvaluation{
        let scenarioID = scenarioBound ? try id(4) : nil
        let fields:[PplMissingField] = missingScenario
            ? [.init(code:.scenario,path:"/scenarios",scopeID:try id(3))] : []
        return .init(offerEvaluationID:try id(1),optionID:try id(2),optionKey:"option_synthetic",offerRevisionID:try id(3),scenarioSetID:scenarioID,quotedBaseAmount:try money(quote),nonrecoverableVATAmount:try money("0"),agencyFee:try money("0"),productionCost:try money("0"),otherCost:try money("0"),allInCost:try money("100"),downsideContribution:try money("80"),baseContribution:try money("120"),upsideContribution:try money("150"),downsideProfit:try money("-20"),baseProfit:try money("20"),upsideProfit:try money("50"),downsideLoss:try money("20"),requiredContributionToBreakEven:try money("100"),breakEvenIncrementalSettledSales:try money("1000"),breakEvenIncrementalSettledUnits:nil,scenarioBasedQuoteCeiling:try money(ceiling),manualPolicyAction:action,reasonCodes:[],missingFields:fields,probabilityOfProfit:nil,quantileLow:nil,quantileHigh:nil,createdAt:try PplTimestamp("2026-01-01T00:00:00Z"))
    }

    func testAllFiveCalculatedActionsHaveDistinctKoreanLabels() throws {
        let rows:[(PplManualPolicyAction,String)]=[(.buy,"구매 검토"),(.negotiate,"협상 필요"),(.test,"시험 예약 검토"),(.skip,"진행 보류"),(.needsInfo,"정보 필요")]
        let labels=try rows.map{action,expected in let value=PplDecisionPresentation.action(try evaluation(action));XCTAssertEqual(value,expected);return value}
        XCTAssertEqual(Set(labels).count,5)
    }

    func testOwnerActionsAreLabeledAsOwnerChoicesNotCalculatedResults() {
        let expected:[PplOwnerAction:String]=[.acceptBuy:"구매 승인",.acceptTest:"시험 예약 승인",.negotiate:"협상 요청",.decline:"진행 안 함",.requestInfo:"정보 요청",.override:"소유자 예외 결정"]
        XCTAssertEqual(PplDecisionPresentation.ownerActions,PplOwnerAction.allCases)
        for action in PplOwnerAction.allCases {
            let label=PplDecisionPresentation.ownerAction(action)
            XCTAssertEqual(label,expected[action]);XCTAssertEqual("소유자 결정 \(label)","소유자 결정 \(expected[action]!)")
        }
    }

    func testBelowAtAboveAndUnavailableCeilingText() throws {
        XCTAssertEqual(PplDecisionPresentation.ceiling(try evaluation(.buy,quote:"99",ceiling:"100")),"견적이 계산 상한 미만")
        XCTAssertEqual(PplDecisionPresentation.ceiling(try evaluation(.buy,quote:"100",ceiling:"100")),"견적이 계산 상한과 같음")
        XCTAssertEqual(PplDecisionPresentation.ceiling(try evaluation(.buy,quote:"101",ceiling:"100")),"견적이 계산 상한 초과")
        XCTAssertEqual(PplDecisionPresentation.ceiling(try evaluation(.needsInfo,quote:nil,ceiling:nil)),"상한 비교 불가")
    }

    func testManualPresentationContainsNoProbabilityOrFalsePurchaseWords() throws {
        let rendered=try PplManualPolicyAction.allCases.map{PplDecisionPresentation.action(try evaluation($0))}.joined(separator:"|")
        for forbidden in ["확률","신뢰","분위","구매됨"]{XCTAssertFalse(rendered.contains(forbidden),forbidden)}
        XCTAssertEqual(PplDecisionPresentation.action(try evaluation(.needsInfo)),"정보 필요")
    }

    func testManualContractRejectsFractionalOrOversizedMoney() throws {
        XCTAssertThrowsError(try evaluation(.buy,quote:"1.0").requireManualMode())
        XCTAssertThrowsError(try evaluation(.buy,quote:"1234567890123456789").requireManualMode())
    }

    func testScenarioBindingModelInvariantAcceptsOnlyTheTwoValidShapes() throws {
        XCTAssertNoThrow(try evaluation(.needsInfo).requireManualMode())
        XCTAssertNoThrow(try evaluation(
            .needsInfo,scenarioBound:false,missingScenario:true
        ).requireManualMode())
        for value in [
            try evaluation(.test,scenarioBound:false,missingScenario:true),
            try evaluation(.needsInfo,scenarioBound:false),
            try evaluation(.needsInfo,missingScenario:true),
        ] {
            XCTAssertThrowsError(try value.requireManualMode()) { error in
                XCTAssertEqual(error as? PplContractError,
                               .invalidScenarioBinding)
            }
        }
    }
}
```

```swift
import XCTest
@testable import EvidenceLedger

private actor ValidationSendProbe {
    private(set)var sends=0
    func submitWhenValid(_ errors:[PplFieldError]){if errors.isEmpty{sends += 1}}
}

final class PplDraftValidationTests:XCTestCase {
    private func id(_ value:Int64)throws->PplInt64ID{try PplInt64ID(value)}
    private func money(_ value:String)throws->CanonicalDecimalString{try CanonicalDecimalString(value)}
    private func stamp(_ day:Int,_ hour:Int=0)throws->PplTimestamp{try PplTimestamp(String(format:"2026-12-%02dT%02d:00:00Z",day,hour))}
    private func target(_ index:Int)throws->PplChoiceTargetBody{
        .init(clientRef:"target_\(index)",slotID:try id(Int64(100+index)),windowLabel:nil,weight:nil,primaryTarget:index==0,commissionModelAssumption:nil,sourceRef:"synthetic://target/\(index)",confirmationReason:"합성 대상 확인")
    }
    private func choice(_ count:Int)throws->PplCreateChoiceSetBody{
        .init(choiceSetKey:"choice_synthetic",vendorID:try id(1),productID:try id(2),title:"합성 선택 묶음",objective:.directSales,targetWindowStart:try stamp(1),targetWindowEnd:try stamp(28),decisionDeadline:nil,choiceSetBudgetAmount:try money("1000"),downsideLimitAmount:try money("100"),experimentalAllowed:false,targetAudienceDescription:nil,sourceRef:"synthetic://choice",confirmationReason:"합성 선택 확인",targets:try (0..<count).map(target))
    }
    private func deliverable(_ index:Int,keepRaw:Bool=false,reverseTime:Bool=false,clientRef:String?=nil)throws->PplDeliverableBody{
        .init(clientRef:clientRef ?? "deliverable_\(index)",channelID:try id(30),program:.init(mode:keepRaw ? .keepRaw:.canonical,programID:keepRaw ? nil:try id(40),rawTitle:keepRaw ? "합성 원문 프로그램":nil,reason:keepRaw ? "합성 원문 유지 승인":nil),proposedAirStart:try stamp(2,reverseTime ? 2:1),proposedAirEnd:try stamp(2,reverseTime ? 1:2),placementMode:.studio,integrationLevel:.mention,durationSeconds:30,exposureCount:1,productUsedByCast:nil,brandNameSpoken:nil,closeUpGuaranteed:nil,categoryExclusivity:nil,replayIncluded:nil,ottIncluded:nil,onlineClipIncluded:nil,clipUsageRights:nil,makeGoodTerms:nil,cancellationTerms:nil,guaranteeText:nil,notes:nil)
    }
    private func facts(_ count:Int,deliverables:Int)throws->[PplConstraintBody]{
        let codes=PplDraftValidation.fixedConstraints.sorted()
        return (0..<count).map{index in .init(constraintCode:codes[index % codes.count],value:.unknown,scopeType:.deliverable,targetID:nil,deliverableClientRef:"deliverable_\((index / codes.count) % max(deliverables,1))",sourceRef:"synthetic://constraint/\(index)",confirmationReason:"합성 제약 확인")}
    }
    private func offer(deliverableCount:Int=1,factCount:Int=1,existingIDs:Bool=false,vat:PplVATBasis = .included,keepRaw:Bool=false)throws->PplOfferRevisionBody{
        let source:String,base:String,vatAmount:String
        switch vat {case .included:(source,base,vatAmount)=("110","100","10");case .excluded:(source,base,vatAmount)=("100","100","10");case .notApplicable:(source,base,vatAmount)=("100","100","0");case .unknown:(source,base,vatAmount)=("100","100","0")}
        return .init(mode:existingIDs ? .revise:.create,choiceSetID:try id(10),optionID:existingIDs ? try id(11):nil,offerRevisionID:existingIDs ? try id(12):nil,optionKey:"option_synthetic",quoteExpiry:try PplDate("2026-12-31"),sourceQuotedAmount:try money(source),quotedBaseAmount:try money(base),quoteVATBasis:vat,quotedVATAmount:try money(vatAmount),nonrecoverableVATAmount:try money("0"),agencyFee:try money("0"),productionCost:try money("0"),otherCost:try money("0"),currency:"KRW",state:.confirmed,sourceDocumentSHA256:nil,sourceRef:"synthetic://offer",revisionReason:"합성 제안 확인",deliverables:try (0..<deliverableCount).map{try deliverable($0,keepRaw:keepRaw)},constraintFacts:try facts(factCount,deliverables:deliverableCount))
    }
    private func requirement(mode:PplScenarioMode = .targetLines,scale:Int=2)throws->PplScenarioRequirementsPage{
        .init(featureStatus:.active,formulaVersionID:try id(50),formulaLabel:"합성 계산식",scenarioMode:mode,counterfactualMethod:.ownerManualWithoutPPL,scenarioInputScale:scale,snapshotAt:try stamp(1),items:[.init(targetID:mode == .targetLines ? try id(60):nil,slotID:nil,ruleID:try id(70),commissionModel:mode == .targetLines ? .rate:nil,formulaKind:mode == .targetLines ? .linearRate:.directCampaignContribution,metricCode:"synthetic_metric",unitCode:"krw",scale:scale,roundingMode:.halfUp,roundingPoint:.finalOnly,inputAllowed:true,blockedReasonCode:nil)],nextCursor:nil)
    }
    private func scenarios(values:[(PplScenario,String)] = [(.downside,"1"),(.base,"2"),(.upside,"3")],mode:PplScenarioMode = .targetLines)throws->PplManualScenariosBody{
        .init(choiceSetRevisionID:try id(80),offerRevisionID:try id(81),formulaVersionID:try id(50),scenarioMode:mode,uncertaintyRationale:"합성 불확실성",baselines:[.init(clientRef:"baseline_synthetic",targetID:mode == .targetLines ? try id(60):nil,formulaRuleID:mode == .targetLines ? try id(70):nil,counterfactualMethod:.ownerManualWithoutPPL,metricCode:"synthetic_metric",unitCode:"krw",sourceRef:"synthetic://baseline",assumptionRationale:"합성 기준선")],values:try values.map{.init(baselineClientRef:"baseline_synthetic",scenario:$0.0,value:try money($0.1))},confirmationReason:"합성 시나리오 확인")
    }

    func testChoiceTargetCapsAndDuplicateReferences() throws {
        XCTAssertTrue(PplDraftValidation.choice(try choice(20)).isEmpty)
        XCTAssertFalse(PplDraftValidation.choice(try choice(21)).isEmpty)
        var targets=try choice(2).targets;targets[1]=try target(0)
        let base=try choice(2),duplicate=PplCreateChoiceSetBody(choiceSetKey:base.choiceSetKey,vendorID:base.vendorID,productID:base.productID,title:base.title,objective:base.objective,targetWindowStart:base.targetWindowStart,targetWindowEnd:base.targetWindowEnd,decisionDeadline:base.decisionDeadline,choiceSetBudgetAmount:base.choiceSetBudgetAmount,downsideLimitAmount:base.downsideLimitAmount,experimentalAllowed:base.experimentalAllowed,targetAudienceDescription:base.targetAudienceDescription,sourceRef:base.sourceRef,confirmationReason:base.confirmationReason,targets:targets)
        XCTAssertFalse(PplDraftValidation.choice(duplicate).isEmpty)
    }

    func testOptionDeliverableAndFactCaps() throws {
        XCTAssertTrue(PplDraftValidation.offer(try offer(),existingOptionCount:49).isEmpty)
        XCTAssertFalse(PplDraftValidation.offer(try offer(),existingOptionCount:50).isEmpty)
        XCTAssertFalse(PplDraftValidation.offer(try offer(),existingOptionCount:51).isEmpty)
        XCTAssertTrue(PplDraftValidation.offer(try offer(deliverableCount:20,factCount:200),existingOptionCount:0).isEmpty)
        XCTAssertFalse(PplDraftValidation.offer(try offer(deliverableCount:21),existingOptionCount:0).isEmpty)
        XCTAssertFalse(PplDraftValidation.offer(try offer(factCount:201),existingOptionCount:0).isEmpty)
    }

    func testEveryVATModeKeepRawAndTimestampDateRules() throws {
        for vat in PplVATBasis.allCases{XCTAssertTrue(PplDraftValidation.offer(try offer(vat:vat),existingOptionCount:0).isEmpty,vat.rawValue)}
        XCTAssertTrue(PplDraftValidation.offer(try offer(keepRaw:true),existingOptionCount:0).isEmpty)
        var duplicate=try offer(deliverableCount:2);duplicate=PplOfferRevisionBody(mode:duplicate.mode,choiceSetID:duplicate.choiceSetID,optionID:nil,offerRevisionID:nil,optionKey:duplicate.optionKey,quoteExpiry:duplicate.quoteExpiry,sourceQuotedAmount:duplicate.sourceQuotedAmount,quotedBaseAmount:duplicate.quotedBaseAmount,quoteVATBasis:duplicate.quoteVATBasis,quotedVATAmount:duplicate.quotedVATAmount,nonrecoverableVATAmount:duplicate.nonrecoverableVATAmount,agencyFee:duplicate.agencyFee,productionCost:duplicate.productionCost,otherCost:duplicate.otherCost,currency:duplicate.currency,state:duplicate.state,sourceDocumentSHA256:nil,sourceRef:duplicate.sourceRef,revisionReason:duplicate.revisionReason,deliverables:[try deliverable(0),try deliverable(1,clientRef:"deliverable_0")],constraintFacts:duplicate.constraintFacts)
        XCTAssertFalse(PplDraftValidation.offer(duplicate,existingOptionCount:0).isEmpty)
        XCTAssertThrowsError(try PplTimestamp("2026-12-01 00:00:00"));XCTAssertThrowsError(try PplDate("2026-02-30"))
        let reverse=try offer();let invalid=PplOfferRevisionBody(mode:reverse.mode,choiceSetID:reverse.choiceSetID,optionID:nil,offerRevisionID:nil,optionKey:reverse.optionKey,quoteExpiry:reverse.quoteExpiry,sourceQuotedAmount:reverse.sourceQuotedAmount,quotedBaseAmount:reverse.quotedBaseAmount,quoteVATBasis:reverse.quoteVATBasis,quotedVATAmount:reverse.quotedVATAmount,nonrecoverableVATAmount:reverse.nonrecoverableVATAmount,agencyFee:reverse.agencyFee,productionCost:reverse.productionCost,otherCost:reverse.otherCost,currency:reverse.currency,state:reverse.state,sourceDocumentSHA256:nil,sourceRef:reverse.sourceRef,revisionReason:reverse.revisionReason,deliverables:[try deliverable(0,reverseTime:true)],constraintFacts:reverse.constraintFacts)
        XCTAssertFalse(PplDraftValidation.offer(invalid,existingOptionCount:0).isEmpty)
    }

    func testScenarioCompletenessOrderScaleAndBothGrains() throws {
        XCTAssertTrue(PplDraftValidation.scenarios(try scenarios(),requirements:try requirement()).isEmpty)
        XCTAssertFalse(PplDraftValidation.scenarios(try scenarios(values:[(.downside,"1"),(.base,"2")]),requirements:try requirement()).isEmpty)
        XCTAssertFalse(PplDraftValidation.scenarios(try scenarios(values:[(.downside,"3"),(.base,"2"),(.upside,"1")]),requirements:try requirement()).isEmpty)
        XCTAssertFalse(PplDraftValidation.scenarios(try scenarios(values:[(.downside,"1.001"),(.base,"2"),(.upside,"3")]),requirements:try requirement(scale:2)).isEmpty)
        XCTAssertTrue(PplDraftValidation.scenarios(try scenarios(mode:.directCampaignContribution),requirements:try requirement(mode:.directCampaignContribution)).isEmpty)
    }

    func testInvalidDraftsNeverReachSender() async throws {
        let probe=ValidationSendProbe()
        let invalid=[PplDraftValidation.choice(try choice(21)),PplDraftValidation.offer(try offer(deliverableCount:21),existingOptionCount:0),PplDraftValidation.scenarios(try scenarios(values:[(.downside,"3"),(.base,"2"),(.upside,"1")]),requirements:try requirement())]
        for errors in invalid{XCTAssertFalse(errors.isEmpty);await probe.submitWhenValid(errors)}
        XCTAssertEqual(await probe.sends,0)
    }
}
```

`PplPendingCommandTests.swift` contains this complete local double and the two
loss-response pins; there is no undefined `submitFixture`, fixture factory, or
second protocol actor:

```swift
import XCTest
@testable import EvidenceLedger

private enum TestFailure:Error { case unexpected }
private actor ScriptedPplAPI:PplDecisionFetching,PplPendingCommandResubmitting {
    enum Step:Sendable { case mutationThrows(URLError.Code),confirmedAbsent,commandResultThrows(URLError.Code),mutationReturns(PplAppliedOutcome) }
    private var steps:[Step];private(set)var mutationRequestIDs:[UUID]=[];private(set)var mutationBodies:[Data]=[]
    init(_ steps:[Step]){self.steps=steps}
    private func pop() throws->Step{guard !steps.isEmpty else{throw TestFailure.unexpected};return steps.removeFirst()}
    func resubmitPersisted(_ pending:PplPendingCommand) async throws->PplAppliedOutcome { mutationRequestIDs.append(pending.requestID);mutationBodies.append(try pending.validatedEnvelopeBytes());switch try pop(){case .mutationThrows(let code):throw URLError(code);case .mutationReturns(let value):return value;default:throw TestFailure.unexpected} }
    func commandResult(_ request:PplCommandResultRequest) async throws->PplReadEnvelope<PplCommandResult>{switch try pop(){case .confirmedAbsent:return .init(schemaVersion:1,data:try .init(state:.confirmedAbsent,response:nil),warnings:[]);case .commandResultThrows(let code):throw URLError(code);default:throw TestFailure.unexpected}}
    func capabilities() async throws->PplReadEnvelope<PplDecisionCapabilities>{throw TestFailure.unexpected}
    func referenceData(_ request:PplReferenceRequest) async throws->PplReadEnvelope<PplReferencePage>{throw TestFailure.unexpected}
    func scenarioRequirements(_ request:PplScenarioRequirementsRequest) async throws->PplReadEnvelope<PplScenarioRequirementsPage>{throw TestFailure.unexpected}
    func choiceSetCards(_ request:PplChoiceSetCardsRequest) async throws->PplReadEnvelope<PplChoiceSetCardPage>{throw TestFailure.unexpected}
    func comparison(_ request:PplComparisonRequest) async throws->PplReadEnvelope<PplComparison>{throw TestFailure.unexpected}
    func evidence(_ request:PplEvidenceRequest) async throws->PplReadEnvelope<PplEvidencePage>{throw TestFailure.unexpected}
    func revisionHistory(_ request:PplRevisionHistoryRequest) async throws->PplReadEnvelope<PplRevisionHistoryPage>{throw TestFailure.unexpected}
}

@MainActor final class PplPendingCommandTests:XCTestCase {
    private func command(_ id:UUID)->PplCommand<PplCreateVendorBody>{.init(requestID:PplUUID(id),expectedHeadID:nil,body:.init(vendorKey:"vendor_synthetic",nameKo:"합성 공급자",vendorType:.other,contactNote:nil,sourceRef:"synthetic://vendor",confirmationReason:"합성 확인"))}
    private func bytes(_ command:PplCommand<PplCreateVendorBody>) throws->Data{let encoder=JSONEncoder();encoder.keyEncodingStrategy = .convertToSnakeCase;encoder.outputFormatting=[.sortedKeys,.withoutEscapingSlashes];return try encoder.encode(command)}
    private func journal(_ name:String)throws->PplPendingCommandJournal{let root=FileManager.default.temporaryDirectory.resolvingSymlinksInPath().appending(path:"PplPendingCommandTests-\(UUID().uuidString)");return PplPendingCommandJournal(fileURL:root.appending(path:name))}
    private func success()throws->PplAppliedOutcome{.init(replayed:false,result:.vendor(.init(vendorID:try PplInt64ID(1),vendorRevisionID:try PplInt64ID(2),revisionNo:1,vendorKey:"vendor_synthetic",active:true)))}

    func testLostResponseUsesReceiptThenSameEnvelopeRetry() async throws {
        let requestID=UUID(uuidString:"11111111-1111-4111-8111-111111111111")!,command=command(requestID),expected=try bytes(command)
        let api=ScriptedPplAPI([.mutationThrows(.timedOut),.confirmedAbsent,.mutationReturns(try success())]),journal=try journal("pending.json"),model=PplDecisionModel(fetcher:api,resubmitter:api,journal:journal)
        await model.submit(command,errors:[])
        XCTAssertEqual(await api.mutationRequestIDs,[requestID,requestID]);XCTAssertEqual(await api.mutationBodies,[expected,expected]);XCTAssertTrue(try await journal.entries().isEmpty)
    }

    func testAmbiguousRecoveryNeverSynthesizesSuccessOrNewUUID() async throws {
        let requestID=UUID(uuidString:"22222222-2222-4222-8222-222222222222")!,command=command(requestID),journal=try journal("pending.json")
        try await journal.save(PplPendingCommand(operation:.createVendor,requestID:requestID,envelopeBytes:try bytes(command)))
        let api=ScriptedPplAPI([.commandResultThrows(.networkConnectionLost)]),model=PplDecisionModel(fetcher:api,resubmitter:api,journal:journal)
        await model.recoverPendingCommands();XCTAssertEqual(model.commandState,.unresolved);XCTAssertEqual(try await journal.entries().map(\.requestID),[requestID]);XCTAssertEqual(await api.mutationRequestIDs,[])
    }
}
```

The other four test files are likewise literal, not checklist-only: decoding
uses the exact positive/negative cases from Step 1 plus every enum/error fixture;
model tests table-drive all 15 accepted capability tuples plus four invalid
drift cases, both cancellation types, old-generation discard,
empty/error/previous-content states, and viewer zero mutation; presentation
tests instantiate all five `PplManualPolicyAction`
values and the three quote/ceiling relations and scan rendered labels for
`확률|신뢰|분위|구매됨`; validation tests cover 20/21 targets, 49/50/51 options,
20/21 deliverables, 200/201 facts, duplicate tuple/ref, every VAT mode,
KEEP_RAW, timestamp/date, scale, three-scenario completeness/order, and assert
the scripted actor records zero sends for every invalid body. Each named test
case constructs all values inline or through a helper defined in that same test
file; `rg -n 'fixture[A-Z]|TODO|fatalError'` over the five files must be empty.

## Step 7: Verify and commit once

The exact TDD red run occurs after adding the five test files but before any new
source file:

```bash
cd ios/EvidenceLedger && xcodegen generate
cd ../..
xcodebuild -project ios/EvidenceLedger/EvidenceLedger.xcodeproj \
  -scheme EvidenceLedger \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' \
  -only-testing:EvidenceLedgerTests/PplDecisionDecodingTests test
```

`xcodegen generate` must exit zero. `xcodebuild` must fail at Swift compilation
with `cannot find 'CanonicalDecimalString' in scope` from
`PplDecisionDecodingTests.swift`. Simulator absence, project-generation error,
test discovery failure, fixture error, or an unrelated existing compile failure
does not satisfy red.

```bash
cd ios/EvidenceLedger && xcodegen generate
cd ../..
xcodebuild -project ios/EvidenceLedger/EvidenceLedger.xcodeproj \
  -scheme EvidenceLedger \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test
SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh
rg -n '\.(insert|update|delete|upsert)\(' ios/EvidenceLedger/Sources
rg -n '\.rpc\(' ios/EvidenceLedger/Sources
env -u GIT_INDEX_FILE git check-ignore -v ios/EvidenceLedger/Sources/Config.plist
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

Direct mutation grep must have no output. RPC names/argument keys must equal the
reviewed allowlist. Obtain independent Swift DTO/error/recovery/cancellation/
truthful-Korean/no-business-math review.

Stage only the named Swift/test/app files and create exactly one commit:

```bash
env -u GIT_INDEX_FILE git add \
  ios/EvidenceLedger/Sources/Models/CanonicalDecimal.swift \
  ios/EvidenceLedger/Sources/Models/PplDecisionWire.swift \
  ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionAPI.swift \
  ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionModel.swift \
  ios/EvidenceLedger/Sources/Features/PPLDecision/PplDraftValidation.swift \
  ios/EvidenceLedger/Sources/Features/PPLDecision/PplPendingCommandJournal.swift \
  ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionViews.swift \
  ios/EvidenceLedger/Sources/EvidenceLedgerApp.swift \
  ios/EvidenceLedger/Tests/PplDecisionDecodingTests.swift \
  ios/EvidenceLedger/Tests/PplDecisionModelTests.swift \
  ios/EvidenceLedger/Tests/PplDecisionPresentationTests.swift \
  ios/EvidenceLedger/Tests/PplDraftValidationTests.swift \
  ios/EvidenceLedger/Tests/PplPendingCommandTests.swift
env -u GIT_INDEX_FILE git commit -m "feat(ios): add PPL offer comparison workflow"
```

Stop after commit; do not push/merge or start Task 6.
