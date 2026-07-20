import { describe, expect, it } from "vitest";

import {
  decodeOwnerSettingsCommandRequest,
  decodeOwnerSettingsCommandResponse,
  decodeOwnerSettingsPostgrestError,
  decodeOwnerSettingsReadRequest,
  decodeOwnerSettingsReadResponse,
} from "./owner-settings-decoders";
import { PplExpectedError } from "./errors";
import { OWNER_SETTING_FIELD_CODES, OWNER_SETTINGS_COMMAND_OPERATIONS } from "../domain/owner-settings-wire";
import {
  SHA,
  UTC,
  UUID,
  ownerPolicyVersions,
  ownerSettingsCommand,
  ownerSettingsCommandData,
  ownerSettingsDraft,
  ownerSettingsFields,
  ownerSettingsStatus,
  readEnvelope,
} from "../test/synthetic-wire";

const CURSOR = `ppl1.eyJ2IjoxfQ.${"a".repeat(64)}`;

function first<T>(items: T[]): T {
  const item = items[0];
  if (item === undefined) throw new Error("synthetic fixture must be nonempty");
  return item;
}

describe("strict owner-settings decoders", () => {
  it("decodes every exact read request and rejects missing, extra, prototype, and unknown inputs", () => {
    const requests = [
      ["get_owner_settings_draft", { schema_version: 1, draft_revision_id: null }],
      ["list_owner_policy_versions", { schema_version: 1, limit: 10, after: null }],
      ["get_owner_settings_command_result", { schema_version: 1, operation: "save_owner_settings_field", request_id: UUID }],
    ] as const;
    for (const [name, request] of requests) {
      expect(decodeOwnerSettingsReadRequest(name, request)).toEqual(request);
      expect(() => decodeOwnerSettingsReadRequest(name, { ...request, extra: true })).toThrow();
      const missing = structuredClone(request) as Record<string, unknown>;
      delete missing.schema_version;
      expect(() => decodeOwnerSettingsReadRequest(name, missing)).toThrow();
      expect(() => decodeOwnerSettingsReadRequest(name, Object.assign(Object.create({ inherited: true }), request))).toThrow();
    }
    expect(() => decodeOwnerSettingsReadRequest("get_owner_settings_draft", { schema_version: 2, draft_revision_id: null })).toThrow();
    expect(() => decodeOwnerSettingsReadRequest("get_owner_settings_draft", { schema_version: 1, draft_revision_id: Number.MAX_SAFE_INTEGER + 1 })).toThrow();
    expect(() => decodeOwnerSettingsReadRequest("list_owner_policy_versions", { schema_version: 1, limit: 0, after: null })).toThrow();
    expect(() => decodeOwnerSettingsReadRequest("list_owner_policy_versions", { schema_version: 1, limit: 51, after: null })).toThrow();
    expect(decodeOwnerSettingsReadRequest("list_owner_policy_versions", { schema_version: 1, limit: 10, after: CURSOR })).toEqual({ schema_version: 1, limit: 10, after: CURSOR });
    for (const malformed of [
      `ppl2.eyJ2IjoxfQ.${"a".repeat(64)}`,
      `ppl1.eyJ2IjoxfQ=.${"a".repeat(64)}`,
      `ppl1.eyJ2Ijox+Q.${"a".repeat(64)}`,
      `ppl1.eyJ2IjoxfQ.${"A".repeat(64)}`,
      `ppl1.eyJ2IjoxfQ.${"a".repeat(63)}`,
      `ppl1.a.${"a".repeat(64)}`,
      `ppl1..${"a".repeat(64)}`,
      `${CURSOR}.extra`,
      "x".repeat(4097),
    ]) expect(() => decodeOwnerSettingsReadRequest("list_owner_policy_versions", { schema_version: 1, limit: 10, after: malformed })).toThrow();
    expect(() => decodeOwnerSettingsReadRequest("get_owner_settings_command_result", { schema_version: 1, operation: "create_ppl_formula_version", request_id: UUID })).toThrow();
    expect(() => decodeOwnerSettingsReadRequest("get_owner_settings_command_result", { schema_version: 1, operation: "save_owner_settings_field", request_id: "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA" })).toThrow();
  });

  it("requires the exact ten ordered field codes and discriminated state/value pairs", () => {
    expect(decodeOwnerSettingsReadResponse("get_owner_settings_status", ownerSettingsStatus)).toEqual(ownerSettingsStatus);

    const reordered = structuredClone(ownerSettingsStatus);
    [reordered.data.fields[0], reordered.data.fields[1]] = [reordered.data.fields[1]!, reordered.data.fields[0]!];
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", reordered)).toThrow();

    const duplicate = structuredClone(ownerSettingsStatus);
    duplicate.data.fields[1]!.code = duplicate.data.fields[0]!.code;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", duplicate)).toThrow();

    const missing = structuredClone(ownerSettingsStatus);
    missing.data.fields.pop();
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", missing)).toThrow();

    const extraNested = structuredClone(ownerSettingsStatus);
    Object.assign(first(extraNested.data.fields), { private_note: "must fail" });
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", extraNested)).toThrow();

    const falseRequired = structuredClone(ownerSettingsStatus);
    first(falseRequired.data.fields).required_for_activation = false;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", falseRequired)).toThrow();

    const unknownWithValue = structuredClone(ownerSettingsStatus);
    first(unknownWithValue.data.fields).state = "unknown";
    first(unknownWithValue.data.fields).value = "1";
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", unknownWithValue)).toThrow();

    const valueWithoutValue = structuredClone(ownerSettingsStatus);
    first(valueWithoutValue.data.fields).value = null;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", valueWithoutValue)).toThrow();
  });

  it("enforces owner-specific rate and whole-KRW canonical boundaries", () => {
    const valid = structuredClone(ownerSettingsStatus);
    valid.data.fields[0]!.value = "999999999999999999.999999";
    valid.data.fields[5]!.value = "999999999999999999";
    valid.data.fields[6]!.value = "0";
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", valid)).not.toThrow();

    for (const malformed of ["0", "0.0", "0001", "+1", "-1", "1.", "1.0000000", "1000000000000000000", 1]) {
      const response = structuredClone(ownerSettingsStatus);
      (response.data.fields[0] as { value: unknown }).value = malformed;
      expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", response)).toThrow();
    }
    for (const malformed of ["01", "1.0", "1000000000000000000", -1, 1]) {
      const response = structuredClone(ownerSettingsStatus);
      (response.data.fields[5] as { value: unknown }).value = malformed;
      expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", response)).toThrow();
    }
  });

  it("enforces redacted status and readable owner status coherence", () => {
    for (const member_state of ["viewer", "nonmember", "revoked"] as const) {
      const redacted = readEnvelope({
        contract_id: "owner-settings-api-v1", member_state, can_read: false, can_mutate: false,
        active_formula_version_id: null, active_risk_policy_id: null, active_policy_activation_id: null,
        active_format_status: "owner_ruling_required", draft_revision_id: null, draft_revision: 0,
        draft_state: "incomplete", review_digest: null, activation_ready: false, fields: [],
      });
      expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", redacted)).not.toThrow();
      for (const mutation of [
        () => { redacted.data.can_read = true; },
        () => { redacted.data.can_mutate = true; },
        () => { redacted.data.draft_revision = 1; },
        () => { (redacted.data.fields as unknown[]) = ownerSettingsFields(); },
      ]) {
        const bad = structuredClone(redacted);
        mutation.call(null);
        expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", redacted)).toThrow();
        Object.assign(redacted, bad);
      }
    }

    const unreadableOwner = structuredClone(ownerSettingsStatus);
    unreadableOwner.data.can_read = false;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", unreadableOwner)).toThrow();

    const partialActive = structuredClone(ownerSettingsStatus);
    (partialActive.data as { active_formula_version_id: number | null }).active_formula_version_id = 1;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", partialActive)).toThrow();

    const noActiveManualFormat = structuredClone(ownerSettingsStatus);
    noActiveManualFormat.data.active_format_status = "manual_only";
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", noActiveManualFormat)).toThrow();

    const readyIncomplete = structuredClone(ownerSettingsStatus);
    readyIncomplete.data.draft_state = "incomplete";
    readyIncomplete.data.activation_ready = true;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", readyIncomplete)).toThrow();

    const reviewedWithoutDigest = structuredClone(ownerSettingsStatus);
    (reviewedWithoutDigest.data as { review_digest: string | null }).review_digest = null;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", reviewedWithoutDigest)).toThrow();
  });

  it("binds draft state and immutable review metadata to exact fields", () => {
    expect(decodeOwnerSettingsReadResponse("get_owner_settings_draft", ownerSettingsDraft, { draft_revision_id: 7 })).toEqual(ownerSettingsDraft);

    const noDraft = readEnvelope({
      draft_revision_id: null, supersedes_draft_revision_id: null, base_activation_id: null,
      draft_revision: 0, draft_state: "incomplete", fields_sha256: null,
      fields: ownerSettingsFields("unanswered"), created_at: null,
      review_id: null, review_digest: null, reviewed_at: null,
    });
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", noDraft, { draft_revision_id: null })).not.toThrow();

    const wrongNamedDraft = structuredClone(ownerSettingsDraft);
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", wrongNamedDraft, { draft_revision_id: 8 })).toThrow();

    const partialReview = structuredClone(ownerSettingsDraft);
    (partialReview.data as { review_id: number | null }).review_id = null;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", partialReview)).toThrow();

    const wrongReviewDigest = structuredClone(ownerSettingsDraft);
    wrongReviewDigest.data.review_digest = "b".repeat(64);
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", wrongReviewDigest)).toThrow();

    const reviewedIncomplete = structuredClone(ownerSettingsDraft);
    reviewedIncomplete.data.fields[0]!.state = "unknown";
    reviewedIncomplete.data.fields[0]!.value = null;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", reviewedIncomplete)).toThrow();

    const malformedTimestamp = structuredClone(ownerSettingsDraft);
    malformedTimestamp.data.created_at = "2026-02-30T03:04:05Z";
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", malformedTimestamp)).toThrow();

    const reviewedBeforeCreation = structuredClone(ownerSettingsDraft);
    reviewedBeforeCreation.data.created_at = "2026-01-02T03:04:05.000002Z";
    reviewedBeforeCreation.data.reviewed_at = "2026-01-02T03:04:05.000001Z";
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", reviewedBeforeCreation)).toThrow();
  });

  it("keeps history value-free, ordered, unique, bounded, and context-bound", () => {
    expect(decodeOwnerSettingsReadResponse("list_owner_policy_versions", ownerPolicyVersions, { limit: 10 })).toEqual(ownerPolicyVersions);

    const reorderedCodes = structuredClone(ownerPolicyVersions);
    first(reorderedCodes.data.items).changed_field_codes = [OWNER_SETTING_FIELD_CODES[1], OWNER_SETTING_FIELD_CODES[0]];
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", reorderedCodes, { limit: 10 })).toThrow();

    const duplicateCodes = structuredClone(ownerPolicyVersions);
    first(duplicateCodes.data.items).changed_field_codes = [OWNER_SETTING_FIELD_CODES[0], OWNER_SETTING_FIELD_CODES[0]];
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", duplicateCodes, { limit: 10 })).toThrow();

    const privateValue = structuredClone(ownerPolicyVersions);
    Object.assign(first(privateValue.data.items), { value: "private" });
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", privateValue, { limit: 10 })).toThrow();

    const oversized = structuredClone(ownerPolicyVersions);
    oversized.data.items.push({ ...structuredClone(first(oversized.data.items)), policy_activation_id: 2, activated_at: "2026-01-02T03:03:05Z" });
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", oversized, { limit: 1 })).toThrow();

    const unordered = structuredClone(oversized);
    unordered.data.items[1]!.activated_at = "2026-01-02T03:05:05Z";
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", unordered, { limit: 10 })).toThrow();

    const malformedCursor = structuredClone(ownerPolicyVersions);
    (malformedCursor.data as { next_cursor: string | null }).next_cursor = "private-cursor";
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", malformedCursor, { limit: 1 })).toThrow();

    const shortPageWithCursor = structuredClone(ownerPolicyVersions);
    (shortPageWithCursor.data as { next_cursor: string | null }).next_cursor = CURSOR;
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", shortPageWithCursor, { limit: 2 })).toThrow();
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", shortPageWithCursor, { limit: 1 })).not.toThrow();
  });

  it("preserves sub-millisecond UTC ordering before applying the ID tie-break", () => {
    const precise = structuredClone(ownerPolicyVersions);
    precise.data.snapshot_at = "2026-01-02T03:04:05.000003Z";
    precise.data.items = [
      { ...structuredClone(first(precise.data.items)), policy_activation_id: 1, activated_at: "2026-01-02T03:04:05.000002Z" },
      { ...structuredClone(first(precise.data.items)), policy_activation_id: 2, activated_at: "2026-01-02T03:04:05.000001Z" },
    ];
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", precise, { limit: 10 })).not.toThrow();

    const reversed = structuredClone(precise);
    reversed.data.items.reverse();
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", reversed, { limit: 10 })).toThrow();
  });

  it("decodes every operation-indexed command request and exact result", () => {
    for (const operation of OWNER_SETTINGS_COMMAND_OPERATIONS) {
      const command = ownerSettingsCommand(operation);
      expect(decodeOwnerSettingsCommandRequest(operation, command)).toEqual(command);
      expect(decodeOwnerSettingsCommandResponse(operation, { schema_version: 1, request_id: UUID, replayed: false, data: ownerSettingsCommandData[operation], warnings: [] }, { request_id: UUID })).toEqual({ schema_version: 1, request_id: UUID, replayed: false, data: ownerSettingsCommandData[operation], warnings: [] });
    }

    const missing = structuredClone(ownerSettingsCommand("review_owner_settings_draft"));
    delete (missing.body as Partial<typeof missing.body>).review_reason;
    expect(() => decodeOwnerSettingsCommandRequest("review_owner_settings_draft", missing)).toThrow();

    const extra = structuredClone(ownerSettingsCommand("restore_owner_settings_version"));
    Object.assign(extra.body, { raw_formula: "forbidden" });
    expect(() => decodeOwnerSettingsCommandRequest("restore_owner_settings_version", extra)).toThrow();

    const wrongReviewHead = structuredClone(ownerSettingsCommand("review_owner_settings_draft"));
    wrongReviewHead.expected_head_id = 8;
    expect(() => decodeOwnerSettingsCommandRequest("review_owner_settings_draft", wrongReviewHead)).toThrow();

    const unansweredSave = structuredClone(ownerSettingsCommand("save_owner_settings_field"));
    unansweredSave.body.state = "unanswered";
    expect(() => decodeOwnerSettingsCommandRequest("save_owner_settings_field", unansweredSave)).toThrow();

    const unknownSave = structuredClone(ownerSettingsCommand("save_owner_settings_field"));
    unknownSave.body.state = "unknown";
    unknownSave.body.value = null;
    expect(() => decodeOwnerSettingsCommandRequest("save_owner_settings_field", unknownSave)).not.toThrow();
    unknownSave.body.value = "0.1";
    expect(() => decodeOwnerSettingsCommandRequest("save_owner_settings_field", unknownSave)).toThrow();

    const malformedKrwSave = structuredClone(ownerSettingsCommand("save_owner_settings_field"));
    malformedKrwSave.body.field_code = "monthly_budget_krw";
    malformedKrwSave.body.value = "1.1";
    expect(() => decodeOwnerSettingsCommandRequest("save_owner_settings_field", malformedKrwSave)).toThrow();

    const wrongResponse = { schema_version: 1, request_id: UUID, replayed: false, data: ownerSettingsCommandData.activate_owner_settings_draft, warnings: [] };
    expect(() => decodeOwnerSettingsCommandResponse("save_owner_settings_field", wrongResponse, { request_id: UUID })).toThrow();
    expect(() => decodeOwnerSettingsCommandResponse("activate_owner_settings_draft", wrongResponse, { request_id: "22222222-2222-4222-8222-222222222222" })).toThrow();

    const incompleteRestore = { schema_version: 1, request_id: UUID, replayed: false, data: { ...ownerSettingsCommandData.restore_owner_settings_version, draft_state: "incomplete" }, warnings: [] };
    expect(() => decodeOwnerSettingsCommandResponse("restore_owner_settings_version", incompleteRestore, { request_id: UUID })).toThrow();
  });

  it("binds recovery to both requested operation and request identity", () => {
    const applied = readEnvelope({
      state: "applied",
      response: { schema_version: 1, request_id: UUID, replayed: true, data: ownerSettingsCommandData.review_owner_settings_draft, warnings: [] },
    });
    expect(decodeOwnerSettingsReadResponse("get_owner_settings_command_result", applied, { operation: "review_owner_settings_draft", request_id: UUID })).toEqual(applied);
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_command_result", applied, { operation: "save_owner_settings_field", request_id: UUID })).toThrow();
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_command_result", applied, { operation: "review_owner_settings_draft", request_id: "22222222-2222-4222-8222-222222222222" })).toThrow();

    const notReplayed = structuredClone(applied);
    notReplayed.data.response.replayed = false;
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_command_result", notReplayed, { operation: "review_owner_settings_draft", request_id: UUID })).toThrow();

    const absentWithResponse = structuredClone(applied);
    absentWithResponse.data.state = "confirmed_absent";
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_command_result", absentWithResponse, { operation: "review_owner_settings_draft", request_id: UUID })).toThrow();
  });

  it("maps documented owner errors to fixed Korean copy without echoing server detail", () => {
    const expected = {
      code: "P0001",
      details: JSON.stringify({ code: "PPL_MISSING_INFO", detail: null, message_ko: "설정 필요: 모든 필수 값을 입력해야 합니다.", path: "/body/draft_revision_id" }),
      hint: "owner-settings-api-v1",
      message: "PPL_MISSING_INFO",
    };
    const decoded = decodeOwnerSettingsPostgrestError(expected);
    expect(decoded).toBeInstanceOf(PplExpectedError);
    expect(decoded).toMatchObject({ code: "PPL_MISSING_INFO", path: "/body/draft_revision_id", message: "설정 필요: 모든 필수 값을 입력해야 합니다." });

    for (const details of [
      { code: "PPL_MISSING_INFO", detail: { value: "private-detail" }, message_ko: "설정 필요: 모든 필수 값을 입력해야 합니다.", path: "/body/draft_revision_id" },
      { code: "PPL_MISSING_INFO", detail: null, message_ko: "private-message", path: "/body/draft_revision_id" },
      { code: "PPL_MISSING_INFO", detail: null, message_ko: "설정 필요: 모든 필수 값을 입력해야 합니다.", path: "/body/private-path" },
    ]) expect(() => decodeOwnerSettingsPostgrestError({ ...expected, details: JSON.stringify(details) })).toThrow();

    expect(() => decodeOwnerSettingsPostgrestError({ ...expected, hint: "ppl-offer-api-v1" })).toThrow();
    expect(() => decodeOwnerSettingsPostgrestError({ ...expected, message: "PPL_UNKNOWN", details: "private-rate" })).toThrow();
    expect(() => decodeOwnerSettingsPostgrestError({ ...expected, extra: "private-rate" })).toThrow();
    expect(() => decodeOwnerSettingsPostgrestError({ ...expected, code: "42501" })).toThrow();
  });

  it("rejects malformed scalar and envelope values recursively", () => {
    const extraEnvelope = structuredClone(ownerSettingsStatus);
    Object.assign(extraEnvelope, { receipt: "forbidden" });
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", extraEnvelope)).toThrow();

    const nonemptyWarnings = structuredClone(ownerSettingsStatus);
    (nonemptyWarnings.warnings as unknown[]) = [{ code: "PPL_WARNING_STALE_DISPLAY_ONLY" }];
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_status", nonemptyWarnings)).toThrow();

    const badSha = structuredClone(ownerSettingsDraft);
    badSha.data.fields_sha256 = SHA.toUpperCase();
    expect(() => decodeOwnerSettingsReadResponse("get_owner_settings_draft", badSha)).toThrow();

    const badActor = structuredClone(ownerPolicyVersions);
    first(badActor.data.items).activated_by = "not-a-uuid";
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", badActor, { limit: 10 })).toThrow();

    const badDate = structuredClone(ownerPolicyVersions);
    badDate.data.snapshot_at = "2026-01-02T24:00:00Z";
    expect(() => decodeOwnerSettingsReadResponse("list_owner_policy_versions", badDate, { limit: 10 })).toThrow();

    const badReason = structuredClone(ownerSettingsCommand("activate_owner_settings_draft"));
    badReason.body.activation_reason = ` ${UTC}`;
    expect(() => decodeOwnerSettingsCommandRequest("activate_owner_settings_draft", badReason)).toThrow();
  });
});
