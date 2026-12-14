# Click-to-summary UI review · 2026-12-13

Reviewed `medilens_label_graphics.py`, its real vanilla-JavaScript interaction
tests and the product wrapper in `medilens_mobile_ui.py`. This review changes no
app code or medical content.

## What currently prevents the answer being seen

`choose()` rebuilds `detail()` and announces selection, but pointer clicks do
not scroll to the selected result. At 320px, the six topic cards form three rows
of roughly 150px each. The selected item then adds a vertically stacked 134px
PNG, title and generic caption. Meaningful content can be well below the tapped
card. Most categories currently show only “Check conditions in the source”; the
source picker and original passage require two disclosures.

## Minimal selected-result layout

1. Compact horizontal selected header: existing PNG at 64–72px, category title,
   and a short “주요내용 / Key points” label.
2. Up to three actual source-bound points immediately below. Each point has a
   short title and one short statement, with any essential condition or patient
   group retained. Use a semantic list, 14–15px body text, generous line height,
   `word-break:keep-all` and a single column at 320px.
3. A per-point “근거 / Source” control selects the exact associated entry and
   expands its original passage. Give each control a complete accessible name
   and a 44px touch area. Keep the existing external official-label link.
4. The existing closed source disclosure follows the points. It retains every
   passage, the native SELECT, previous/next navigation and complete text.

The large selected PNG repeats the category artwork already shown in the grid;
reducing only this repeated hero keeps the illustrated topic choices prominent
while making the answer visible earlier. The generic hero caption, generic
“check source” line and source-topic boilerplate should not precede actual
summary points. Their applicable scope belongs beside the relevant point or in
the source disclosure.

## Selection behavior

Add a `reveal` argument to `choose()`. Pointer/topic clicks pass true and call
`detail.scrollIntoView({block:'start', behavior:...})` after rebuilding. Respect
the app motion flag, manual pause and device reduced-motion setting. Use
`scroll-margin-top` to avoid the Streamlit header covering the selected title.
Keyboard arrow navigation passes false and keeps focus on the selected grid
button; its two-column/three-column behavior must remain unchanged.

The existing polite live announcement can report the selected category and that
key points are ready. Avoid moving keyboard focus away from the grid on arrow
selection. Add an accessible heading for the key-point list and keep each point
readable with motion disabled.

## Prominence and evidence

- Keep boxed warnings first in the topic ordering and selected by default when
  present. The product wrapper's visible boxed-warning notice and complete
  original-text expander remain available above the tabs.
- The card count still means source passages. A three-point summary is a bounded
  selection of content, so it must not imply that the label contains only three
  warnings or reactions.
- Symptom pictograms alone are not a sufficient adverse-reaction summary. Pair
  them with source-grounded statements and preserve group/comparator/rate context
  when the selected claim depends on it.
- Keep the explicit unavailable-evidence state. Empty or unsupported summaries
  must not become a “safe” or “no warnings” message.

## Focused verification

Use actual long labels and test: pointer tap reveals the selected summary;
keyboard focus remains on the grid; all six categories update their own points;
source controls open the exact point's entry; changing source passages preserves
all originals; app/device motion settings leave every word visible; 320px has no
horizontal overflow. Existing tests that assert the old generic caption or a
450-character total should be updated to verify the new meaningful summary and
bounded point count instead of preserving the previous empty experience.
