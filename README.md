# ProWrite Medical Data Lab

[![Validate Data Lab](https://github.com/DocAndrie777/prowrite-medical-data-lab/actions/workflows/validate.yml/badge.svg)](https://github.com/DocAndrie777/prowrite-medical-data-lab/actions/workflows/validate.yml)

This directory is the publication-ready source for Channel 6 of the ProWrite Seven-Channel Medical Research Publishing System: a Quarto website deployed through GitHub Pages.

## Current release state

- Public source repository: <https://github.com/DocAndrie777/prowrite-medical-data-lab>
- **Health-Data Workflow Doctor** was reviewed and approved on 2026-07-26.
- **Systematic-Review Screening Copilot** is a draft pending human review.
- **Claim-to-Evidence Auditor** is a draft pending human review.
- **Unfinished Research Rescue System** is a draft pending human review.
- **AI Workflow Evidence Lab** is a draft pending human review.
- **Why a p-value is not enough** remains a prepublication draft and is
  excluded from production builds.
- GitHub Pages deployment remains guarded until the one-time destination setup
  is completed and `.publish-ready` is intentionally committed.
- Do not change any remaining `draft: true` value until Andrie Udal has
  executed the review checklist and personally approved that notebook.

The production credit, after genuine human review, is:

> Reviewed and approved by Andrie Udal, PhD, MSHDS<br>
> Healthcare Data Science Lead, ProWrite Medical Research Support

The credential is intentionally standardized here as `PhD, MSHDS`, matching `7publish.pdf` and the current source article. Do not introduce `Dr.` or `PhD Medicine` until the public credential standard has been resolved.

## What belongs here

Every notebook must:

1. State one analytical question, estimand, assumptions, and intended reader action.
2. Use only synthetic, public, licensed, or properly de-identified data.
3. Include a data dictionary, visible code, environment versions, diagnostics, and limitations.
4. Separate generated data, validation, analysis, and interpretation.
5. Pass the automated reproducibility checks.
6. Receive documented human review before the draft flag is removed.

Never publish client datasets, patient-level identifiers, confidential codebooks, unauthorized institutional information, or fabricated outcomes presented as observed evidence.

## Project map

```text
.
├── _quarto.yml                 Production configuration; drafts excluded
├── _quarto-review.yml          Review configuration; drafts visible
├── index.qmd                   Data Lab home page
├── about.qmd                   Scope, governance, and disclosures
├── reproducibility.qmd         Reproduction instructions
├── posts/                      Technical notebooks
├── data/                       Synthetic data and data dictionary
│   ├── workflow_doctor/        Dirty/clean registry, rules, audit, quarantine, reports
│   ├── screening_copilot/      Synthetic abstracts, decisions, queues, metrics, reports
│   ├── claim_auditor/          Synthetic claims, references, identifiers, audits, errors
│   ├── research_rescue/        Stalled-project cases, blocker rules, risks, action queue
│   └── ai_workflow_evidence_lab/ Paired workflow benchmark, protocol, failures, metrics
├── scripts/                    Deterministic generation and validation
├── tests/                      Automated data, metric, safety, and release checks
├── .github/workflows/          Validation and publishing automation
├── 12-week-editorial-queue.csv Weekly plan
└── publishing-log.csv          Publication and review record
```

## Local validation

Quarto 1.9.38 and Python 3.12 are the tested production targets.

```bash
python3 -m pip install -r requirements.txt
python3 scripts/generate_synthetic_trial.py
python3 scripts/generate_workflow_doctor_data.py
python3 scripts/health_data_workflow_doctor.py
python3 scripts/generate_screening_copilot_data.py
python3 scripts/systematic_review_screening_copilot.py
python3 scripts/generate_claim_auditor_data.py
python3 scripts/claim_to_evidence_auditor.py
python3 scripts/generate_research_rescue_cases.py
python3 scripts/unfinished_research_rescue.py
python3 scripts/generate_ai_workflow_benchmark.py
python3 scripts/ai_workflow_evidence_lab.py
python3 scripts/verify_reproducibility.py
python3 -m unittest discover -s tests -v
python3 scripts/check_release_metadata.py
quarto render --profile review
python3 scripts/check_rendered_site.py _review-site
```

The review build is written to `_review-site/`. The production build excludes draft notebooks:

```bash
quarto render
```

## One-time GitHub Pages setup

Use a dedicated public repository, with `prowrite-medical-data-lab` as the proposed repository name.

1. Sign in with `gh auth login`.
2. Create or connect the GitHub repository and push `main`.
3. In GitHub, allow Actions **Read and write permissions** under **Settings → Actions → General**.
4. From a clean `main` branch, run `quarto publish gh-pages --no-browser` once. Quarto uses this first publication to establish the `gh-pages` target.
5. Confirm the Pages URL and deployment.
6. Add an empty `.publish-ready` file, commit it, and push. Future pushes to `main` will validate and publish automatically.
7. Record the final notebook URL in `publishing-log.csv` and `crosslink-registry.csv`.

The `.publish-ready` guard deliberately prevents the workflow from attempting a public deployment before the first destination has been established. This follows Quarto's current [GitHub Pages guidance](https://quarto.org/docs/publishing/github-pages.html).

## Weekly release workflow

1. Select the next row in `12-week-editorial-queue.csv`.
2. Write the notebook with `draft: true`.
3. Generate or acquire authorized data and document the license/provenance.
4. Run all local validation commands.
5. Complete `editorial-checklist.md`.
6. Have Andrie personally verify the claims, code, outputs, references, credential, and disclosure.
7. Replace the pending-review notice with the approved credit, enter the review date, and set `draft: false`.
8. Commit and push to `main`; the workflow republishes the site.
9. Add the final URL to the source article only when the example adds genuine educational value.
10. Recheck the page and downloadable files after deployment, then update the publishing log.

## Disclosure rule

The first notebook materially used generative AI for structure, code drafting, and language refinement. Its production disclosure must retain that fact. AI is not listed as an author; the named human reviewer remains responsible for accuracy, integrity, originality, and approval.
