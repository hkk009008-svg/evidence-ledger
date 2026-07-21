import type { OwnerSettingFieldCode, OwnerSettingsDraftState } from "../../domain/owner-settings-wire";

export type OwnerSettingGroup = "재무 공식" | "위험·행동 정책";

export interface OwnerSettingCopy {
  readonly label: string;
  readonly group: OwnerSettingGroup;
  readonly unit: "비율" | "KRW";
  readonly help: string;
}

export const OWNER_SETTING_COPY: Record<OwnerSettingFieldCode, OwnerSettingCopy> = {
  linear_rate_regular: {
    label: "정률 수수료율",
    group: "재무 공식",
    unit: "비율",
    help: "계약서 또는 정산 조건에서 확인해 입력하세요.",
  },
  linear_rate_half_special: {
    label: "반특 수수료율",
    group: "재무 공식",
    unit: "비율",
    help: "반특 계약의 정산 조건에서 확인해 입력하세요.",
  },
  linear_rate_full_special: {
    label: "완특 수수료율",
    group: "재무 공식",
    unit: "비율",
    help: "완특 계약의 정산 조건에서 확인해 입력하세요.",
  },
  linear_rate_direct_purchase: {
    label: "직매입 수수료율",
    group: "재무 공식",
    unit: "비율",
    help: "직매입 계약의 정산 조건에서 확인해 입력하세요.",
  },
  linear_rate_half_split: {
    label: "반반특 수수료율",
    group: "재무 공식",
    unit: "비율",
    help: "반반특 계약의 정산 조건에서 확인해 입력하세요.",
  },
  choice_set_budget_krw: {
    label: "선택 세트 예산",
    group: "위험·행동 정책",
    unit: "KRW",
    help: "이번 선택 세트에 승인한 예산 한도를 확인해 입력하세요.",
  },
  monthly_budget_krw: {
    label: "월간 PPL 예산",
    group: "위험·행동 정책",
    unit: "KRW",
    help: "해당 월에 승인한 PPL 예산 한도를 확인해 입력하세요.",
  },
  downside_limit_krw: {
    label: "하방 손실 한도",
    group: "위험·행동 정책",
    unit: "KRW",
    help: "소유자가 승인한 하방 손실 한도를 확인해 입력하세요.",
  },
  experimental_budget_krw: {
    label: "실험 예산",
    group: "위험·행동 정책",
    unit: "KRW",
    help: "시험 실행에 별도로 승인한 예산 한도를 확인해 입력하세요.",
  },
  risk_reserve_krw: {
    label: "위험 준비금",
    group: "위험·행동 정책",
    unit: "KRW",
    help: "위험 대응을 위해 승인한 준비금 한도를 확인해 입력하세요.",
  },
};

export const DRAFT_STATE_COPY: Record<OwnerSettingsDraftState, string> = {
  incomplete: "미완료",
  complete: "검토 준비",
  reviewed: "검토됨",
};

export function fieldStateCopy(state: "unanswered" | "unknown" | "value"): string {
  if (state === "value") return "입력됨";
  if (state === "unknown") return "아직 모름";
  return "입력 필요";
}
