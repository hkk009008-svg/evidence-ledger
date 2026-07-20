import { describe, expect, it } from "vitest";

import {
  canonicalDate,
  canonicalDecimal,
  canonicalUuid,
  keyString,
  krwMoney,
  positiveId,
  sha256,
  text,
  utcTimestamp,
} from "./primitives";

describe("wire primitives", () => {
  it("accepts only positive safe integer IDs", () => {
    expect(positiveId(1)).toBe(1);
    for (const value of [0, -1, 1.5, 9_007_199_254_740_992, "1", null]) {
      expect(() => positiveId(value)).toThrow();
    }
  });

  it("accepts canonical decimal strings without numeric conversion", () => {
    for (const value of ["0", "12", "-12", "0.25", "-0.25"]) {
      expect(canonicalDecimal(value)).toBe(value);
    }
    for (const value of [0, "01", "+1", "1e3", " 1", "1 ", "-0", "-0.0", "NaN"]) {
      expect(() => canonicalDecimal(value)).toThrow();
    }
  });

  it("validates zero-fraction nonnegative KRW strings", () => {
    expect(krwMoney("0")).toBe("0");
    expect(krwMoney("999999999999999999")).toBe("999999999999999999");
    for (const value of ["-1", "1.0", "1000000000000000000", 1]) {
      expect(() => krwMoney(value)).toThrow();
    }
  });

  it("validates canonical date, UTC, SHA, UUID, and key forms", () => {
    expect(canonicalDate("2026-02-28")).toBe("2026-02-28");
    expect(utcTimestamp("2026-01-02T03:04:05.123Z")).toBe("2026-01-02T03:04:05.123Z");
    expect(sha256("a".repeat(64))).toBe("a".repeat(64));
    expect(canonicalUuid("11111111-1111-4111-8111-111111111111")).toBe("11111111-1111-4111-8111-111111111111");
    expect(keyString("synthetic_key-1")).toBe("synthetic_key-1");

    for (const value of ["2026-02-30", "2026-2-01"]) expect(() => canonicalDate(value)).toThrow();
    expect(utcTimestamp("2024-02-29T23:59:59.123456Z")).toBe("2024-02-29T23:59:59.123456Z");
    for (const value of ["2026-01-02T03:04:05+09:00", "2026-01-02 03:04:05Z", "2026-02-29T03:04:05Z", "2026-04-31T03:04:05Z"]) expect(() => utcTimestamp(value)).toThrow();
    expect(() => sha256("A".repeat(64))).toThrow();
    expect(() => canonicalUuid("11111111-1111-4111-8111-11111111111A")).toThrow();
    expect(() => keyString(" Synthetic")).toThrow();
  });

  it("counts text limits by Unicode scalar and rejects invalid scalar strings", () => {
    const astralMax = "😀".repeat(120);
    expect(text(astralMax, 120)).toBe(astralMax);
    expect(() => text(`${astralMax}😀`, 120)).toThrow();
    expect(() => text("\ud800", 120)).toThrow();
    expect(() => text("\udc00", 120)).toThrow();
  });
});
