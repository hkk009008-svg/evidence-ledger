import { describe, expect, it } from "vitest";

import {
  actionCopy,
  evidenceDispositionCopy,
  evidenceGradeCopy,
  historyKindCopy,
  integrationLevelCopy,
  metricCodeCopy,
  offerStateCopy,
  placementModeCopy,
  pplModeCopy,
  reasonCodeCopy,
} from "./selling-copy";

describe("selling decision Korean presentation copy", () => {
  it("maps every server action and lifecycle state exhaustively", () => {
    expect(actionCopy("BUY")).toBe("진행 권고");
    expect(actionCopy("NEGOTIATE")).toBe("조건 협상");
    expect(actionCopy("TEST")).toBe("시험 진행");
    expect(actionCopy("NEEDS_INFO")).toBe("정보 필요");
    expect(actionCopy("SKIP")).toBe("진행하지 않음");
    expect(offerStateCopy("draft")).toBe("작성 중");
    expect(offerStateCopy("confirmed")).toBe("조건 확인됨");
    expect(offerStateCopy("withdrawn")).toBe("철회됨");
    expect(offerStateCopy("expired")).toBe("만료됨");
  });

  it("maps evidence, history, PPL, placement, and integration vocabulary", () => {
    expect(evidenceGradeCopy("verified_source")).toBe("출처 검증");
    expect(evidenceGradeCopy("owner_confirmed")).toBe("소유자 확인");
    expect(evidenceGradeCopy("descriptive_only")).toBe("설명 전용");
    expect(evidenceGradeCopy("incomplete")).toBe("정보 미완성");
    expect(evidenceDispositionCopy("included")).toBe("포함");
    expect(evidenceDispositionCopy("excluded")).toBe("제외");
    expect(historyKindCopy("selling_case")).toBe("판매 판단");
    expect(historyKindCopy("hs_offer")).toBe("홈쇼핑 제안");
    expect(historyKindCopy("candidate_links")).toBe("후보 연결");
    expect(historyKindCopy("scenario")).toBe("시나리오");
    expect(historyKindCopy("evaluation")).toBe("평가");
    expect(historyKindCopy("owner_decision")).toBe("소유자 의향");
    expect(pplModeCopy("ppl")).toBe("PPL 포함");
    expect(pplModeCopy("no_ppl")).toBe("PPL 없음");
    expect(placementModeCopy("studio")).toBe("스튜디오");
    expect(placementModeCopy("prerecorded")).toBe("사전 녹화");
    expect(placementModeCopy("live_remote")).toBe("원격 생방송");
    expect(placementModeCopy("package")).toBe("패키지");
    expect(placementModeCopy("other")).toBe("기타");
    expect(integrationLevelCopy("mention")).toBe("언급");
    expect(integrationLevelCopy("close_up")).toBe("클로즈업");
    expect(integrationLevelCopy("demonstration")).toBe("시연");
    expect(integrationLevelCopy("storyline")).toBe("스토리");
    expect(integrationLevelCopy("other")).toBe("기타");
  });

  it("keeps unknown technical codes neutral in primary copy", () => {
    expect(metricCodeCopy("sales")).toBe("매출");
    expect(metricCodeCopy("future_metric_code")).toBe("서버 요구 지표");
    expect(reasonCodeCopy("no_ppl_baseline")).toBe("PPL 없이 비교한 기준안");
    expect(reasonCodeCopy("future_server_code")).toBe("기술 정보에서 확인");
  });
});
