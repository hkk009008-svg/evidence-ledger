import { readFileSync, readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import {
  decodeCommandRequest,
  decodeCommandResponse,
  decodePostgrestError,
  decodeReadResponse,
} from "../src/api/decoders";
import { EXPECTED_ERROR_MESSAGES, WireContractError } from "../src/api/errors";

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const FIXTURE_ROOT = resolve(REPO_ROOT, "tests/fixtures/ppl_offer_api_v1");
const REQUEST_ID = "11111111-1111-4111-8111-111111111111";
const EXPECTED_FIXTURES = [
  "comparison-missing-scenario.json",
  "confirmed-absent.json",
  "empty-read.json",
  "normal-command.json",
  "normal-response.json",
  "payload-limit-error.json",
  "policy-inactive-error.json",
  "replay-response.json",
  "stale-head-error.json",
  "unknown-field-error.json",
] as const;

function fixture(name: (typeof EXPECTED_FIXTURES)[number]): unknown {
  return JSON.parse(readFileSync(resolve(FIXTURE_ROOT, name), "utf8"));
}

function exactRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("synthetic fixture node must be an object");
  }
  return value as Record<string, unknown>;
}

function addNestedExtra(value: unknown, key: string): unknown {
  const cloned: unknown = structuredClone(value);
  exactRecord(exactRecord(cloned)[key]).extra = "must fail";
  return cloned;
}

function addErrorDetailsExtra(value: unknown): unknown {
  const cloned = exactRecord(structuredClone(value));
  if (typeof cloned.details !== "string") throw new Error("error details must be text");
  const details = exactRecord(JSON.parse(cloned.details));
  details.extra = "must fail";
  cloned.details = JSON.stringify(details);
  return cloned;
}

function addComparisonItemExtra(value: unknown): unknown {
  const cloned: unknown = structuredClone(value);
  const data = exactRecord(exactRecord(cloned).data);
  if (!Array.isArray(data.items) || data.items.length !== 1) {
    throw new Error("comparison fixture must contain one item");
  }
  exactRecord(data.items[0]).extra = "must fail";
  return cloned;
}

function assertFrozenErrorCopy(
  value: unknown,
  code: keyof typeof EXPECTED_ERROR_MESSAGES,
  path: string | null,
): void {
  const raw = exactRecord(value);
  if (typeof raw.details !== "string") throw new Error("error details must be text");
  const details = exactRecord(JSON.parse(raw.details));
  expect(raw.message).toBe(code);
  expect(details).toMatchObject({
    code,
    message_ko: EXPECTED_ERROR_MESSAGES[code],
    path,
  });
}

const cases = [
  {
    name: "normal-command.json" as const,
    decode: (value: unknown) => decodeCommandRequest("create_ppl_vendor", value),
    mutate: (value: unknown) => addNestedExtra(value, "body"),
  },
  {
    name: "normal-response.json" as const,
    decode: (value: unknown) => decodeCommandResponse("create_ppl_vendor", value),
    mutate: (value: unknown) => addNestedExtra(value, "data"),
  },
  {
    name: "replay-response.json" as const,
    decode: (value: unknown) => decodeCommandResponse("create_ppl_vendor", value),
    mutate: (value: unknown) => addNestedExtra(value, "data"),
  },
  {
    name: "empty-read.json" as const,
    decode: (value: unknown) => decodeReadResponse("list_ppl_choice_set_cards", value),
    mutate: (value: unknown) => addNestedExtra(value, "data"),
  },
  {
    name: "confirmed-absent.json" as const,
    decode: (value: unknown) => decodeReadResponse("get_ppl_command_result", value, {
      operation: "create_ppl_vendor",
      request_id: REQUEST_ID,
    }),
    mutate: (value: unknown) => addNestedExtra(value, "data"),
  },
  {
    name: "comparison-missing-scenario.json" as const,
    decode: (value: unknown) => decodeReadResponse("get_ppl_offer_comparison", value),
    mutate: addComparisonItemExtra,
  },
  ...(
    [
      "stale-head-error.json",
      "policy-inactive-error.json",
      "unknown-field-error.json",
      "payload-limit-error.json",
    ] as const
  ).map((name) => ({
    name,
    decode: (value: unknown) => decodePostgrestError(value),
    mutate: addErrorDetailsExtra,
  })),
];

describe("frozen PPL golden contract", () => {
  it("keeps an exact closed fixture inventory", () => {
    expect(readdirSync(FIXTURE_ROOT).sort()).toEqual([...EXPECTED_FIXTURES]);
  });

  it("decodes every canonical fixture through the reviewed Task 5 decoders", () => {
    for (const item of cases) expect(() => item.decode(fixture(item.name))).not.toThrow();
  });

  it("maps the four canonical expected errors to fixed code, copy, and path", () => {
    const expected = [
      ["stale-head-error.json", "PPL_STALE_HEAD", "/expected_head_id"],
      ["policy-inactive-error.json", "PPL_POLICY_INACTIVE", null],
      ["unknown-field-error.json", "PPL_UNKNOWN_FIELD", "/body/extra"],
      ["payload-limit-error.json", "PPL_PAYLOAD_LIMIT", "/body/option_key"],
    ] as const;

    for (const [name, code, path] of expected) {
      const canonical = fixture(name);
      assertFrozenErrorCopy(canonical, code, path);
      const drifted = exactRecord(structuredClone(canonical));
      if (typeof drifted.details !== "string") throw new Error("error details must be text");
      const driftedDetails = exactRecord(JSON.parse(drifted.details));
      driftedDetails.message_ko = "합성 드리프트";
      drifted.details = JSON.stringify(driftedDetails);
      expect(() => assertFrozenErrorCopy(drifted, code, path)).toThrow();
      const decoded = decodePostgrestError(canonical);
      expect(decoded).toMatchObject({
        name: "PplExpectedError",
        code,
        message: EXPECTED_ERROR_MESSAGES[code],
        path,
      });
    }
  });

  it("rejects one unknown nested key in every fixture", () => {
    for (const item of cases) {
      expect(() => item.decode(item.mutate(fixture(item.name))), item.name).toThrow(
        WireContractError,
      );
    }
  });
});
