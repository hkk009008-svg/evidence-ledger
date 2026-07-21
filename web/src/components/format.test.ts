import { describe, expect, it } from "vitest";

import { formatKrw, formatNullableKrw } from "./format";

describe("formatKrw", () => {
  it("groups canonical decimal strings without losing unsafe-sized digits", () => {
    expect(formatKrw("12345678901234567890.50")).toBe("₩12,345,678,901,234,567,890.50");
    expect(formatKrw("-98765432109876543210.125")).toBe("-₩98,765,432,109,876,543,210.125");
  });

  it("preserves zero and renders absent server values explicitly", () => {
    expect(formatKrw("0")).toBe("₩0");
    expect(formatNullableKrw(null)).toBe("정보 없음");
  });
});
