# GYMY identity and richer masthead

The user selected **GYMY**, expanded as **Ge Yak Mo Ya?**, with the Korean name **그약머야?**. Public display names now use these exact forms. The existing Streamlit address, repository and package identifiers, saved-data keys, backup format and source-provider identifiers remain unchanged.

## Brand presentation

The previous plain title is replaced by an original lens/capsule emblem, a two-tone live GYMY wordmark, the full name and a localized small label. The main emblem has a breathing halo, two orbit tracers, floating artwork, a clipped scanning line and a glimmer. The masthead background and toolbar emblem add two more decorative animations. All eight follow the shared motion state; the stylesheet disables them for reduced motion. Text and language buttons stay still.

The static SVG is delivered as an image data URI. Browser verification found that Streamlit stripped an inline SVG, so it was replaced with this supported image presentation and a separate HTML scan layer. A second browser check found that a clipped overflow container could scroll internally when the language button received focus at 320 px. `overflow:clip` preserves the decoration boundary without creating that internal scroll area.

Native language selection remains in the existing Streamlit control. It uses a second row on mobile, with both targets at least 44 px high. The toolbar decoration reuses its existing reserved slot and does not intercept clicks.

## Name changes

`medilens_identity.py` centralizes the three Python display names. Browser title, masthead, search/wallet eyebrow, menu accessibility text, developer credit and backup error wording use the new short name. The native app display title and launcher name are also updated in source; its package and slug are retained. Native source changes were typechecked, not released to an app store.

The published English form now reads **GYMY User Feedback** and **How easy was GYMY to use?**. Its saved confirmation says that comments will help improve GYMY. The existing responder URL, six-question structure and privacy settings are unchanged. The live responder title and renamed question were verified; no production test response was submitted.

## Verification

- 390 × 844, English: masthead 358 × 143.04 px; emblem image loaded and rendered at about 72 px; all eight brand animations running; both language buttons 44 px high; no horizontal overflow.
- 320 × 740, Korean after native language activation: masthead 288 × 140.27 px; brand content y=85–152 within the masthead y=72–212; internal scroll position zero; no horizontal overflow or clipped text.
- 1280 × 900, Korean: masthead 820 × 114.19 px; full brand and native language group remain on one row without overlap.
- The visible motion control paused all six emblem animations, the background effect and toolbar effect.
- Complete isolated suite: 578 tests and 1,941 subtests passed in 40.85 s. The final overflow-only adjustment was checked in the browser. One existing anyio/pytest environment deprecation warning remains.
- Native TypeScript checking passed. Minimum Streamlit 1.57 render and related compatibility checks passed during implementation.

These are browser viewport checks, not physical-device certification. Public deployment observations are recorded locally after release.
