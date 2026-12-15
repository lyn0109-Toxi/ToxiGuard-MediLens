# Source-bound semaglutide thyroid warning summary

The user supplied the complete warning that still showed an unavailable Korean summary. It matches the [official RYBELSUS / OZEMPIC oral tablet label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=27f15fac-7d98-4114-a2ec-92494a91da98).

Three reviewed highlights keep these distinctions:

1. Thyroid C-cell tumors were observed in rodents. Dose/treatment-duration wording appears only when both are stated. The same point retains the unknown human relevance and requires the adjacent uncertainty statement.
2. Personal or family MTC history, or MEN 2, is the stated contraindication. Different cancer/MEN types or a narrower history cannot supply that full summary.
3. Neck mass, dysphagia, dyspnea and persistent hoarseness are the specified symptom-counseling items. Uncertain value of routine calcitonin monitoring or thyroid ultrasound for early MTC detection appears in visible condition text only when explicitly supported. No diagnosis, immediate discontinuation or instruction to avoid screening is invented.

Each point requires narrow source assertions. Negation and attached conditions decline the affected statement while independently supported points remain. Native and graphical panels reuse the same model. The original paragraph and official URL remain exact. The user quotation is frozen in tests/fixtures/medilens_us/semaglutide-boxed.txt.

Regression cases cover Korean/English changes, complete source preservation, Unicode artifacts, animal/human uncertainty, history/MEN scope, negated or conditional directives and all three production-JavaScript source buttons.

Public reproduction matched the quoted counts: RYBELSUS oral tablet 3mg, NDC 0169-4303, source set ID 27f15fac-7d98-4114-a2ec-92494a91da98. The initial card showed the unavailable Korean summary state.

## Final validation

- Full suite: 574 tests and 1,920 subtests passed.
- New quoted-warning cases: 10 tests and 20 subtests passed.
- Minimum Streamlit 1.57: all 10 new tests passed.
- Independent source/guard review found no remaining deployment blockers.
