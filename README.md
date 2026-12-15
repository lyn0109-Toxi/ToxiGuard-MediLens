# GYMY · GeuYakMoYa?

GYMY (GeuYakMoYa? · 그약머야?) is a Streamlit prototype by ToxiGuard for turning long medication labels into a short, evidence-traceable pre-dose safety view. The existing deployment URL, repository identifiers and saved-data keys remain unchanged.

## GYMY identity and animated masthead · December 14, 2026

The name is **GYMY**, expanded as **GeuYakMoYa?**, with the Korean name
**그약머야?**. The existing [public app address](https://toxiguard-medilens.streamlit.app/)
is retained. The masthead now combines a new original lens/capsule emblem with
a live wordmark, the full name, soft lighting, orbit tracers and a scanning
effect. Native language controls move to a second row on small screens, retain
44 px targets and remain stationary. All decorative motion follows the shared
pause control and the device reduced-motion preference. See
[the brand review](case-studies/2026-12-14/gymy-brand/REVIEW.md).

The app-wide name audit also aligns the feedback heading and sidebar credit
with **GYMY · GeuYakMoYa?**. User downloads now use `gymy-device-backup.json`,
`gymy-composition.json` and `gymy-pharmacist-questions.txt`. Existing backup
contents still restore with the same format. See
[the consistency audit](case-studies/2026-12-14/name-consistency/REVIEW.md).

## Illustrated welcome and English feedback · December 14, 2026

The Find medicine start screen now features a new large medical illustration:
a magnifier, medication label, generic pills and ingredient symbols. Twelve
decorative animation layers add scanning, orbiting points and soft light around
the artwork. A short Search → Actions → Warnings guide introduces the workflow.
Text and controls stay still; motion follows the app pause control and device
reduced-motion preference. Search remains directly below the introduction.
See [the visual review](case-studies/2026-12-14/rich-start/REVIEW.md) and
[the generated PNG provenance and prompt](assets/mobile/start/PROVENANCE.md).

Every workspace has native **Developer / 개발자** and **Feedback**
sidebar sections. The developer section shows Young Lee · ToxiGuard · GYMY
and the [public GitHub profile](https://github.com/lyn0109-Toxi). Feedback opens
the published [GYMY feedback form](https://docs.google.com/forms/d/e/1FAIpQLScbc1iSQRIx77TzxiK28WFm-kilAWZSHKjYDxxLc5BYsHveFA/viewform):
six English questions, with email collection and sign-in requirements off.
The app does not automatically send medicine or wallet information to the form.
Published settings and browser checks are recorded in
[the form specification](case-studies/2026-12-14/feedback-launch/FORM_DRAFT.md).

## Semaglutide thyroid warning highlights · December 14, 2026

The quoted RYBELSUS / OZEMPIC tablet boxed warning now has three reviewed
Korean/English highlights: the rodent finding paired with unknown human
relevance; the personal/family MTC or MEN 2 contraindication; and the specified
symptom counseling. Uncertain value of routine calcitonin monitoring or thyroid
ultrasound for early MTC detection remains visible with the third highlight.

Complete source assertions are required. A product name alone, a negated
statement, changed patient scope or attached conditional exception cannot
supply the original recommendation. Both warning panels reuse the same model,
with the complete original and official link preserved.

## Boxed-warning language display fix · December 14, 2026

The top boxed-warning panel now shows the same source-bound highlights as the
safety card in the selected language. Korean opens **박스 경고 한국어 요약**;
the complete English record and its official links remain separately available
under **공식 영어 원문**. A Korean source slot populated with English label text
is no longer presented as a Korean translation.

Unreviewed English boxed warnings explicitly report that a reviewed Korean
summary is unavailable, rather than silently placing English in the Korean
summary. Matching copies tolerate nonbreaking spaces and soft hyphens while
every complete original source string remains unchanged. These are selected
highlights, not a full-label translation service.

## DailyMed-first search and clearer surfaces · December 14, 2026

Find medicine now lists **United States · DailyMed before Korea · MFDS**, with
the U.S. selected for a fresh search. An existing country choice and explicit
wallet-to-product market handoffs remain respected.

A compact PNG search heading, equal-width country choices, a prominent search
card and consistent sage, lavender and warm neutral surfaces simplify the mobile
workspace. Longer DailyMed scope and search-name explanations remain available
in a collapsed About DailyMed search section. Product names, exact strengths,
source passages and visible warning states retain full text. Decorative PNGs
still follow the app pause preference and device reduced-motion setting.

Responsive browser checks cover Korean/English search at 320 and 390 pixels,
country switching, the motion control and the compact product tabs. No new
medical statements, medicine photos or image assets are introduced.

## Click-to-read label highlights · December 13, 2026

Selecting a boxed-warning, adverse-reaction, do-not-use, interaction, stop-use or
precaution card now reveals up to three actual source-bound highlights. The
selected PNG/header is compact so the content comes first. Pointer selection
scrolls to the summary; keyboard navigation retains card focus. Each highlight
has a native **View source / 근거 보기** button that selects and opens its exact
complete source record, preserving original text, patient groups and conditions.

Short Korean/English paraphrases require reviewed explicit source assertions.
Unknown or ambiguous passages retain whole source-sentence extracts or a clear
request to review the complete source. No drug-name risk inference, patient risk
prediction, event-rate ranking or external summarization API is introduced.
Important exceptions, negation and time conditions remain in the explanation or
its source-review state. Symptom vocabulary is optional beneath the highlights.
All original source selection, previous/next navigation, links and the boxed
warning outside the tabs remain available.
New Korean records retain the literal matched paragraph and heading separately
from reviewed takeaways. Older saved Korean notes without that paragraph are
explicitly labeled as recorded guidance with an official-original link.

U.S. SPL unclassified child headings that explicitly follow the English section
7.x interaction convention now appear in the interaction category. Known section
codes and Korean/missing-market records retain their prior classification.
Validation cases and interpretation limits: `case-studies/2026-12-13/label-summary/`.

## Broader reviewed ingredient actions · December 13, 2026

The body-action guide now covers **121 distinct ingredients** through **485
explicit Korean/English spellings**, including reviewed salts and hydrates.
New records cover cardiovascular and diabetes medicines, stomach and bowel
medicines, respiratory/allergy treatments, antimicrobials, neurological medicines,
eye/bone/urinary medicines and eight nutrients. Each record has bilingual short
text, three causal parts and its own primary educational source. Nutrient roles
do not promise extra benefit or inherit a product's treatment claims.

Eight additional original transparent PNGs extend the body-site set to fifteen.
Qualitative release, relaxation, retention and binding/holding cues join the
existing action illustrations. Platelet cues apply only to reviewed platelet
inhibitors; eye-fluid drainage and mucus clearance have distinct directions.
Text and controls stay still. Pause and app/device motion preferences remain
available. The first reviewed active opens initially without reordering records.

Ipratropium and nitroglycerin use separate reviewed explanations only when an
exact structured route resolves the distinction. Unknown, mixed or ambiguous
routes keep a general mechanism. No brand, free indication text or form name is
used to guess a route. Unlisted grades, combined ingredient strings, unknown
names and excipient roles never inherit an active ingredient's therapy animation.

On the same dated 2026-12-07 MFDS roster of 33,984 products, at least one listed
active name now matches in 13,543 products (39.85%, previously 13.47%); all listed
active names match in 9,887 (29.09%, previously 3.98%). This is dated name coverage,
not current market coverage, U.S. coverage, route validation or a clinical safety
assessment. The 12 documented Korean test products have all listed actives mapped.
Details and frozen denominators: `case-studies/2026-12-13/mechanism-expansion/`.

Catalogs: `ingredient_mechanisms_cardiometabolic.json`,
`ingredient_mechanisms_common.json`, `ingredient_mechanisms_nutrients.json`.
Exact built-in PNG prompts and hashes: `assets/mobile/mechanisms/generation-expansion-v1.json`
and `assets/mobile/mechanisms/generation-expansion-body-v1.json`.

## Body-action PNG guide and precaution artwork · December 12, 2026

Selecting a reviewed active ingredient shows a body-site PNG, one short mechanism
explanation and three stationary causal steps. Seven visual sites cover the 17
reviewed ingredients: kidney, liver, heart/vessels, brain, immune signaling,
nasal passages and cells. Source-bound qualitative motion illustrates glucose
excretion or entry, reduced signaling/production and blocked activity. Pause,
app motion preference and device reduced-motion settings apply to every cue;
all explanations remain readable while motion is disabled.

These are general ingredient actions, not the selected product's indication,
measured drug pathways, time to effect, effect magnitude or a patient's diagnosis.
Acetaminophen's exact mechanism remains explicitly uncertain. Aspirin's purposes
depend on product/dose. Inactive and unreviewed names receive no invented bodily
treatment action. Exact original names, amounts, bases and complete evidence
remain available. Reviewed spelling/role matching does not infer equivalence.

Precaution topic cards and their selected explanation use four new transparent
PNG illustrations for stop/check, interactions, symptoms and source documents.
Original warnings, conditions, patient groups and links are retained.

Built-in image generation produced the PNGs. Exact prompts and asset hashes are
in `assets/mobile/mechanisms/generation-v1.json` and
`assets/mobile/precautions/generation-v1.json`. Content sources are listed in
`case-studies/2026-12-12/body-action-graphics/SOURCES.md`.

## Simple ingredient guide with PNG illustrations · December 12, 2026

Korean and U.S. product details now share three primary destinations:
**Ingredients / 성분이 하는 일**, **Precautions / 주의할 점**, and **More / 비교·질문**.
The first recorded active ingredient appears immediately as a large PNG and a
short sourced explanation. The complete ingredient selector is optional and
closes after a selection. Amount statistics and full original declarations stay
under the evidence disclosure; original product strength/NDC and warnings remain
visible. Product-wide indication text remains separate under source details.

The optional tools have only three PNG action cards: compare, food notes and
pharmacist questions. They no longer repeat the medicine guide or add a long
passport-button list to the default view. The passport remains available on
request, and comparison, contextual questions and downloads keep their sources.

Two original transparent PNGs explain general active and inactive roles. They
are not the selected product's appearance, dosage form, cross-section or
ingredient ratios; no specific excipient function is inferred. Built-in image
generation was used, with exact prompts and hashes in
[`assets/mobile/understand/generation-v1.json`](assets/mobile/understand/generation-v1.json).

## Visual mobile design · December 12, 2026

The default detail views now emphasize larger ingredient artwork, a short role
title and compact evidence badges. Repeated explanatory prose is under
**Explanation & evidence / 설명·근거**; the original amount, including a differing
strength basis, remains visible. Product metadata is grouped under a source
disclosure, while boxed warnings, partial/saved-example notices and the short
label-wide/NDC context remain outside.

Precaution cards use larger pictograms, decorative orbit/float motion and
selection feedback. Source vocabulary appears as small illustrated symptom
tiles. **Sources & details / 원문·상세** retains all text, patient groups and source
navigation. The pictures do not encode risk, event rates or medication potency.
Native activity cards form one compact row on phones. Text, numbers and hit
areas stay still; pause, the app motion preference and reduced-motion support
remain available. No game mechanics or new clinical inferences are introduced.

## U.S. label graphics and ingredient explanations · December 12, 2026

U.S. product details begin with **Ingredients & roles / 성분·효능** and
**Side effects & precautions / 부작용·주의** tabs. Tapping an ingredient shows
a short, sourced bilingual explanation; reviewed general roles cover 17 active
ingredients. Inactive ingredients and unreviewed names never inherit the whole
product's indications. Original names, quantities, strength bases and evidence
remain available separately.

Side-effect graphics group source passages into boxed warnings, reported
reactions, do-not-use conditions, interactions, stop-use conditions and other
precautions. Symptom chips are a non-exhaustive source-word index, not incidence,
causation, severity or personal risk predictions. Pick and expand one full source
passage at a time; no label text or patient-group context is truncated. The boxed
warning notice also stays above the tabs. The medicine-guide activity uses the
same compact U.S. navigation and keeps product-wide indications collapsed.

Decorative icons move gently, with pause/resume, the shared motion switch and
device reduced-motion support. All text remains stationary and available without
animation. The new graphics use code-native SVG and the existing ingredient PNGs.

## Bilingual search and patient-case verification · December 10, 2026

Korean and English medicine searches now connect reviewed product names and
ingredient spellings. U.S. searches show the submitted name, connected English
name and evidence. The bundled MFDS standard-name pairs retain salt, hydrate and
grade qualifiers; unknown or ambiguous names are not guessed. Jardiance/자디앙,
Cozaar/코자, Lipitor/리피토 and the tested diabetes/cardiovascular ingredient names
are covered. A brand entered in active-ingredient scope has an explicit recovery
action. These are search connections, not equivalent-product or dose decisions.

Korean search continues to match official Korean and English roster fields. A
reviewed Lipitor spelling connection also finds the source roster's `LIPITO` entry;
Cozaar/코자 searches avoid unrelated similarly named brands. Opening a new search
from a product returns to the stable search layout before fetching results.

A synthetic five-product diabetes/cardiovascular walkthrough verified wallet
saving, reload recovery, comparison and question export. Diet-review and allergy
settings now withhold general meal ideas in product Food as well as the wallet.
Original label text remains available with explicit patient-group context. The
app does not determine whether the five-product regimen is safe or appropriate.

## Practical graphics and mobile design · December 10, 2026

The everyday medicine workspace uses compact illustrated service cards and a
smaller product header, prioritizing names, strengths, forms and sources. Two
new transparent PNGs illustrate label lookup and product comparison. The existing
`tour` action is labeled **Medicine guide / 약 정보**; its native controls and
source-bound content stay intact.

**Ingredient overview / 성분 한눈에** shows two columns on phones, larger readable
names and details, and a clear selected state. Arrow keys follow the displayed
column count. Only decorative artwork moves gently; source text and touch targets
stay still. The shared motion preference and reduced-motion setting remain in
force. No game maps, events, reward progression or new collection features are
included.

Source: `medilens_practical.css`, `medilens_graphics.py`, `medilens_playground.py`.
PNG assets and exact generation prompts: `assets/mobile/play/practical-v4.json`.

## Complete mobile activity workflows · December 9, 2026

Comparison choices now include strength, form and product ID/NDC. Each product
keeps its own identity and source even with no shared ingredients; expandable
unique-ingredient lists preserve original amounts and declarations. Find-another
opens search and returns the next product directly to comparison.

The passport can add the current product directly, search learned names, retain
quiz feedback, and undo clearing without losing later learning. Its 300-entry
limit preserves existing records. Food questions are available before long source
notes. Question shortcuts add/remove topics; contextual additions retain the
latest three without silently losing choices, and comparison downloads preserve
both products and source URLs.

Validation: 416 web tests and 283 subtests passed; 21 new workflows also pass on
Streamlit 1.57. Real browser actions cover all four activities, additions, quiz
answers, undo, reload persistence, search→comparison and actual question-file
download. Details: [activity workflow QA](review/ACTIVITY_WORKFLOWS_2026-12-09.json).

## Interactive mobile illustrations · December 9, 2026

Activity artwork now has a real native button covering the entire card. Explore,
comparison, passport, food notes and questions open directly below the cards with
a visible selected state. Explore uses three short steps while retaining each
complete source statement and link.

The ingredient playground is always visible on a product: tap or keyboard-select
a character to inspect its original name, role, amount, basis and evidence, move
through six ingredients per page, shuffle the positions, or pause/resume motion.
Illustrations float visibly while names, quantities and precautions remain still.
The mobile motion switch and sidebar share one preference; device reduced-motion
settings override decorative movement. Original PNGs are reused without assigning
chemical meaning to their size or movement.

Validation: 395 web tests and 278 subtests passed. Real browser checks cover all
five activity buttons, whole-card touch area, tour steps, moving/paused transforms,
ingredient selection, keyboard navigation and pagination at 390px width. See
[interaction and motion QA](review/MOBILE_INTERACTION_2026-12-09.json).

## U.S. case-study follow-up · December 9, 2026

The [follow-up study](case-studies/2026-12-09/us-followup/README.md) checks seven current
DailyMed labels containing 14 separate NDC products, plus an unsupported nested kit.
It preserves all 162 source quantity rows and tests the wallet, care, food notes,
comparison, passport, quizzes, question cards and backup. The update retains nested
indication sections and patient/regimen conditions, rejects conflicting package NDC
evidence, validates restored market/set ID/NDC/source identities, and distinguishes
unsupported kit structures from source outages. Older saved examples remain readable.
The deployed web suite passes 378 tests and 264 subtests. Physical phone-camera
capture remains outside this case study.

## Korean and U.S. products in the visual mobile workspace · December 9, 2026

The default **Medicine & my wallet** workspace now has a direct **Korea / United
States** selector. U.S. brand and active-ingredient searches use the public
DailyMed SPL service. Choose a label, then confirm the exact product's form,
declared strength and NDC before opening or saving it. Multiple products in one
SPL are kept separate; public SPL coverage does not establish FDA approval or
complete U.S. market coverage. English source terms remain in their original language.

- The same wallet, food notes, ingredient comparison, learning passport and
  pharmacist question card work with Korean and U.S. records. Original amounts,
  denominators, strength-basis substances, source links and label-wide scope remain
  visible. Unpublished excipient amounts are never treated as zero.
- Exact U.S. package NDC lookup, supported NDC-embedded barcodes and camera/photo
  decoding reuse the existing strict package matcher. An unverified package is
  never substituted with a nearby product. Camera/photo pixels are processed on
  this app's server, not sent to DailyMed, and are not saved as an image file.
- New mobile PNGs illustrate the search, activity, passport and care views.
  Search results use a compact label chooser, and opening a product folds the
  search panel. Ingredient pictures, tables and complete source notes expand on
  demand. Boxed warnings have a visible source-backed notice.
- Reviewed acetaminophen/micronized and explicitly listed Korean/English name
  connections are marked separately from exact recorded names. Other salts,
  hydrates and grades remain distinct. Per-product quantities are not added and
  combination safety is not assessed. Explicit non-oral records do not generate
  linked general meal ideas; individual diet-review settings take priority.

Implementation: `medilens_us.py`, `medilens_mobile_ui.py`, `medilens_graphics.py`,
`medilens_wallet.py` and `pharmacy.py`/`pharmacy_ui.py`. Reused transparent PNGs and
their original generation prompts are in `assets/mobile/play/` and
`assets/mobile/illustrations/nora-v3-manifest.json`. Public source captures and
SHA-256 records for Tylenol, Allegra and Tacrolimus are in
`tests/fixtures/medilens_us/`. Run the deployed web suite with
`python -m pytest -q tests/`; the separately staged native-mobile project has its
own test command and import layout.

## Mobile features on the web · December 8, 2026

The default **Medicine & my wallet** workspace now carries the features from the
GYMY mobile app. **Composition & country search** and **Safety overview** in
the sidebar retain the earlier DailyMed, country-label and safety workspaces.

- Search Korean products by product name, active ingredient, excipient or exact
  nine-digit MFDS identifier. English standard names, reviewed aliases and typed
  strengths follow the mobile query rules. The fast, dated public roster and the
  current official lookup have independent pages. The bundled December 7 roster
  covers 33,984 indexed products; it is not a complete or current approval list.
- Open an exact product to retrieve current MFDS composition and label excerpts.
  Declared amounts, unpublished amounts and unavailable lookup remain separate.
  Original quantity bases, equivalent amounts, source text and source links are
  preserved. The expandable ingredient illustration is conceptual, with motion
  controls and reduced-motion support.
- Check Korean package EAN/UPC/GTIN, GS1 AI (01), GS1 Digital Link and official
  MFDS product QR identifiers by typed code, camera photo or image upload. Exact
  official standard-code matching is required. Unlike the native mobile camera,
  the Streamlit camera takes a photo and sends it to the app server for barcode
  decoding; no image file is saved. The image limit is 8 MB / 16 megapixels.
- Save exact product records in **My wallet**, update them, mark them currently
  used or stored, remove them and undo the last removal. **Today's care** gathers
  saved label notes and exact-name active-ingredient overlaps, without adding
  quantities or deciding combination safety. Meal preferences and exclusions
  filter general meal ideas; individual diet-review settings pause those ideas.
- **Nora's little pharmacy** includes source-matched food notes, a three-card
  medicine tour, exact-name ingredient comparison, an ingredient passport with
  three knowledge quizzes, and a large-print pharmacist question card.

Wallet and passport changes use browser local storage and do not sync across
devices. The current Streamlit server session processes that data for display;
it is not written to a shared server file or database. Browser storage failures
offer retry and JSON backup/restore. Wallet limits are 100 products / 1.5 MB,
without truncating label evidence; the passport holds up to 300 ingredient names
and roles, without product quantities. Saved mobile examples are explicitly marked.

The shared Python lookup adapter and snapshot provenance are documented in
[mfds_mobile/README.md](mfds_mobile/README.md). Reused mobile PNG assets and their
generation records are preserved in `assets/mobile/`. Public lookup requires no
MFDS API key. Tests: `python3 -m pytest -q` after installing the runtime requirements
and `pytest`. Physical phone camera capture still requires device testing; code
parsing and image decoding have deterministic integration coverage.

## What it does

- Search sample medications by brand, generic name, or Korean alias.
- Automatically look up non-sample medications through the openFDA Drug Label API.
- Show active ingredient, product form, and label provenance.
- Show a visual safety overview with Material design icons, risk meters, and evidence counts.
- Add a SmartDUR+-style medication lens that turns the selected drug plus entered medication/food lists into a prescription-level safety snapshot.
- Show a DUR-style prescription review panel for dose, duplication, interactions, age, pregnancy/breastfeeding, food, and treatment duration.
- Flag common review patterns such as warfarin + NSAID/aspirin/alcohol bleeding risk, simvastatin + grapefruit/CYP3A4 inhibitor risk, fexofenadine + fruit juice/antacid absorption issues, pregnancy-related NSAID checks, and age/duration review.
- Summarize pre-dose checks, side effects, foods/conditions to avoid, and source evidence.
- Display image-first cards and an illustrated check map for foods, conditions, and warning signals.
- Show pre-dose action cards for avoid-now, watch-symptoms, and ask-pharmacist decisions.
- Match user-entered medicines, supplements, foods, or drinks against current warning cards.
- Accept a prescription / medication list text input so users can paste several medicines and see recognized items visually.
- Use richer medication-counseling illustration cards with medicine + food/context pairings, warning marks, and short supporting text.
- Prioritize specific organ, symptom, and food images when a label mentions liver risk, muscle symptoms, bleeding, grapefruit, milk, cheese, coffee, juice, or leafy greens.
- Show a side-effect image gallery before the detailed tabs so organ and symptom visuals are visible without extra clicks.
- Switch between Korean and English.
- Link recommendations back to openFDA, DailyMed SPL, RxNorm, and FDA consumer sources where available.

## Run

```bash
streamlit run app.py
```

Then open:

```text
http://127.0.0.1:8501
```

## Notes

This is an educational prototype based on official-label concepts. It is not a diagnosis, prescribing, or emergency-care tool.

## Composition preview

Current design: [verified molecular ingredient visuals](review/MOLECULAR_REVISION.md). Matching requires name and UNII; unverified identities use generic placeholders. See [molecular source/reuse evidence](assets/molecules/PROVENANCE.md).

The default **Composition** workspace searches DailyMed by product/generic name and optionally by manufacturer or labeler. Choose a label, then an exact structured product/strength/form/NDC. **Safety overview** preserves the existing application.

- Displays active ingredient quantity, strength basis, active moiety, original XML/text and provenance.
- Compares only supported mass units per dosage unit or per mL. Does not infer missing amounts, total tablet mass, therapeutic equivalence or approval status.
- Korean UI and English UI; label terminology remains in its original language.
- Korea reports MFDS access unavailable; kits with nested parts report missing structured composition.
- Public DailyMed access is required. Successful requests are cached for one hour; displayed retrieval timestamps describe the cached response.

Run checks with `python3 -m unittest discover -s tests -v`. See [the visual revision](review/VISUAL_REVISION.md) for the current proportional-bar interface and responsive QA; see [review/REVIEW.md](review/REVIEW.md) for original scope, screenshots, limitations and deployment requirements. See [new image provenance](assets/COMPOSITION_IMAGE_LICENSE.md).

### Local ingredient-map review

The composition workspace includes a keyboard-accessible ingredient map with a conceptual dosage-form illustration, ingredient summaries and native modal evidence details. The default display uses each label's declared denominator; the alternative normalizes compatible strengths per unit or mL. Neither basis is dosing advice. Inactive narrative phrases are retained separately from structured identity, including conditional footnotes. Raw XML is in the advanced evidence expander.

Run the full app with `python3 -m streamlit run app.py`. For a deterministic review using public downloaded fixtures, run `python3 -m streamlit run review/visual_qa.py --server.port 8521` and open `http://localhost:8521/?example=mucinex-solution&lang=en`. This harness calls the production renderer and explicitly identifies its fixture data; it is not a live DailyMed response. Other examples cover single and combination tablets, a liquid and an extended-release salt.

Run verification with `python3 -m unittest discover -s tests`. Component JS/CSS is in `ingredient_map_assets`; source-derived strings are assigned with `textContent`. The generic dosage-form SVG is original code artwork, not a photograph or product likeness. Existing verified molecule PNG provenance remains in `assets/molecules/PROVENANCE.md`. No new external imagery is introduced by the ingredient map.

### Modern map and product-label safety review

See [review/MODERN_MAP_SAFETY.md](review/MODERN_MAP_SAFETY.md) for the current local revision, source-backed safety-card scope, motion/accessibility behavior and validation limits.

### Consumer quick look: web and mobile

The default bilingual view starts with a name search or a package scan. The same quick cards show ingredients and declared strength, food/drink label wording, and reported side effects. On narrow screens the cards stack; on wide screens all three are visible side by side. Advanced label and composition details remain available.

- Camera, image upload and typed package NDC are supported for matching U.S. packages only. Image processing takes place on the app server; the app does not send photo pixels to DailyMed. Do not upload prescriptions or patient-identifiable photos. This is not pill-photo identification or text OCR.
- The scan supports UPC/EAN carrying a zero-padded U.S. NDC-embedded GTIN, and GS1 DataMatrix or GS1-128 with AI (01) first and the same supported GTIN layout. Other barcode formats and package-level indicators are not supported. Candidate NDC segmentations are checked against the [DailyMed SPL service](https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_api.cfm) and the exact structured package NDC. The user still confirms the package name, strength and form.
- Empty results, unresolved packages and missing safety sections never imply safe use, and no nearby match is substituted. Korea/MFDS lookup is not connected.
- The Streamlit UI is a responsive web release candidate, not an iOS/Android app. Keep the package-matching and safety-summary modules separate so the web and a later native camera UI can share the same evidence and tests. Before a public rollout, verify live package lookup in the deployed environment and test the camera flow on a physical iPhone and Android device.

### Reviewed label coverage and strength provenance

- U.S. search still uses DailyMed live. Exact product and structured SPL remain the default. Only a single-product, single-panel OTC label with complete matching active names and a stated per-unit or homogeneous liquid basis can fill a wholly blank structured strength from Drug Facts (LOINC 55106-9). The screen labels this provenance; incomplete or conflicting fields and unpublished excipient quantities stay unavailable.
- Korea (MFDS), Japan (PMDA) and Ireland (HPRA) show a curated fexofenadine pilot with specific product/strength and exact source IDs. Ireland is not represented as EU-wide coverage. No cross-market inference, no full international database/API search.
- Quick results keep reported adverse reactions separate from warnings about when to stop use. PNG particles and inactive ingredient disclosure visualize what the selected label provides. Particle motion is decorative, non-looping and respects reduced-motion settings.
- In the Korean workspace, any submitted product name is passed to the official Drug Safety Korea public product search. A nine-digit item code opens its exact MFDS detail page. This is a direct official-site connection, not an authenticated MFDS API integration.


### MFDS (Korea) live product search

Use an approved credential for [MFDS service 15095677](https://www.data.go.kr/data/15095677/openapi.do).
Store it only in a server-side secret named `MFDS_SERVICE_KEY` (never in Git). On a
private development environment, set `MFDS_LIVE_ENABLED = true` to validate the feature;
enable it on the public deployment only after confirming applicable operational access.
Without both settings the existing curated Korea results and official links remain unchanged.

The API connects to official Korean product names and nine-digit item identifiers. Always
choose an exact result by product, company and item code. Strength is displayed only
when every listed active ingredient has an explicit, unambiguous and shared basis.
Unresolved or multi-component quantity descriptions remain linked to the original record.
Live search does not extract dosing, food advice, or adverse-effect summaries.
