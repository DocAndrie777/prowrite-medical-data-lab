# Unfinished Research Rescue System evidence package

This directory contains 72 deterministic, fully synthetic stalled-research
case studies. No patient, client, institutional, contract, ethics, or manuscript
data are used.

## Reproduce

```bash
python3 scripts/generate_research_rescue_cases.py
python3 scripts/unfinished_research_rescue.py
python3 -m unittest tests/test_unfinished_research_rescue.py -v
```

## Evidence files

- `synthetic_case_studies.csv` contains 24 development and 48 held-out cases.
- `action_playbook.csv` documents eight blocker-to-action rules.
- `diagnostic_results.csv` contains every blocker, action, risk, and confidence
  prediction.
- `priority_queue.csv` orders held-out cases by predicted risk.
- `false_diagnoses.csv` exposes every held-out primary-blocker error.
- `summary.json` provides machine-readable metrics and governance declarations.
- `rescue_report.md` reports results, human responsibilities, and limitations.

The system is a transparent triage demonstration, not a validated project
completion forecast. It never changes a project, approves an analysis, or makes
an ethics decision. A human investigator remains accountable for the diagnosis
and the next action.
