export const COMMISSION_MODELS = ["정률", "반특", "완특", "직매입", "반반특", "정액"] as const;
export type CommissionModel = typeof COMMISSION_MODELS[number];
export type CommissionEstimateScope = "product_channel_model" | "product_model" | "channel_model" | "model";

export interface CommissionEstimate {
  readonly selling_case_revision_id: number;
  readonly product_id: number;
  readonly channel_id: number;
  readonly commission_model: CommissionModel;
  readonly estimate_rate: string | null;
  readonly sample_count: number;
  readonly scope: CommissionEstimateScope | "no_sample" | "fixed_fee";
  readonly source_kind: "excel_import";
  readonly provenance_kind: "workbook_history_mean";
  readonly quote_status: "estimate_not_quote";
}

const DECIMAL = /^(?:0|[1-9]\d*)(?:\.\d+)?$/;

function canonicalDecimal(digits: string, fraction: string): string {
  const normalizedDigits = digits.replace(/^0+(?=\d)/, "");
  const normalizedFraction = fraction.replace(/0+$/, "");
  return normalizedFraction === "" ? normalizedDigits : `${normalizedDigits}.${normalizedFraction}`;
}

function shiftDecimal(value: string, places: number): string {
  const [whole = "0", fraction = ""] = value.split(".");
  let digits = `${whole}${fraction}`.replace(/^0+(?=\d)/, "");
  let scale = fraction.length - places;
  if (scale <= 0) return canonicalDecimal(`${digits}${"0".repeat(-scale)}`, "");
  digits = digits.padStart(scale + 1, "0");
  return canonicalDecimal(digits.slice(0, -scale), digits.slice(-scale));
}

export function percentageToDecimalRate(value: string): string {
  const trimmed = value.trim();
  if (!DECIMAL.test(trimmed)) throw new Error("수수료율은 0~100 사이의 퍼센트여야 합니다");
  const result = shiftDecimal(trimmed, -2);
  const numeric = Number(result);
  if (!Number.isFinite(numeric) || numeric < 0 || numeric > 1) throw new Error("수수료율은 0~100 사이의 퍼센트여야 합니다");
  return result;
}

export function decimalRateToPercentage(value: string): string {
  const trimmed = value.trim();
  if (!DECIMAL.test(trimmed)) throw new Error("수수료율 응답 단위가 올바르지 않습니다");
  const numeric = Number(trimmed);
  if (!Number.isFinite(numeric) || numeric < 0 || numeric > 1) throw new Error("수수료율 응답 단위가 올바르지 않습니다");
  return shiftDecimal(trimmed, 2);
}

export function estimateScopeLabel(scope: CommissionEstimateScope): string {
  return {
    product_channel_model: "상품·채널·모델",
    product_model: "상품·모델",
    channel_model: "채널·모델",
    model: "모델",
  }[scope];
}

export function commissionEstimateSourceRef(estimate: CommissionEstimate): string {
  if (estimate.estimate_rate === null || estimate.sample_count < 1 || estimate.scope === "no_sample" || estimate.scope === "fixed_fee") {
    throw new Error("저장할 수수료 추정치가 없습니다");
  }
  return `commission-estimate:v1:workbook_history_mean:${estimate.scope}:${estimate.sample_count}:${estimate.estimate_rate}`;
}

export function isCommissionEstimateSourceRef(value: string | null): boolean {
  return value !== null && /^commission-estimate:v1:workbook_history_mean:(?:product_channel_model|product_model|channel_model|model):[1-9]\d*:(?:0(?:\.\d+)?|1(?:\.0+)?)$/.test(value);
}
