# DailyMed-first search and mobile visual refresh

- Fresh Find medicine sessions start with United States · DailyMed, then Korea · MFDS. Explicit country selection and wallet market handoffs are retained.
- The search heading reuses the existing decorative medicine-guide-v4 PNG. Text remains live, selectable and translated.
- Country choices fill two equal columns. Native state, accessible labels, keyboard handling and focus outlines remain in place.
- The search form precedes longer DailyMed explanations. Coverage limits, English-original status, reviewed search-name mappings and product-level excipient scope remain available in a closed disclosure.
- A shared mint/white header, sage selected controls, compact product picture, readable tabs and lavender/amber optional tools align the visual surfaces.
- The invisible storage bridge keeps its iframe and scripts; its empty visual height is collapsed. No stored values, wallet records or evidence payloads are changed.
- Warnings, full product identity and exact strengths retain their existing placement and complete text. No medical text clamping, new clinical claims or external image requests are added.
- Illustration motion follows the existing shared app preference and operating-system reduced-motion rules. Medical copy and button targets remain stationary.

## Browser observations

- 390px English search: no horizontal overflow, equal country buttons of 173px, primary search button top at 746px in an 844px viewport.
- 320px Korean search: no horizontal overflow, country buttons 138px each, concise PNG heading 111px tall.
- Country switching opens the correct U.S. or Korean form.
- Turning motion off changes the hero PNG animation state from running to paused, and the product ingredient/precaution illustrations respect the same setting.
- 320px English product: complete name/form/strength retained; three primary tabs remain 90px wide and 48px tall, with no horizontal overflow. Precautions still open the source-linked summary.

No new PNG files were generated. The original image prompts are retained in assets/mobile/play/practical-v4.json.

## Automated validation

- Full suite: 556 tests and 1,894 subtests passed.
- Focused UI/design/motion/tools suite: 34 tests and 23 subtests passed.
- Minimum Streamlit 1.57: 9 U.S. UI tests passed.
- The full-suite warning is the existing third-party pytest CallSpec2 deprecation.
