# Claim-to-Evidence Auditor evidence package

This directory contains a deterministic, fully synthetic benchmark for auditing
whether manuscript claims are supported by their cited references.

No patient records, client manuscripts, copyrighted abstracts, or confidential
reference libraries are used.

## Reproduce

From the repository root:

```bash
python3 scripts/generate_claim_auditor_data.py
python3 scripts/claim_to_evidence_auditor.py
python3 -m unittest tests/test_claim_to_evidence_auditor.py -v
```

## Source and annotation files

- `annotated_claims.csv` contains 30 development claims and 90 held-out
  evaluation claims with synthetic ground-truth labels and rationales.
- `synthetic_references.csv` contains 30 synthetic references, structured
  evidence fields, and five deliberately planted identifier problems.
- `offline_doi_registry.csv` is a local synthetic metadata registry.
- `synthetic_manuscript_excerpt.md` shows how a subset looks in manuscript form.
- `dataset_manifest.json` records provenance, scenario counts, and source hashes.

The `10.99999/prowrite.ceta.*` strings are synthetic local test identifiers.
They are used to test DOI normalization, syntax, duplication, registry lookup,
and title matching without network variability. Their presence does not assert
registration in the global DOI system.

## Generated audit evidence

- `reference_identifier_audit.csv` records DOI syntax, normalization, duplicate,
  offline-registry, and title-metadata checks.
- `claim_audit_results.csv` contains every development and evaluation prediction.
- `threshold_selection.csv` shows development-only threshold selection.
- `false_positives.csv` and `false_negatives.csv` make benchmark errors visible.
- `human_review_queue.csv` contains every held-out claim the tool did not clear.
- `summary.json` contains machine-readable metrics and governance declarations.
- `evidence_audit_report.md` is the human-readable audit report.

## Safety boundary

`SUPPORTED` means only that this deterministic teaching baseline cleared its
limited rules on this synthetic benchmark. `NEEDS_REVIEW` is not an allegation
of fabrication. The tool never edits a manuscript, removes a reference, or
accuses an author. A qualified human must inspect the source and make the final
decision.
