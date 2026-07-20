import { WireContractError } from "../api/errors";

declare const positiveIdBrand: unique symbol;
declare const decimalBrand: unique symbol;
declare const uuidBrand: unique symbol;
declare const utcBrand: unique symbol;
declare const dateBrand: unique symbol;
declare const shaBrand: unique symbol;
declare const keyBrand: unique symbol;

export type PositiveId = number & { readonly [positiveIdBrand]: true };
export type CanonicalDecimal = string & { readonly [decimalBrand]: true };
export type CanonicalUuid = string & { readonly [uuidBrand]: true };
export type UtcTimestamp = string & { readonly [utcBrand]: true };
export type CanonicalDate = string & { readonly [dateBrand]: true };
export type Sha256 = string & { readonly [shaBrand]: true };
export type KeyString = string & { readonly [keyBrand]: true };

function fail(): never {
  throw new WireContractError();
}

export function positiveId(value: unknown): PositiveId {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value <= 0) fail();
  return value as PositiveId;
}

export function nonnegativeInteger(value: unknown, maximum = Number.MAX_SAFE_INTEGER): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0 || value > maximum) fail();
  return value;
}

export function boundedInteger(value: unknown, minimum: number, maximum: number): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < minimum || value > maximum) fail();
  return value;
}

export function canonicalDecimal(value: unknown): CanonicalDecimal {
  if (typeof value !== "string" || !/^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/.test(value) || /^-0(?:\.0+)?$/.test(value)) fail();
  return value as CanonicalDecimal;
}

export function nonnegativeDecimal(value: unknown): CanonicalDecimal {
  const decoded = canonicalDecimal(value);
  if (decoded.startsWith("-")) fail();
  return decoded;
}

export function krwMoney(value: unknown): CanonicalDecimal {
  if (typeof value !== "string" || !/^(0|[1-9][0-9]{0,17})$/.test(value)) fail();
  return value as CanonicalDecimal;
}

export function canonicalUuid(value: unknown): CanonicalUuid {
  if (typeof value !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(value)) fail();
  return value as CanonicalUuid;
}

export function utcTimestamp(value: unknown): UtcTimestamp {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(value)) fail();
  canonicalDate(value.slice(0, 10));
  if (value.slice(11, 13) > "23" || value.slice(14, 16) > "59" || value.slice(17, 19) > "59") fail();
  return value as UtcTimestamp;
}

export function canonicalDate(value: unknown): CanonicalDate {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) fail();
  const [year, month, day] = value.split("-").map(Number);
  const check = new Date(Date.UTC(year ?? 0, (month ?? 1) - 1, day ?? 0));
  if (check.getUTCFullYear() !== year || check.getUTCMonth() + 1 !== month || check.getUTCDate() !== day) fail();
  return value as CanonicalDate;
}

export function sha256(value: unknown): Sha256 {
  if (typeof value !== "string" || !/^[0-9a-f]{64}$/.test(value)) fail();
  return value as Sha256;
}

export function keyString(value: unknown): KeyString {
  if (typeof value !== "string" || !/^[a-z][a-z0-9_-]{0,63}$/.test(value)) fail();
  return value as KeyString;
}

export function text(value: unknown, maximum: number, minimum = 1): string {
  if (typeof value !== "string" || value.includes("\0") || value.trim() !== value) fail();
  let scalarCount = 0;
  for (const scalar of value) {
    const codePoint = scalar.codePointAt(0);
    if (codePoint === undefined || (codePoint >= 0xd800 && codePoint <= 0xdfff)) fail();
    scalarCount += 1;
  }
  if (scalarCount < minimum || scalarCount > maximum) fail();
  return value;
}
