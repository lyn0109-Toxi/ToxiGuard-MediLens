# Boxed-warning language fix

## Reproduced problem

The U.S. adapter stores an English official label in both localized source slots. The top product warning previously displayed that slot directly, so switching to Korean left the entire boxed-warning body in English. The safety card already generated a reviewed Korean lactic-acidosis highlight for the same Metformin record.

Observed public product: Metformin Hydrochloride oral tablet, 500mg, NDC 50090-7595. [Official DailyMed label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=59743092-bae1-4725-ac4b-c8a8b0a81c1e).

## Resulting behavior

- The top panel reuses the safety card model and language-specific highlights. Korean is labeled 박스 경고 한국어 요약; the existing English panel label remains compatible.
- Complete English passages, original headings and individual source URLs are preserved in a separate closed 공식 영어 원문 / Official English original disclosure.
- A Korean boxed warning without a reviewed summary has an explicit Korean unavailable state, rather than an English sentence represented as a Korean summary. This is not a full-label translation service.
- Matching copies normalize nonbreaking spaces and remove soft hyphens, including in negation/exception checks. Original sourceText and sourceSentence retain their exact original characters.
- Korean context no longer falls back to an untranslated English section heading. A heading by itself is not selected as a content sentence.
- The graphical source view explicitly identifies its U.S. evidence as official English text.
- The adapter, wallet records, exact strengths, source URLs and original text fields are unchanged.

## Regression coverage

Actual Tacrolimus and public Metformin wording cover English → Korean → English changes, the same product remaining intact, and full original text/link preservation. Unknown warnings and a second long source test the unavailable state and absence of original-text truncation. Existing negation, uncertainty and exception cases remain covered.

## Validation

- Full suite: 564 tests and 1,900 subtests passed.
- Existing compact product/graphics/workflow cases: 29 tests and 27 subtests passed.
- New language UI cases: 4 tests and 2 subtests passed; Streamlit 1.57 also passed all 4.
- Unicode, negation, exception and source retention remain covered in model tests.
