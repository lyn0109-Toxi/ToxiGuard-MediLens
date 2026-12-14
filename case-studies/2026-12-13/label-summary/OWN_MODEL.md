# Source-linked safety-card highlights · 2026-12-13

`medilens_label_briefs.summarize_label_card(card, lang='ko')` produces at most
three points for the selected label topic. It makes no network/model request,
does not infer warnings from a medicine name and does not estimate personal risk.

Each point contains `title`, `text`, `context`, `kind`, `sourceEntryId`,
`sourceUrl`, `sourceText` and `sourceSentence`. The complete original entry is
preserved in `sourceText`; the renderer uses its original ID to open evidence.
There are three explicit presentation modes:

- `reviewed-summary`: a short bilingual phrase, enabled only by an explicit
  matching source assertion or instruction with reviewed conditions.
- `source-extract`: an uncut source sentence, kept in its original language.
- `source-needed`: a record whose long/ambiguous conditions should be checked
  directly, rather than rendered as a fabricated short clinical statement.

The result also gives a headline, availability, source-record counts and a note
that highlights are partial. Contributing-record counts do not count symptoms,
patients, frequency, severity or all omitted clinical conditions.

## Reviewed message families

Capsule immunosuppressant infection/malignancy warnings are distinct from
topical calcineurin-inhibitor uncertainty. The topical warning keeps both
unestablished long-term safety and unestablished causality. Docetaxel mortality
language retains the existence of liver-function, dose and prior-treatment
conditions. Complete numerical/clinical qualifiers remain in the matched source.

Contraindications retain the MAOI two-week interval and the permanent-pacemaker
exception for sick-sinus syndrome. Unreviewed `unless`, `except` or `only if`
clauses decline a translated paraphrase. Plain negation, cross-references,
negated instructions and unrelated urgency clauses do not become positive
warnings. A complete source sentence is preferred over guessing.

The specifically reviewed metoprolol contraindication list also retains severe
bradycardia, second-/third-degree heart block, cardiogenic shock and decompensated
heart failure as separate conditions. Its known sick-sinus pacemaker exception
does not erase those conditions or extend to them. Docetaxel boxed highlights
also retain its exact neutrophil threshold and specified severe-hypersensitivity
history alongside the conditioned mortality warning.

Common Korean messages cover abrupt beta-blocker cessation, specified
CYP2D6/CYP3A4 combinations, bradycardia combinations, cannabidiol/tacrolimus,
warfarin consultation, renal-disease consultation, OTC allergy history,
specified antacids/fruit juices, and explicit stop/consultation intervals of
7 days, 3 days or 72 hours. Consultation is not converted to a contraindication.

Source-specific ketoacidosis, volume-depletion and insulin-combination
hypoglycemia templates require their triggering symptoms, named risk groups or
combination conditions. Relevant primary wording was checked against the
[FDA JARDIANCE label, sections 5 and 7](https://www.accessdata.fda.gov/drugsatfda_docs/label/2025/204629s063lbl.pdf).
The model does not assign these warnings to every diabetes medicine.

Reported-reaction highlights retain the fact that symptoms appear in a report
or study passage. They do not convert words such as “common” or a percentage
into personal incidence. Source patient groups and the entire comparison remain
attached. Animal-only and uncertain/negated mentions decline these paraphrases.

## Validation

The model's own tests and independent clinical guards passed together:
28 tests and 69 subtests. Actual captured SPLs include tacrolimus capsule and
ointment, metoprolol ER, Excedrin, Tylenol, Allegra, docetaxel and artificial
tears. Original-capture provenance is retained in the fixture source manifests.
Tests cover exact source binding, source URL safety, input immutability,
conditions/exceptions, negation, mixed OTC warnings, source extraction and
missing-evidence behavior.
