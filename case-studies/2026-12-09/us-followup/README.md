# 미국 제품 케이스 스터디 · 2026-12-09

현재 공개 DailyMed 레이블 8개를 조회해 **7개 지원 레이블·14개 독립 NDC 제품**과
Paxlovid 키트의 미지원 처리를 확인했습니다. 성분 수치 **162행**을 XML과 대조했고,
14개 품목 각각의 저장·JSON 복원, 대표 7개 품목 혼합 지갑을 검증했습니다.

[4쪽 PDF 보고서](../../../output/pdf/medilens-us-case-study-2026-12-09.pdf)에서 제품별
NDC·함량·투여 경로, 기능별 검사 방법, 원문 링크와 SHA-256을 볼 수 있습니다.

## 개선 사항

- 실제 Metoprolol·Tacrolimus·Docetaxel 레이블의 하위 적응증·환자군·병용요법 조건 보존.
- 합성 충돌 사례에서 포장 스캔의 동일 NDC 덮어쓰기 방지. 반환 SPL과 페이지 완전성 검증.
- 백업의 국가·set ID·NDC·포장 NDC·근거 출처 결합 검증. 이전 예시 데이터와 호환.
- 잘못된 출처 URL의 활동 화면 중단 방지, 음식 원문 개행과 미확인 함량 상태 유지.
- 키트 미지원은 조회 장애와 구분하고 정확한 선택 레이블 원문으로 안내.

## 확인 방법과 결과

- 웹 전체: `python -m pytest -q tests/` → **378 passed, 264 subtests passed**.
- [공식 자료 감사](live/README.md): 실제 조회 → 캡처 원문 재실행.
- [공통 기능 검사](pharmacy/AUDIT.md): 지갑·케어·음식·탐험·비교·도감·퀴즈·질문·백업.
- [포장 스캔 검사](scan/audit.json): 실제 NDC `82725-1202-1`와 합성 경계 사례.
- [브라우저 확인](browser-observations.json): 실제 Allegra 검색·선택·지갑·도감·질문·백업 다운로드,
  삭제/되돌리기 및 390×844 화면.
- [최종 검사 기록](test-validation.json), [수집 결과](live/FINAL_VALIDATION.json).

검사 결과는 자료 보존과 앱 동작에 대한 것입니다. DailyMed 공개 SPL은 미국 전체
허가·유통 품목이나 FDA 승인 판정을 뜻하지 않습니다. [DailyMed 범위](https://dailymed.nlm.nih.gov/dailymed/about-dailymed.cfm)와
[공식 검색 API](https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_api.cfm)를 참고하세요.

물리 iPhone·Android 카메라 촬영은 수행하지 않았습니다. 기존 100개·1.5MB 지갑 한도를
유지하며, 긴 원문을 가진 모든 변형을 넣는 이번 순서에서는 12개 이후 다음 저장이
거절됩니다. 기존 자료는 변하지 않고 원문도 잘리지 않습니다. 대표 7품목은 580,037 bytes로 통과했습니다.
