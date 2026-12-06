# Molecular image provenance and reuse

These images are **new deterministic depictions**, not downloaded illustration artwork and not generative chemistry. Built 2026-10-16 using RDKit 2026.03.1 from exact PubChem structure records. All are transparent PNG, 600 × 420. Build script: `scripts/render_molecules.py` (build-time RDKit only; no new production dependency).

| Depicted ingredient substance | SPL / PubChem UNII | PubChem CID | InChIKey |
|---|---|---|---|
| Acetaminophen (neutral) | 362O9ITL9D | 1983 | RZVAJINKPMORJF-UHFFFAOYSA-N |
| Aspirin (neutral acetylsalicylic acid) | R16CO5Y76E | 2244 | BSYNRYMUTXBXSQ-UHFFFAOYSA-N |
| Caffeine (neutral, anhydrous entity) | 3G6A5W338E | 2519 | RYYVLZVUVIJVGH-UHFFFAOYSA-N |

## Exact sources

- https://pubchem.ncbi.nlm.nih.gov/compound/1983
- https://pubchem.ncbi.nlm.nih.gov/compound/2244
- https://pubchem.ncbi.nlm.nih.gov/compound/2519
- Properties: https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/1983,2244,2519/property/IUPACName,InChIKey,IsomericSMILES,MolecularFormula/JSON
- Synonyms/UNII: https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/1983,2244,2519/synonyms/JSON

Original API responses are retained as `pubchem-properties.json` and `pubchem-synonyms.json`. The manifest retains source URLs, retrieval date, identifiers, structure SMILES, formula, renderer, identity scope and PNG SHA-256. Amounts come from the selected product label.

## Identity and rendering checks

Build checks require both the exact ingredient name and UNII in the PubChem CID synonym record. RDKit independently reproduces the supplied InChIKey and molecular formula. This curated set has one neutral component and no stereocenters. Runtime requires the exact case-insensitive ingredient name **and** UNII; it does not strip salt suffixes, hydration states or stereochemical qualifiers. No fuzzy match, parent-compound fallback, active-moiety substitution or strength-basis substitution occurs.

The registry currently covers only these three entities. A salt such as metoprolol succinate does not receive a metoprolol free-base drawing. Unknown, complex, unmapped, identity-mismatched or missing/corrupt image cases use a labeled generic non-molecular symbol. Future registry entries require explicit salt/stereochemical identity review, corresponding source identifiers and tests.

## Reviewed Korean label bindings

The selected Korean product must match a reviewed MFDS item code and the exact ingredient name. The Korean material code establishes the ingredient named in the product record. The manifest UNII identifies the depicted substance. Both original Korean names and their reviewed English names reuse the verified PNG assets.

| Exact MFDS label ingredient | MFDS material code | PubChem CID | Reviewed MFDS entries |
|---|---|---|---|
| 아세트아미노펜 (acetaminophen) | M040353 | 1983 | [게보린정 197900277](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=197900277), [펜잘큐정 200810700](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200810700), [타이레놀정 202106092](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092) |
| 카페인무수물 (anhydrous caffeine) | M223183 | 2519 | [게보린정 197900277](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=197900277), [펜잘큐정 200810700](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200810700) |
| 아스피린 (acetylsalicylic acid) | M040355 | 2244 | [아스피린프로텍트정 200108429](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200108429), [바이엘아스피린정 200008591](https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200008591) |

The saved CID 2519 synonyms explicitly include anhydrous caffeine. A separate Penzal Q SPL also identifies its declared anhydrous caffeine with UNII 3G6A5W338E. That SPL corroborates the substance identity. The Korean record remains the source for the selected product composition. [DailyMed Penzal Q SPL XML](https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/84581b9a-a878-afcb-e053-2a91aa0acd10.xml)

Only these reviewed bindings receive molecular images in the Korean workspace. Live MFDS results use the generic ingredient category graphics. The build script retains these reviewed aliases when regenerating the molecule assets.

## Reuse information

- NCBI molecular data policy: https://www.ncbi.nlm.nih.gov/home/about/policies/#data — NCBI places no restrictions on use/distribution of molecular data, while expressly noting possible submitter intellectual-property claims. **This is not a blanket assertion that all PubChem content is CC0.**
- Only factual structure encodings/identifiers are used to generate these new diagrams; third-party article text, images, descriptive annotations and trademarks are not reproduced as artwork.
- RDKit is BSD 3-Clause licensed and permits commercial use subject to its terms: https://github.com/rdkit/rdkit/blob/master/license.txt . No RDKit binary or copied implementation is bundled with the app.
- Generated PNG depictions are original project outputs from chemical facts; they are not claimed to be downloaded CC0 artwork. No separate third-party image license is being relied on. Acknowledge PubChem/NCBI and RDKit as shown in the UI and this file.
- Prior Google-discovered supporting photo remains preserved in the repository but is not displayed in this design.

Colors identify ingredients only. Images use equal display boxes and are not proportional to dose, potency, toxicity or risk. 2D depictions are identity illustrations, not evidence of therapeutic equivalence or a model of the full product formulation.
