import { WireContractError } from "./errors";

export type Decoder<T> = (value: unknown) => T;
export type Decoded<S extends Record<string, Decoder<unknown>>> = { [K in keyof S]: ReturnType<S[K]> };

export function failWire(): never {
  throw new WireContractError();
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) && Object.getPrototypeOf(value) === Object.prototype;
}

export function exactObject<S extends Record<string, Decoder<unknown>>>(schema: S): Decoder<Decoded<S>> {
  const expected = Object.keys(schema).sort();
  return (value: unknown) => {
    if (!isRecord(value) || Object.keys(value).sort().join("\0") !== expected.join("\0")) failWire();
    const result: Record<string, unknown> = {};
    for (const key of expected) {
      const decoder = schema[key];
      if (!decoder) failWire();
      result[key] = decoder(value[key]);
    }
    return result as Decoded<S>;
  };
}

export function arrayOf<T>(decoder: Decoder<T>, minimum = 0, maximum = Number.MAX_SAFE_INTEGER): Decoder<T[]> {
  return (value: unknown) => {
    if (!Array.isArray(value) || value.length < minimum || value.length > maximum) failWire();
    return value.map(decoder);
  };
}

export function nullable<T>(decoder: Decoder<T>): Decoder<T | null> {
  return (value: unknown) => value === null ? null : decoder(value);
}

export function literal<const T extends string | number | boolean | null>(expected: T): Decoder<T> {
  return (value: unknown) => value === expected ? expected : failWire();
}

export function oneOf<const T extends readonly string[]>(values: T): Decoder<T[number]> {
  const allowed = new Set<string>(values);
  return (value: unknown) => typeof value === "string" && allowed.has(value) ? value as T[number] : failWire();
}

export const bool: Decoder<boolean> = (value) => typeof value === "boolean" ? value : failWire();
export const stringValue: Decoder<string> = (value) => typeof value === "string" ? value : failWire();

export function sortedUnique<T extends string | number>(decoder: Decoder<T>, minimum = 0, maximum = Number.MAX_SAFE_INTEGER): Decoder<T[]> {
  return (value: unknown) => {
    const items = arrayOf(decoder, minimum, maximum)(value);
    for (let index = 1; index < items.length; index += 1) {
      const previous = items[index - 1];
      const current = items[index];
      if (previous === undefined || current === undefined || (typeof previous === "number" && typeof current === "number" ? previous >= current : String(previous) >= String(current))) failWire();
    }
    return items;
  };
}

export function jsonPointer(value: unknown): string {
  if (typeof value !== "string" || !/^\/(?:[^~/]|~[01])*(?:\/(?:[^~/]|~[01])*)*$/.test(value)) failWire();
  return value;
}
