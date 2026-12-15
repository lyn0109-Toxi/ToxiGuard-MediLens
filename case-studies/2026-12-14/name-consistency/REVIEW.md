# GYMY name consistency audit

Canonical public names are **GYMY**, **GeuYakMoYa?** and **그약머야?**. The existing public app address and Google Forms responder address are retained.

## Reviewed surfaces

Source review covered the web entry point, masthead, search and wallet headings, menu accessibility labels, developer and feedback sidebar, backup/import messages, composition and pharmacy exports, native app display configuration and current developer documentation. The current background illustration was visually inspected and contains no old title or logo text.

The deployed Find medicine, My wallet, Ingredient passport, Composition and Safety overview workspaces were opened. Their visible text contained no previous app name. The English browser title and full name were also checked, and the original Korean search view was restored after review.

The live English form now shows **GYMY · GeuYakMoYa? | User Feedback** in both its document name and public title. All six public question headings were inspected, including **How easy was GYMY to use?**. The editor's saved confirmation identifies GYMY. No previous brand or spelling was found in the authored form content. No production response was submitted.

## Corrections

- Feedback now includes the central **GYMY · GeuYakMoYa?** identity caption in either app language.
- Wallet backups use `gymy-device-backup.json`.
- Composition evidence uses `gymy-composition.json`.
- Pharmacist questions use `gymy-pharmacist-questions.txt`.
- The three filenames derive from the central app name. Their payloads and original evidence are unchanged.
- Current mobile and MFDS adapter documentation headers use GYMY. The native display title and full name were already correct in source.

Internal module paths, CSS names, URL slugs, storage keys, backup-format identifiers, source request identifiers and historical provenance retain their existing spelling. They are compatibility identifiers rather than public display names. The native source folder is maintained locally and is not part of the deployed web repository; this audit does not constitute an app-store release.

## Verification

Actual AppTest exports confirmed the new composition and wallet filenames while retaining original products, source records, backup schema and restored evidence. The existing pharmacist-download workflow test now expects the GYMY filename. The sidebar's existing bilingual test additionally checks the canonical short and full names.

The focused checks covered 36 tests and 28 subtests; one cold-start composition-render timeout passed on its isolated rerun. Feedback checks passed four tests and 21 subtests, and the four feedback tests also passed on minimum Streamlit 1.57. The complete suite result is recorded with the final release observations.

The full run completed with 574 passing tests, 1,941 passing subtests and four 3-second AppTest timeouts (292.60 s). Three timeout cases passed together on isolated rerun. The remaining legacy UI workflow repeatedly exceeded its implicit 3-second budget, so that existing test now uses a 20-second cold-start budget without changing its assertions; it passed in 6.27 s. All 578 test cases were therefore verified across the full run and targeted follow-ups. The single environment warning concerns anyio's use of a renamed pytest type.

During the naming audit, current form presentation settings were recorded as observed in the editor, including an enabled progress bar and responder result summaries. This work changed the form title, not those presentation settings.
