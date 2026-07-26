# AI Workflow Evidence Lab benchmark report

This report compares three workflow modes on the same held-out, fully synthetic tasks.

## Mode comparison

| Mode | Quality | Pass rate | Critical errors | Time | Human effort | Cost | Privacy failures |
|---|---:|---:|---:|---:|---:|---:|---:|
| manual | 89.8 | 94.4% | 5.6% | 52.0 min | 52.0 min | $37.41 | 0 |
| ai_only | 80.6 | 50.0% | 9.7% | 9.3 min | 0.7 min | $1.78 | 6 |
| ai_plus_human | 95.1 | 95.8% | 4.2% | 23.0 min | 16.5 min | $13.65 | 0 |

## Paired result

Compared with the simulated manual workflow, the AI-plus-human workflow had:

- a +5.3-point mean quality difference;
- 55.8% lower elapsed time;
- 68.2% lower human effort;
- 63.5% lower estimated cost; and
- a +1.4% pass-rate difference.

Human review still regressed below the manual quality score on 4 held-out tasks.

## Interpretation boundary

The benchmark demonstrates how to compare workflows; it does not establish that a named AI product is safe, effective, cheaper, or appropriate for deployment. The measurements are deterministic simulations, not observations of real workers or patients.

## Limitations

- Tasks, outputs, time, cost, error, and privacy-control events are fully synthetic.
- The cost model uses a declared teaching assumption and excludes procurement, integration, training, monitoring, and incident response.
- Aggregate averages can conceal category-specific failures and high-consequence errors.
- Human review can miss errors or introduce automation bias; it is a control that must itself be evaluated.
- A real deployment requires locally representative tasks, blinded scoring where feasible, uncertainty analysis, privacy review, and ongoing monitoring.
