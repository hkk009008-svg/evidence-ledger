export function formatKrw(value: string): string {
  const negative = value.startsWith("-");
  const unsigned = negative ? value.slice(1) : value;
  const [integer = "0", fraction] = unsigned.split(".");
  const groups: string[] = [];
  for (let end = integer.length; end > 0; end -= 3) {
    const start = end > 3 ? end - 3 : 0;
    groups.unshift(integer.slice(start, end));
  }
  const rendered = (negative ? "-" : "") + "₩" + groups.join(",");
  return fraction === undefined ? rendered : rendered + "." + fraction;
}

export function formatNullableKrw(value: string | null): string {
  return value === null ? "정보 없음" : formatKrw(value);
}

export function formatUtc(value: string | null): string {
  return value === null ? "정보 없음" : value.replace("T", " ").replace("Z", " UTC");
}
