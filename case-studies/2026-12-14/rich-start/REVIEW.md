# Rich illustrated start and English feedback

The previous 143 px mobile introduction did not provide the visual weight requested. It is replaced with a large generated medical illustration and a layered animated stage. The live bilingual headline introduces medicine information, followed by a short static search → ingredient actions → warnings guide. The normal search form follows immediately; there is no timed splash, modal or added navigation step.

## Artwork and motion

`assets/mobile/start/medilens-hero-v2.png` is a new 1536 × 1024 RGBA PNG generated with the built-in image_gen tool and copied unchanged into the project. Its production prompt and provenance are in the adjacent `PROVENANCE.md`. The generic pills, magnifier, label and molecular symbols are conceptual decoration, not a depiction of the selected medicine or its mechanism.

The animated layers include two ambient lights, a halo, two orbit tracers, a grounding shadow, the floating PNG, a scanning line, two sparkles, a small ingredient symbol and a glint. All twelve use the shared motion variable. Operating-system reduced motion disables their animations. Live text and native controls remain stationary. A fallback to the existing image protects rendering during deployment file synchronization.

## Browser validation

- 390 × 844, English: hero 358 × 359.82 px; illustration stage 194 px; PNG natural width 1536; no horizontal overflow. The old hero used a small 86 px picture; the new illustration fills the central stage.
- 320 × 740, Korean: hero 288 × 338.11 px; stage 184 px; no horizontal overflow or title clipping.
- 1280 × 900, Korean: hero 820 × 362 px; full copy/art composition; no horizontal overflow.
- All twelve decorative cues reported running animations. Clicking the native app motion switch paused every cue.
- With the app in Korean, the sidebar exposes English Feedback, English captions and Send feedback with the unchanged verified Google Forms response URL.
- The live form was edited and its English title, introduction, six questions, options, scale labels and enabled paragraph input were verified. The English confirmation message was saved in the editor. Email collection, one-response/sign-in limits and public response summaries remain off. No production response was submitted.

Browser viewport checks are not physical-device or signed-out session testing. Google's own form controls follow the respondent's locale; the authored form content is English.

## Verification

The complete isolated QA snapshot passed 578 tests and 1,941 subtests in 35.84 s. Minimum Streamlit 1.57 support tests and hero rendering also passed. Independent review found no blockers. One pre-existing environment warning concerns anyio's use of a renamed pytest type.

No medicine search, label summary, clinical matching or wallet behavior changed in this revision. Deployment observations are recorded locally after public verification.
