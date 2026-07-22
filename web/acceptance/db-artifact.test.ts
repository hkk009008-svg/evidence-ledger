import { readFileSync, realpathSync } from "node:fs";
import { dirname, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { decodeReadResponse } from "../src/api/decoders";

const WEB_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const REPO_ROOT = resolve(WEB_ROOT, "..");
const LEXICAL_ROOT = resolve(REPO_ROOT, ".superpowers/sdd/ppl-offer-decision-m1");

function resolveAcceptanceRoot(
  marker: string | undefined,
  resolvePath: (path: string) => string = realpathSync,
): string | null {
  if (marker !== "1") return null;
  const physicalRoot = resolvePath(LEXICAL_ROOT);
  if (physicalRoot !== LEXICAL_ROOT) {
    throw new Error("acceptance scratch root must not be a symlink");
  }
  return physicalRoot;
}

function exactObject(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("acceptance artifact must be an object");
  }
  return value as Record<string, unknown>;
}

describe("database-to-web PPL contract", () => {
  it("reads the synthetic comparison only in the dedicated acceptance run", () => {
    const marker = process.env.PPL_TASK6_ACCEPTANCE;
    if (marker !== "1") {
      let resolvedScratch = false;
      expect(resolveAcceptanceRoot(marker, () => {
        resolvedScratch = true;
        throw new Error("default collection must not resolve acceptance scratch");
      })).toBeNull();
      expect(resolvedScratch).toBe(false);
      expect(() => resolveAcceptanceRoot("1", () => "/tmp/outside")).toThrow(
        "acceptance scratch root must not be a symlink",
      );
      expect(process.env.PPL_E2E_INPUT).toBeUndefined();
      return;
    }
    const allowedRoot = resolveAcceptanceRoot(marker);
    if (allowedRoot === null) throw new Error("acceptance scratch is unavailable");
    const configured = process.env.PPL_E2E_INPUT;
    if (configured === undefined || !configured.startsWith("/")) {
      throw new Error("PPL_E2E_INPUT must be an absolute path");
    }
    const lexicalInput = resolve(configured);
    if (
      lexicalInput !== configured
      || !lexicalInput.startsWith(`${LEXICAL_ROOT}${sep}`)
    ) {
      throw new Error("PPL_E2E_INPUT is outside ignored acceptance scratch");
    }
    const input = realpathSync(lexicalInput);
    if (!input.startsWith(`${allowedRoot}${sep}`)) {
      throw new Error("PPL_E2E_INPUT is outside ignored acceptance scratch");
    }
    const artifact = exactObject(JSON.parse(readFileSync(input, "utf8")));
    expect(Object.keys(artifact).sort()).toEqual([
      "artifact_schema_version",
      "comparison_response",
      "contract_version",
      "source",
    ]);
    expect(artifact.artifact_schema_version).toBe(1);
    expect(artifact.contract_version).toBe("ppl-offer-api-v1");
    expect(artifact.source).toBe("synthetic_db_e2e");
    const decoded = decodeReadResponse(
      "get_ppl_offer_comparison",
      artifact.comparison_response,
    );
    expect(decoded.schema_version).toBe(1);
    expect(decoded.warnings).toEqual([]);
  });
});
