# Systematic-Review Screening Copilot comparison

## Scope

The held-out benchmark contains 180 synthetic abstracts. 36 are eligible under the prespecified criteria.

## Strategy comparison

| Strategy | Recall | Precision | Agreement with gold | Human minutes | Estimated cost* | Missed eligible |
|---|---:|---:|---:|---:|---:|---:|
| Manual dual review | 100.0% | 100.0% | 100.0% | 549.0 | $686.25 | 0 |
| AI only | 77.8% | 93.3% | 94.4% | 0.0 | $4.50 | 8 |
| AI plus human | 100.0% | 100.0% | 100.0% | 305.8 | $386.75 | 0 |

*Time and cost values are scenario calculations from the committed assumption file, not observed performance or vendor pricing.

## Safety finding

The AI-only strategy missed 8 eligible studies. Each false negative is listed in `missed_eligible_studies.csv`.
The copilot routed 107 records to secondary human review and recorded 10 human overrides of the AI recommendation.
Under the declared assumptions, AI-plus-human review used 44.3% fewer human reviewer minutes and cost 43.6% less than simulated manual dual review while retaining a human final decision for every abstract.

## Interpretation boundary

The benchmark is a deterministic teaching simulation. It does not estimate production accuracy, reviewer speed, staffing cost, or the performance of any commercial model. A real review requires protocol-specific validation, duplicate processes where required, full auditability, and accountable domain experts.
