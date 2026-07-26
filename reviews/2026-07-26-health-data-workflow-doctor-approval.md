# Health-Data Workflow Doctor approval record

- Notebook: `posts/2026-07-26-health-data-workflow-doctor/index.qmd`
- Reviewer: Andrie Udal, PhD, MSHDS
- Role: Healthcare Data Science Lead, ProWrite Medical Research Support
- Review date: 2026-07-26
- Decision: Approved for public GitHub source release
- Data classification: Fully synthetic; no patient or client data
- Release commit: `3540274a0f5b2835b3278350f5f1ea0b17bace64`
- Validation run: <https://github.com/DocAndrie777/prowrite-medical-data-lab/actions/runs/30198371351>

## Recorded approval

Andrie Udal stated that the Health-Data Workflow Doctor had been reviewed and
approved for posting on GitHub. The release metadata was changed from
human-review pending to approved only after that explicit instruction.

## Automated evidence checked before release

- The deterministic generator reproduced the dirty dataset and planted-error
  manifest.
- The diagnostic pipeline produced 112 analysis-ready rows, quarantined 10
  source rows, removed one exact duplicate, and recorded 23 audit events.
- All nine Workflow Doctor validation tests passed.
- The notebook executed all seven code cells without error.
- Release-metadata validation passed.
- The rendered-site internal-link check passed.
- The published dirty CSV escapes its planted formula token to prevent formula
  injection when opened in spreadsheet software.

## Release boundary

This approval covers the Health-Data Workflow Doctor source, synthetic
datasets, audit artifacts, tests, and rendered notebook. It does not approve
the separate notebook `Why a p-value is not enough`, which remains a draft.
GitHub Pages deployment remains guarded until its one-time destination setup is
completed and `.publish-ready` is intentionally added.
