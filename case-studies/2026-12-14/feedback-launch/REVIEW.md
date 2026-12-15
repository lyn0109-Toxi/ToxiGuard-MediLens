# Animated start and feedback entry points

The search introduction now pairs the existing unbranded medicine-guide PNG with a moving scan line, gently floating paper shapes and a breathing halo. Search, ingredient actions and warning summaries appear as three short descriptive steps. Search inputs remain immediately available; the introduction adds no modal, timer or simulated controls.

`medilens_start.css` loads after the existing refresh stylesheet. All six decorative animation cues follow the shared motion variable; the operating system's reduced-motion preference removes animation. Text remains stationary. The existing PNG is reused from `assets/mobile/play/medicine-guide-v4.png`; no new external image is introduced.

The shared sidebar now exposes native Developer and Feedback expanders before workspace-specific returns. The public developer profile is Young Lee, ToxiGuard · MediLENS, linked to the verified public GitHub profile. The feedback button opens the published Google Forms responder URL stored in `medilens_support.json`. The app does not attach medication, wallet or account data to the link.

## Browser verification

- Local Streamlit 1.68 app: English and Korean headings and search controls render; U.S. DailyMed stays selected first by default.
- 390 × 844 viewport: introduction 358 × 143 px; no horizontal overflow; search button at y=767–807, inside the viewport.
- 320 × 740 viewport: introduction 288 × 135 px; no horizontal overflow; all three steps and the PNG remain visible.
- The PNG loaded at native width 1,254 px. All six decorative cues reported running CSS animations. Clicking the native motion switch paused all six.
- Native sidebar expanders reveal the verified developer profile and correct feedback destination. Clicking the app's feedback button opens the published six-question form. No test response was submitted.
- Form settings were inspected: email collection off, sign-in/one-response requirement off, public result summaries off, responder access anyone with the link, editor sharing unchanged. A separate signed-out session and physical devices were not tested.

## Automated verification

- Complete isolated QA snapshot: 578 tests and 1,941 subtests passed (33.20 s).
- Support module on minimum Streamlit 1.57: four tests passed.
- Independent read-only review found no deployment blockers.
- The sole suite warning comes from the environment's anyio pytest integration using a renamed pytest type; it is unrelated to this change.

The form's actual questions and settings are recorded in `feedback-form-schema.json`. Public deployment observations are recorded separately after release.
