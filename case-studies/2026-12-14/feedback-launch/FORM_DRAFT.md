# MediLENS published feedback form

Published on December 14, 2026. This file retains its original draft filename
but records the created form. The corresponding machine-readable specification
is [feedback-form-schema.json](feedback-form-schema.json).

- Title: **MediLENS 사용 피드백 | User Feedback**
- [Responder form](https://docs.google.com/forms/d/e/1FAIpQLScbc1iSQRIx77TzxiK28WFm-kilAWZSHKjYDxxLc5BYsHveFA/viewform)
- Form ID: `1_3KXYiQuxLSj0ZUPEBmdtioZqYpPra7DXrfCjkYC3PA`
- Theme color: `#286b53`

## Introduction and confirmation

MediLENS의 약 검색·성분 설명·주의사항 요약을 더 쉽게 개선하기 위한 짧은 설문입니다. 약 1분이 걸립니다.
이름·연락처·진단명·처방전 등 개인 건강정보는 입력하지 마세요.

Help improve medicine search, ingredient visuals and warning summaries in MediLENS. About 1 minute.
Please do not include names, contact details, diagnoses, prescriptions or personal health information.

Confirmation message:

피드백 감사합니다. 보내주신 의견은 MediLENS 개선에 활용됩니다.
Thank you. Your feedback will help improve MediLENS.

## Published questions

1. **어떤 피드백인가요? / Feedback type** — Required, multiple choice.
   Options: 오류 신고 / Bug report; 사용성 개선 / Usability; 정보·번역 수정 / Content or translation; 디자인·애니메이션 / Design or animation; 기능 제안 / Feature request; 기타 의견 / General feedback.
2. **어떤 기능을 사용했나요? (복수 선택) / Features used** — Required, checkboxes; multiple selections allowed.
   Options: 약 검색 / Medicine search; 성분·작용 / Ingredients & actions; 경고·주의 / Warnings & precautions; 비교·도감 / Compare & glossary; 나의 지갑 / My wallet; 기타 기능 / Other.
3. **어느 국가의 제품을 살펴봤나요? / Product market** — Optional, multiple choice.
   Options: 미국 / United States; 한국 / Korea; 두 국가 모두 / Both; 해당 없음 / Not applicable.
4. **MediLENS는 사용하기 쉬웠나요? / Ease of use** — Optional, linear scale 1–5.
   Endpoint labels: 매우 어려움 / Very difficult; 매우 쉬움 / Very easy.
5. **어떤 기기에서 사용했나요? / Device** — Optional, multiple choice.
   Options: 휴대전화 / Phone; 태블릿 / Tablet; 컴퓨터 / Computer; 기타 / Other.
6. **개선 의견 또는 오류 재현 방법 / Improvement details or steps to reproduce** — Optional paragraph.

## Verified settings

The form is published for anyone with its responder link. Email collection,
sign-in requirements, the one-response limit, quiz mode, question shuffling,
response editing and public response summaries are off. There are no file
uploads or contact fields. Editor access remains private. The default link to
submit another response is enabled.

These settings were inspected in Google Forms. The responder page title, all
six questions, required markers on the first two questions, checkbox selection,
scale and paragraph input were checked in the browser. A separate signed-out
or incognito session was not tested. No test response was submitted.

## Sidebar integration

Two native sidebar expanders appear after workspace navigation and before any
workspace returns, so both are available in the mobile, composition and safety
views. Their labels follow the selected Korean or English language.

- **개발자 / Developer** shows **Young Lee** and **ToxiGuard · MediLENS**.
  Its **개발자 GitHub / Developer on GitHub** button opens the
  [public developer profile](https://github.com/lyn0109-Toxi).
- **피드백 / Feedback** includes a short request for feedback and a reminder
  to omit personal, medical and prescription information. Its
  **피드백 보내기 / Send feedback** button opens the responder form above.

The public responder URL is stored in `medilens_support.json` and validated
before a link is rendered. The sidebar does not collect input or automatically
send app, medicine or wallet data to Google Forms. Browser activation of the
native feedback button opened the actual six-question form.

## Start-screen browser checks

The updated Find medicine header uses the existing unbranded medicine PNG,
decorative papers, halo, scan and glint. Search remains directly available;
text and hit areas do not animate.

- At a 390 × 844 browser viewport, the header measured 143 px high with no
  horizontal overflow. The search action occupied vertical positions 767–807 px.
- At a 320 × 740 browser viewport, the header measured 135 px high with no
  horizontal overflow.
- All six decorative animation cues reported running with motion enabled and
  paused after the app motion control was turned off.
- The stylesheet disables decorative animation for `prefers-reduced-motion`.
  A physical-device check was not performed.

These are responsive browser observations, not physical-device or anonymous
session certification. No new medical claims or medicine image assets were
introduced by this update.
