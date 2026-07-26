# AI Workflow Evidence Lab evidence package

This directory contains a paired, deterministic simulation comparing manual,
AI-only, and AI-plus-human workflows on 96 fully synthetic tasks.

## Reproduce

```bash
python3 scripts/generate_ai_workflow_benchmark.py
python3 scripts/ai_workflow_evidence_lab.py
python3 -m unittest tests/test_ai_workflow_evidence_lab.py -v
```

## Evidence files

- `synthetic_tasks.csv` defines 24 development and 72 held-out tasks.
- `benchmark_observations.csv` contains 288 paired workflow observations.
- `scoring_rubric.csv` publishes the four scoring dimensions and failure floors.
- `evaluation_protocol.json` locks the comparison and pass rule.
- `mode_comparison.csv` reports quality, pass rate, errors, time, effort, cost,
  and privacy-control failures by mode.
- `failure_cases.csv` makes failed held-out observations inspectable.
- `human_review_regressions.csv` exposes cases where AI-plus-human quality fell
  below the simulated manual score.
- `summary.json` and `benchmark_report.md` provide machine- and human-readable
  results.

These values do not evaluate a named model, real workers, patients, or a live
organization. They demonstrate how to design and audit a workflow comparison.
