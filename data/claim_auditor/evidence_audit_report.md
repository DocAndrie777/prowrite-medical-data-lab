# Claim-to-Evidence Auditor report

## Benchmark scope

- 120 fully synthetic annotated claims
- 30 fully synthetic references
- 30 development claims used only to choose the threshold
- 90 held-out evaluation claims
- 5 planted identifier problems
- 7 reference rows flagged (duplicates can flag both records)

The DOI-like strings are local synthetic test identifiers. The offline
registry test does not assert that they are registered in the global DOI system.

## Held-out claim-support performance

| Metric | Result |
|---|---:|
| Accuracy | 90.0% |
| Precision | 91.1% |
| Recall | 89.1% |
| Specificity | 90.9% |
| F1 | 90.1% |
| False positives | 4 |
| False negatives | 5 |

## Performance by planted scenario

| Scenario | Claims | Correct | Accuracy |
|---|---:|---:|---:|
| contradictory_direction | 5 | 5 | 100.0% |
| identifier_mismatch | 5 | 5 | 100.0% |
| overstated_effect | 7 | 7 | 100.0% |
| supported_direct | 28 | 26 | 92.9% |
| supported_multi_citation | 6 | 6 | 100.0% |
| supported_paraphrase | 12 | 9 | 75.0% |
| unsupported_no_citation | 6 | 6 | 100.0% |
| wrong_intervention | 7 | 5 | 71.4% |
| wrong_outcome | 7 | 5 | 71.4% |
| wrong_population | 7 | 7 | 100.0% |

## What the tool checks

- citation-to-reference mapping;
- DOI syntax, normalization, duplicates, and offline registry presence;
- DOI-to-title metadata consistency;
- population, intervention, comparator, outcome, and design mismatches;
- direction-of-effect contradictions;
- numerical effect discrepancies; and
- low lexical and structured support scores.

## What still requires a human

- judging whether a paraphrase preserves scientific meaning;
- deciding whether an effect is clinically important;
- reading full text, tables, supplements, and corrections;
- resolving valid sources that are absent from the selected registry;
- reviewing false positives before accusing an author of fabrication; and
- approving every correction to the manuscript or reference list.

## Limitations

This is a deterministic teaching baseline evaluated on synthetic text. It
does not read PDFs, infer study quality, detect every form of negation,
replace a librarian, or validate production manuscripts. Accuracy from
this benchmark must not be generalized to journals, specialties, or models.
