# Unfinished Research Rescue System report

This report evaluates a deterministic workflow-diagnosis baseline on fully synthetic stalled-research cases.

## Held-out results

- Primary-blocker accuracy: 87.5%
- Next-action accuracy: 87.5%
- High-risk recall: 88.9%
- High-risk false positives: 0
- Mean absolute risk-score error: 3.0 points
- False diagnoses: 6

## False diagnoses

| Case | Gold blocker | Predicted blocker | Confidence gap |
|---|---|---|---:|
| `RESCUE-009` | ethics_dependency | scope_creep | 2.6 |
| `RESCUE-018` | data_definition_gap | scope_creep | 3.0 |
| `RESCUE-027` | decision_ownership_gap | scope_creep | 3.5 |
| `RESCUE-036` | analysis_plan_gap | scope_creep | 2.0 |
| `RESCUE-054` | writing_bottleneck | scope_creep | 2.0 |
| `RESCUE-072` | submission_readiness | scope_creep | 1.0 |

## What still requires a human

- Confirm whether the recorded blocker is current, consequential, and within the team's control.
- Decide whether ethics, statistical, contractual, or institutional review is required.
- Reconcile competing priorities and assign accountable owners.
- Approve any change to objectives, data, analysis, authorship, or submission strategy.

## Limitations

- The cases and annotations are fully synthetic and reflect eight deliberately simplified blocker patterns.
- Risk scores are transparent prioritization aids, not validated forecasts of project completion.
- The tool does not inspect real protocols, contracts, ethics correspondence, datasets, or manuscripts.
- Secondary blockers can overpower the planted primary blocker, as the false-diagnosis table demonstrates.
- Performance must not be generalized to real research teams without local validation and human review.
