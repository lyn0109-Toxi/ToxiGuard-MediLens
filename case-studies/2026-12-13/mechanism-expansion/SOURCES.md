# Expanded ingredient action guide · 2026-12-13

The reviewed registry contains 121 distinct substances and 485 explicit Korean
or English names. Aliases are not counted as extra drugs and do not establish
chemical, dosage, release-form or product interchangeability. Original product
names, quantities, strength bases, patient conditions and label links remain.

Detailed primary-source maps:

- [39 cardiovascular/endocrine ingredients](CARDIOMETABOLIC_SOURCES.md)
- [57 common medicines](COMMON_SOURCES.md)
- [8 nutrient roles](NUTRIENT_SOURCES.md)
- [Foundational 17 ingredients](../../2026-12-12/body-action-graphics/SOURCES.md)

## Structured route distinctions

Only an exact structured `routes` value or explicit localized `route` can select
a reviewed variant. A product title, brand, form string or indication is never
used to guess it. Missing, mixed or unknown routes keep the general mechanism.
These are general explanations, not a treatment decision for the selected user.

| Ingredient / route | General mechanism illustrated | Primary source |
|---|---|---|
| Ipratropium / NASAL | Less mucus is produced in the nose; does not relieve congestion | [MedlinePlus nasal spray](https://medlineplus.gov/druginfo/meds/a618013.html) |
| Ipratropium / RESPIRATORY (INHALATION) | Cholinergic airway tightening is blocked; airway muscles relax | [MedlinePlus inhalation](https://medlineplus.gov/druginfo/meds/a695021.html) |
| Nitroglycerin / SUBLINGUAL, TRANSDERMAL, INTRAVENOUS | Vessel smooth muscle relaxes, reducing heart workload | [MedlinePlus general vascular action](https://medlineplus.gov/druginfo/meds/a682346.html) |
| Nitroglycerin / RECTAL, INTRA-ANAL | Anal smooth-muscle tone and local pressure are reduced | [FDA RECTIV label, section 12.2](https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/021359Orig1s005lbl.pdf) |

Additional reviewed dextromethorphan hydrobromide monohydrate/hydrate spellings
are explicit entries, supported by the [DailyMed ingredient description](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=5d31ccd0-661c-cbbd-e063-6294a90a4364&type=display)
and the bundled exact MFDS Korean/English standard-name pair. No general hydrate
or salt suffix is removed to create a match.

## Visual interpretation

Fifteen local PNG body sites use qualitative action cues. New illustrations
depict stomach, intestine, lung, bone, thyroid, eye, general microbes and urinary
anatomy. Microbes are explicitly conceptual, not a pathogen morphology claim.
Animations do not encode actual drug paths, speed, dose, effectiveness or risk.
Platelet separation is restricted to aspirin/clopidogrel; fluid drainage from
the eye and mucus clearance have separate cues. Neurotransmitter retention is
not shown as a blocked forward response. Steroids and finasteride retain
formulation/product-purpose limitations. Nutrient descriptions explain normal
physiology and do not promise additional clinical benefit.

Exact built-in generation prompts, original PNG paths and byte hashes:
[digestive/respiratory/microbe assets](../../../assets/mobile/mechanisms/generation-expansion-v1.json)
and [bone/thyroid/eye/urinary assets](../../../assets/mobile/mechanisms/generation-expansion-body-v1.json).
The original transparent PNGs were copied unchanged.

## Measured coverage

[Before](COVERAGE_BASELINE.json) and [after](COVERAGE_AFTER.json) use the same
checksum-validated, dated 2026-12-07 MFDS roster of 33,984 products. At least one
active name is covered in 13,543 products (39.85%); all listed actives are covered
in 9,887 (29.09%). This is exact-name roster coverage, not current market or
U.S. coverage, route/form validation, an indication decision or combined-use
safety. Twelve named Korean roster test cases have every listed active mapped.
