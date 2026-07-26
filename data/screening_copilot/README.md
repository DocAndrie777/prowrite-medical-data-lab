# Systematic-Review Screening Copilot evidence package

This directory contains the reproducible evidence behind the
**Systematic-Review Screening Copilot** demonstration.

The benchmark is entirely synthetic. It is designed to show how a workflow can
compare manual dual screening, AI-only screening, and AI-assisted human
screening without exposing patient data, client data, copyrighted abstracts, or
confidential review records.

## Reproduce the package

From the repository root:

```bash
python3 scripts/generate_screening_copilot_data.py
python3 scripts/systematic_review_screening_copilot.py
python3 -m unittest tests/test_systematic_review_screening_copilot.py -v
```

The first script creates the abstract benchmark and the prespecified inclusion
criteria. The second trains a transparent Naive Bayes baseline on the
calibration split, evaluates it only on the held-out split, simulates the two
human-review workflows, and regenerates every comparison artifact below.

## Evidence map

| File | Purpose |
|---|---|
| `synthetic_abstracts.csv` | Forty calibration records plus 180 held-out screening records and their synthetic criterion-standard labels. |
| `eligibility_criteria.json` | Prespecified population, intervention, comparator, outcome, design, duration, and report-status criteria. |
| `dataset_manifest.json` | Seed, split sizes, class balance, scenario counts, provenance, and intended use. |
| `manual_reviews.csv` | Simulated independent reviewer decisions, disagreements, and adjudicated outcomes. |
| `ai_only_decisions.csv` | Model probability, decision, confidence band, influential features, and error type for each held-out record. |
| `ai_plus_human_decisions.csv` | AI recommendation, human decisions, review routing, overrides, and final decision. |
| `human_review_queue.csv` | Records routed to a second person using observable uncertainty and safety cues. |
| `missed_eligible_studies.csv` | Every eligible study missed by AI-only screening. |
| `strategy_metrics.csv` | Recall, precision, agreement, kappa, time, cost, workload, and false-negative counts. |
| `time_cost_assumptions.json` | All illustrative timing and cost inputs used in the comparison. |
| `summary.json` | Machine-readable headline results and limitations. |
| `comparison_report.md` | Human-readable before-and-after comparison. |

## Safety boundary

This is an educational workflow benchmark, not a validated systematic-review
screening system. The human decisions, timings, and costs are deterministic
scenario inputs—not observations. The text classifier is a transparent
baseline, not a claim about any commercial product or foundation model.

For a real review, the team must validate performance on its own protocol and
search results, document model and threshold changes, retain screening reasons,
apply duplicate processes where required, and keep accountable experts in
control of final eligibility decisions.
