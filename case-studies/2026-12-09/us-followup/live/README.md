# 미국 공식 SPL 실물 감사

공식 DailyMed API를 동시 최대 2개 요청으로 조회했다. 원문 관측 시각은 XML별 `.xml.source.json`에 UTC로 기록했다(2026-12-10 02:20:59–02:22:49 UTC). 검색 후보에서 정확한 set ID를 선택한 뒤 `medilens_us.load_products`로 독립 NDC 제품을 열었다. 수정 후에는 같은 캡처 원문으로 재검증하여 조회 중 라벨 버전 변화의 영향을 배제했다.

**결과: 지원 라벨 7개, 독립 제품 14개, 원문 성분 수치 162행 검증 통과.** 모든 제품을 각각 `valid_wallet → save_product → JSON export → valid_wallet restore`로 검증했다. 서로 다른 제형·경로의 대표 7제품을 함께 저장·복원한 지갑은 580,037bytes다. PAXLOVID KIT는 12개 PART 제품을 한 약으로 합치지 않고 변환을 중단했다.

| 실제 선택한 라벨 | 제품 NDC | 제형·경로 | 공식 기재 분량 | 첨가제 분량 상태 | 박스경고 |
|---|---|---|---|---|---|
| [Tylenol Extra Strength](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=103d109d-f520-409c-8da2-eb6b0fbec891) | 50580-937 | film-coated tablet · oral | acetaminophen 500mg/1unit | 12개 미공개 | 해당 코드 원문 0개 |
| [Childrens Tylenol](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=3162733b-9382-39f1-e063-6294a90ac420) | 50580-139 | suspension · oral | acetaminophen 160mg/5mL | 10개 미공개 | 해당 코드 원문 0개 |
| [Metoprolol succinate ER](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=aec38606-2009-4933-b9d7-5031be85e898) | 62207-140/141/142/143 | extended-release tablet · oral | 25/50/100/200mg per1unit; **METOPROLOL TARTRATE 기준** | 각 12개 미공개 | 해당 코드 원문 0개 |
| [Tacrolimus capsules](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=34ec4989-6933-4237-ae1e-50a0cb90a2fe) | 60429-377/378/379 | capsule · oral | 0.5/1/5mg per1unit; **TACROLIMUS ANHYDROUS 기준** | 18/18/19개 미공개 | 1개 원문 보존 |
| [Tacrolimus ointment](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=43b38551-6c5e-48a4-a453-9286f1c16b34) | 21922-011 | ointment · topical | 1mg/1g; **TACROLIMUS ANHYDROUS 기준** | 5개 미공개 | 1개 원문 보존 |
| [Docetaxel](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=6b9999bb-869e-4d25-838c-23c3ab280044) | 0409-4235/5068/0365 | injection, solution · intravenous | 20mg/1mL; **DOCETAXEL ANHYDROUS 기준** | 각 3개 공식 기재: polysorbate80 520mg/mL, citric acid monohydrate7mg/mL, alcohol395mg/mL | 1개 원문 보존 |
| [Pred Forte](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=00a5aa88-e361-4ea7-8922-530c738b726e) | 11980-180 | suspension/drops · ophthalmic | prednisolone acetate10mg/1mL | 9개 미공개 | 해당 코드 원문 0개 |
| [PAXLOVID KIT](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8a99d6d6-fd9e-45bb-b1bf-48c7f761232a) | 독립 제품으로 변환하지 않음 | KIT, PART12개 | 합산·추정하지 않음 | 변환 중단 | 원문 조회 유지 |

박스경고 수는 이 캡처 SPL의 코드34066-1 본문 수다. 0개는 제품의 안전성이나 다른 버전·다른 라벨의 경고 부재를 판정한 값이 아니다. 다제품 라벨의 안전성 섹션은 label-wide 범위를 유지한다.

## 확인하여 고친 문제

P1: 적응증 부모(34067-9)에 직접 본문이 없거나 빈 본문이고 하위 섹션(42229-5)에 실제 문장이 있는 Rx SPL에서 적응증이 빠졌다. 실제 metoprolol(3개 하위 섹션), tacrolimus capsule(1개), docetaxel(5개)에서 재현했다. `medilens_us.py`가 부모 코드 또는 `parent_codes`의34067-9에 해당하는 **모든 본문과 제목을 원문 그대로** 수집하도록 수정했다. 환자군·기존 치료 실패·병용요법 조건을 보존하며 문장 축약이나 수치 환산은 하지 않는다. 부모의 직접 본문과 자식 본문이 함께 존재해도 모두 유지한다.

`tests/test_medilens_us.py`에는 실제 Rx 하위 적응증·병용요법 조건, 액상/외용/점안/주사의 정확한 분모, docetaxel의 실제 첨가제 정량, 저장 왕복 회귀를 추가했다. KIT를 읽었으나 지원 구조가 없을 때는 `UnsupportedProductStructure`로 구분하며 조회 장애와 혼동하지 않는다. 잘못된 응답 구조는 일반 `USUnavailable`을 유지한다. US adapter/composition/label-safety 관련 **59 tests +28 subtests 통과**.

## 검색·저장 한계

- `Children's Tylenol`은 현재 API에서0건, 공식 라벨 표기인 `Childrens Tylenol`로 재검색하면 후보가 나온다. 최초 후보에는 감기 복합제가 있어 이름만 보고 선택하지 않고 단일 acetaminophen suspension의 set ID를 명시적으로 골랐다. 자동 대체나 강도 추정은 하지 않았다.
- 이 실제 표본에서는 불완전한 분모/불명 기준을 포함한 구조화 분량은 없었다. 기존 통제 회귀는 이 경우 `amount=None`, `amountStatus=unavailable`, 원래 quantity/note 보존을 검증한다. 미공개 첨가제를0으로 바꾸지 않는다.
- 14개 변형 제품을 모두 한 지갑에 넣는 추가 검사에서는 12개 다음 docetaxel0409-0365 저장 때 기존1.5MB 제한으로 `Wallet storage is full`이 발생했다. 각 제품과 대표7제품의 저장은 정상이며, 용량 제한이100개 항목 제한보다 먼저 적용될 수 있다.
- [DailyMed 공식 API 계약](https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_api.cfm)의 drug_name/name_type/page 메타데이터를 사용한다. 공개 SPL 검색 범위이며 미국 전체 허가·유통 데이터베이스나 FDA 승인 판정이 아니다.

## 증거 파일

- `AUDIT_MANIFEST.json`: 8개 사례, set ID/NDC/제형/경로/강도/전체 성분 선언·분모·기준/첨가제 상태/박스경고/적응증 원문 길이/원문 섹션 수/저장 왕복.
- `FINAL_VALIDATION.json`: 최종7/14/162 요약과 혼합 지갑·용량 제한 결과.
- 각 `*-audit.json`, `*.xml.source.json`: 사례별 상세, 원문 URL/관측 시각/bytes/SHA256.
- `*-candidates.json`, `children-tylenol-candidates-requery.json`, `SEARCH_MANIFEST.json`: 실제 검색 후보와 페이지 메타데이터.
- `search_live.py`, `audit_live.py`, `revalidate_captured.py`: 재현 스크립트. 실행 경로는 현재 작업공간 및 `/tmp/us-followup-data` 기준이다.
- 전체 캡처 XML·실제 어댑터 Product·지갑 JSON은 `/tmp/us-followup-data/`에 유지한다. 신규 회귀용 원문4개와 각 출처 메타데이터는 `tests/fixtures/medilens_us_followup/`에 보존했다. 기존 metoprolol/tacrolimus fixture도 동일 구조의 전체 원문을 유지한다.
