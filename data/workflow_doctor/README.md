# Health-Data Workflow Doctor evidence package

This directory contains a fully synthetic, deterministic demonstration of
defensive health-data cleaning. No patient, client, hospital, or study data
were used.

## Files

- `synthetic_health_registry_dirty.csv` — 120 synthetic base records plus three
  deliberately added duplicate rows and other planted cell errors.
- `planted_error_manifest.csv` — ground truth used only by validation tests,
  not by the cleaning decisions.
- `data_rules.csv` — rule definitions, severity, automatic action, and
  rationale.
- `synthetic_health_registry_clean.csv` — analysis-ready records after safe
  deterministic repairs.
- `quarantined_rows.csv` — ambiguous, conflicting, incomplete, or implausible
  source rows withheld from analysis.
- `audit_log.csv` — field- and row-level record of every detected action.
- `summary.json` — machine-readable before-and-after counts and validation
  results.
- `before_after_report.md` — human-readable diagnostic report.

The planted spreadsheet-formula value is prefixed with an apostrophe so the
downloadable CSV demonstrates detection without creating a formula-injection
hazard when opened in spreadsheet software.

## Reproduce

From the repository root:

```bash
python3 scripts/generate_workflow_doctor_data.py
python3 scripts/health_data_workflow_doctor.py
python3 -m unittest discover -s tests -v
```

The clean output is not produced by guessing. Safe aliases and representations
are normalized; exact duplicate copies are removed; records requiring source
verification or human judgment are quarantined.
