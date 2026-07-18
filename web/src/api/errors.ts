export const EXPECTED_ERROR_MESSAGES = {
  PPL_SCHEMA_UNSUPPORTED: "지원하지 않는 요청 형식입니다.",
  PPL_NOT_MEMBER: "이 기능을 사용할 권한이 없습니다.",
  PPL_NOT_OWNER: "소유자 권한이 필요합니다.",
  PPL_UNKNOWN_FIELD: "허용되지 않은 필드입니다.",
  PPL_FORBIDDEN_FIELD: "서버가 관리하는 필드는 보낼 수 없습니다.",
  PPL_INVALID_TYPE: "입력 형식이 올바르지 않습니다.",
  PPL_INVALID_ENUM: "허용되지 않은 값입니다.",
  PPL_DUPLICATE_KEY: "중복된 항목이 있습니다.",
  PPL_DIGEST_MISMATCH: "승인 대상의 무결성 값이 일치하지 않습니다.",
  PPL_SCOPE_MISMATCH: "선택한 항목의 범위가 일치하지 않습니다.",
  PPL_INCOMPATIBLE_ACTION: "계산 결과와 호환되지 않는 결정입니다.",
  PPL_INVALID_CURSOR: "목록 위치가 유효하지 않습니다. 처음부터 다시 불러와 주세요.",
  PPL_IDEMPOTENCY_CONFLICT: "같은 요청 번호에 다른 내용이 사용되었습니다.",
  PPL_STALE_HEAD: "최신 개정본이 바뀌었습니다. 다시 확인해 주세요.",
  PPL_STALE_EVALUATION: "평가 기준이 바뀌었습니다. 다시 평가해 주세요.",
  PPL_POLICY_INACTIVE: "소유자 확정 정책이 아직 활성화되지 않았습니다.",
  PPL_INVALID_VAT: "부가세 입력이 서로 일치하지 않습니다.",
  PPL_INVALID_SCENARIO: "시나리오 입력이 정책 형식과 일치하지 않습니다.",
  PPL_MISSING_INFO: "결정에 필요한 정보가 부족합니다.",
  PPL_HARD_CONSTRAINT: "필수 조건을 충족하지 못했습니다.",
  PPL_BUDGET_EXCEEDED: "확정 시점의 예산을 초과했습니다.",
  PPL_PAYLOAD_LIMIT: "허용된 항목 수를 초과했습니다.",
  PPL_NOT_FOUND: "요청한 항목을 찾을 수 없습니다.",
  PPL_INVALID_TRANSITION: "현재 상태에서는 이 작업을 수행할 수 없습니다.",
  PPL_IMPORT_NOT_APPROVED: "승인된 가져오기 자료가 아닙니다.",
  PPL_INTERNAL: "내부 오류가 발생했습니다.",
} as const;

export type PplErrorCode = keyof typeof EXPECTED_ERROR_MESSAGES;

export class WireContractError extends Error {
  constructor() {
    super("응답 형식이 올바르지 않습니다.");
    this.name = "WireContractError";
  }
}

export class PplExpectedError extends Error {
  readonly code: PplErrorCode;
  readonly path: string | null;

  constructor(code: PplErrorCode, path: string | null) {
    super(EXPECTED_ERROR_MESSAGES[code]);
    this.name = "PplExpectedError";
    this.code = code;
    this.path = path;
  }
}

export class PplInternalError extends Error {
  constructor() {
    super("내부 오류가 발생했습니다.");
    this.name = "PplInternalError";
  }
}
