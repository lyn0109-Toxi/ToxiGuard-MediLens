# Summary audit · 2026-12-13

The existing topic renderer has good evidence preservation but shows only
generic prompts and isolated adverse-reaction words before the original text.
The requested change needs a selected-card summary with two or three actual
source points, while the complete original remains available beneath each point.

## Practical presentation

- Show `주요 내용` immediately after the selected PNG/heading, above source tools.
- Give each point a short Korean label, a concise source-bound statement and a
  small evidence disclosure. Keep the full parent passage accessible.
- Show a condition badge or short context line when a claim applies only to a
  patient group, formulation, age, treatment combination, dose or time interval.
- Use the selected product's own evidence. Drug-class or ingredient identity is
  not enough to assign a safety warning to every product.
- A summary is a navigation aid, not an exhaustive contraindication list. When a
  long or ambiguous statement cannot be safely paraphrased, retain an intact
  extract with a short topic label rather than cutting a condition mid-clause.
- Do not show a numerical event rate without its study group, comparator and
  denominator context. Do not infer an individual's incidence or causation from
  spontaneous reports.

The current [FDA labeling FAQ](https://www.fda.gov/drugs/fdas-labeling-resources-human-prescription-drugs/frequently-asked-questions-about-labeling-prescription-medicines)
separates contraindications, clinically significant risks/risk factors and
adverse-reaction study information. This supports preserving those distinctions
in the selected-card summary. The [FDA labeling guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/warnings-and-precautions-contraindications-and-boxed-warning-sections-labeling-human-prescription)
is a source for section purpose, not an additional permission requirement.

## Five representative cases

| Case | Useful short content | Conditions that must survive |
|---|---|---|
| Metoprolol ER | Severe slow heart rate/conduction disorders; shock or decompensated heart failure; other contraindication conditions | Sick sinus syndrome has a permanent-pacemaker exception. Hypertension/angina and MERIT-HF adverse data are separate groups. A greater-than-2% symptom list is not a universal personal rate. |
| Excedrin Migraine / Tylenol Sinus Severe | Allergic-reaction/duplicate-acetaminophen restrictions; bleeding warning; named stop-and-consult conditions | Tylenol's MAOI condition includes current use and two weeks after stopping. Excedrin liver/bleeding risk depends on dose, other products, alcohol and patient factors. Preserve migraine, fever and cough time/response conditions. |
| Allegra Allergy | Previous ingredient allergy; kidney disease consultation; antacid/juice interaction | One broad warnings passage combines several categories. Kidney consultation is not a blanket renal contraindication; pregnancy consultation is not a blanket prohibition. Immediate allergy help belongs to a stated reaction condition. |
| Tacrolimus capsules versus ointment | Capsules: serious infections and malignancies may have serious outcomes. Ointment: long-term safety uncertainty and rare malignancy reports | The ointment explicitly says a causal relationship has not been established. Continuous long-term use, age under two, and strengths for ages two to fifteen have specific qualifications. Never copy the capsule warning into the ointment. |
| Docetaxel | Liver-function and patient/regimen-related mortality warning; low neutrophil restriction; severe hypersensitivity/fluid-retention warnings | Mortality qualification includes abnormal liver function, higher doses, and prior-platinum NSCLC receiving a specific single-agent regimen. Exact liver thresholds and neutrophil threshold must not become a universal all-patient claim. |

Sources above were read from the repository's captured official SPL fixtures:
`tests/fixtures/metoprolol-er.xml`, `excedrin.xml`,
`medilens_us/tylenol.xml`, `medilens_us/allegra.xml`,
`medilens_us/tacrolimus.xml`, `medilens_us_followup/tacrolimus-ointment.xml`
and `medilens_us_followup/docetaxel.xml`.

Additional current diabetes case:
[Jardiance selected label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=5777b8a8-ada6-4950-8548-43a1de11f075)
distinguishes ketoacidosis suspicion, volume depletion in named risk groups,
genitourinary infections, and hypoglycemia conditions. Its selected-label
contraindication is ingredient hypersensitivity; a broad warning is not
automatically a contraindication. The source was checked on 2026-12-13.

## Concrete regression cases

1. `No increased malignancy risk was established` must not become an affirmative
   increased-risk summary.
2. `Rare cases reported; causal relationship not established` retains both
   reported status and causality uncertainty.
3. `Sick sinus syndrome unless a permanent pacemaker is in place` retains the
   exception as part of its source point or falls back to an intact extract.
4. A MAOI warning retains `two weeks after stopping`.
5. `See Warnings and Precautions` alone never becomes a new risk statement.
6. A rates table or generic trials disclaimer does not generate a rate claim.
7. Ointment and capsule sources retain independent source-entry IDs/URLs.
8. Unsafe URLs never become active summary links; source text remains data.

## Category issue found during audit

Explicit parent interaction code `34073-7` is classified correctly. Some captured
Rx `7.1`/`7.2` child sections have other codes and currently appear under general
precautions. Examples include metoprolol catecholamine depleters/CYP2D6 inhibitors
and tacrolimus mycophenolic acid/other-drug effects. An explicit section-number
or recorded-parent rule can improve the interaction card without guessing from
the presence of a drug word. Broad OTC warnings can still legitimately contain
mixed topics in one source passage.
