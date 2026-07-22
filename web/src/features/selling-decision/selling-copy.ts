export type SellingAction = "BUY" | "NEGOTIATE" | "TEST" | "NEEDS_INFO" | "SKIP";
export type OfferState = "draft" | "confirmed" | "withdrawn" | "expired";
export type EvidenceGrade = "verified_source" | "owner_confirmed" | "descriptive_only" | "incomplete";
export type EvidenceDisposition = "included" | "excluded";
export type HistoryKind = "selling_case" | "hs_offer" | "candidate_links" | "scenario" | "evaluation" | "owner_decision";
export type PplMode = "ppl" | "no_ppl";
export type PlacementMode = "studio" | "prerecorded" | "live_remote" | "package" | "other";
export type IntegrationLevel = "mention" | "close_up" | "demonstration" | "storyline" | "other";

function assertNever(value: never): never {
  throw new Error(`처리하지 않은 표시 값: ${String(value)}`);
}

export function actionCopy(value: SellingAction): string {
  switch (value) {
    case "BUY": return "진행 권고";
    case "NEGOTIATE": return "조건 협상";
    case "TEST": return "시험 진행";
    case "NEEDS_INFO": return "정보 필요";
    case "SKIP": return "진행하지 않음";
    default: return assertNever(value);
  }
}

export function offerStateCopy(value: OfferState): string {
  switch (value) {
    case "draft": return "작성 중";
    case "confirmed": return "조건 확인됨";
    case "withdrawn": return "철회됨";
    case "expired": return "만료됨";
    default: return assertNever(value);
  }
}

export function evidenceGradeCopy(value: EvidenceGrade): string {
  switch (value) {
    case "verified_source": return "출처 검증";
    case "owner_confirmed": return "소유자 확인";
    case "descriptive_only": return "설명 전용";
    case "incomplete": return "정보 미완성";
    default: return assertNever(value);
  }
}

export function evidenceDispositionCopy(value: EvidenceDisposition): string {
  switch (value) {
    case "included": return "포함";
    case "excluded": return "제외";
    default: return assertNever(value);
  }
}

export function historyKindCopy(value: HistoryKind): string {
  switch (value) {
    case "selling_case": return "판매 판단";
    case "hs_offer": return "홈쇼핑 제안";
    case "candidate_links": return "후보 연결";
    case "scenario": return "시나리오";
    case "evaluation": return "평가";
    case "owner_decision": return "소유자 의향";
    default: return assertNever(value);
  }
}

export function pplModeCopy(value: PplMode): string {
  switch (value) {
    case "ppl": return "PPL 포함";
    case "no_ppl": return "PPL 없음";
    default: return assertNever(value);
  }
}

export function placementModeCopy(value: PlacementMode): string {
  switch (value) {
    case "studio": return "스튜디오";
    case "prerecorded": return "사전 녹화";
    case "live_remote": return "원격 생방송";
    case "package": return "패키지";
    case "other": return "기타";
    default: return assertNever(value);
  }
}

export function integrationLevelCopy(value: IntegrationLevel): string {
  switch (value) {
    case "mention": return "언급";
    case "close_up": return "클로즈업";
    case "demonstration": return "시연";
    case "storyline": return "스토리";
    case "other": return "기타";
    default: return assertNever(value);
  }
}

const REASON_COPY: Readonly<Record<string, string>> = {
  no_ppl_baseline: "PPL 없이 비교한 기준안",
  calculation_available: "계산 가능",
  policy_inactive: "활성 정책 없음",
  missing_critical_term: "필수 조건 누락",
  hard_constraint_failed: "필수 제약 불충족",
  hard_constraint_unknown: "필수 제약 미확인",
  quote_above_ceiling: "견적 상한 초과",
  choice_budget_exceeded: "선택 세트 예산 초과",
  monthly_budget_exceeded: "월간 예산 초과",
  downside_cap_exceeded: "하방 손실 한도 초과",
  historical_shadow_only: "과거 정보는 설명 전용",
};

const METRIC_COPY: Readonly<Record<string, string>> = {
  sales: "매출",
  settled_sales: "정산 매출",
  incremental_settled_sales: "증분 정산 매출",
  contribution: "기여금",
  incremental_campaign_contribution_krw: "증분 캠페인 기여금",
};

export function metricCodeCopy(value: string): string {
  return METRIC_COPY[value] ?? "서버 요구 지표";
}

export function reasonCodeCopy(value: string): string {
  return REASON_COPY[value] ?? "기술 정보에서 확인";
}

export function formatKoreanDateTime(value: string): string {
  return new Intl.DateTimeFormat("ko-KR", {
    timeZone: "Asia/Seoul",
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}
