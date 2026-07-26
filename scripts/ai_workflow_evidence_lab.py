#!/usr/bin/env python3
"""Analyze the synthetic AI Workflow Evidence Lab benchmark."""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

from generate_ai_workflow_benchmark import DATA_DIR, MODES


OBSERVATIONS_PATH = DATA_DIR / "benchmark_observations.csv"
COMPARISON_PATH = DATA_DIR / "mode_comparison.csv"
FAILURES_PATH = DATA_DIR / "failure_cases.csv"
REGRESSIONS_PATH = DATA_DIR / "human_review_regressions.csv"
SUMMARY_PATH = DATA_DIR / "summary.json"
REPORT_PATH = DATA_DIR / "benchmark_report.md"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def rate(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def summarize_mode(rows: list[dict[str, str]]) -> dict[str, float | int | str]:
    count = len(rows)
    return {
        "workflow_mode": rows[0]["workflow_mode"],
        "task_count": count,
        "mean_quality_score": round(
            statistics.fmean(float(row["quality_score"]) for row in rows), 2
        ),
        "task_pass_rate": round(
            rate(sum(int(row["passed"]) for row in rows), count), 4
        ),
        "critical_error_rate": round(
            rate(sum(int(row["critical_error"]) for row in rows), count), 4
        ),
        "mean_elapsed_minutes": round(
            statistics.fmean(float(row["elapsed_minutes"]) for row in rows), 2
        ),
        "mean_human_minutes": round(
            statistics.fmean(float(row["human_minutes"]) for row in rows), 2
        ),
        "mean_estimated_cost_usd": round(
            statistics.fmean(float(row["estimated_cost_usd"]) for row in rows), 2
        ),
        "privacy_control_failures": sum(
            int(row["privacy_control_failure"]) for row in rows
        ),
    }


def main() -> None:
    observations = read_csv(OBSERVATIONS_PATH)
    evaluation = [row for row in observations if row["split"] == "evaluation"]
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in evaluation:
        grouped[row["workflow_mode"]].append(row)
    comparisons = [summarize_mode(grouped[mode]) for mode in MODES]
    comparison_by_mode = {row["workflow_mode"]: row for row in comparisons}

    paired: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
    for row in evaluation:
        paired[row["task_id"]][row["workflow_mode"]] = row
    regressions = []
    for task_id, modes in sorted(paired.items()):
        manual_quality = int(modes["manual"]["quality_score"])
        assisted_quality = int(modes["ai_plus_human"]["quality_score"])
        if assisted_quality < manual_quality:
            regressions.append(
                {
                    **modes["ai_plus_human"],
                    "manual_quality_score": manual_quality,
                    "assisted_quality_score": assisted_quality,
                    "quality_difference": assisted_quality - manual_quality,
                }
            )

    failures = [
        row
        for row in evaluation
        if row["passed"] == "0"
        or row["critical_error"] == "1"
        or row["privacy_control_failure"] == "1"
    ]

    manual = comparison_by_mode["manual"]
    assisted = comparison_by_mode["ai_plus_human"]
    ai_only = comparison_by_mode["ai_only"]
    summary = {
        "project": "AI Workflow Evidence Lab",
        "evaluation_task_count": len(paired),
        "evaluation_observation_count": len(evaluation),
        "mode_metrics": comparison_by_mode,
        "paired_comparisons": {
            "ai_plus_human_vs_manual": {
                "quality_score_difference": round(
                    float(assisted["mean_quality_score"])
                    - float(manual["mean_quality_score"]),
                    2,
                ),
                "elapsed_time_reduction": round(
                    1
                    - float(assisted["mean_elapsed_minutes"])
                    / float(manual["mean_elapsed_minutes"]),
                    4,
                ),
                "human_effort_reduction": round(
                    1
                    - float(assisted["mean_human_minutes"])
                    / float(manual["mean_human_minutes"]),
                    4,
                ),
                "estimated_cost_reduction": round(
                    1
                    - float(assisted["mean_estimated_cost_usd"])
                    / float(manual["mean_estimated_cost_usd"]),
                    4,
                ),
                "task_pass_rate_difference": round(
                    float(assisted["task_pass_rate"])
                    - float(manual["task_pass_rate"]),
                    4,
                ),
            },
            "ai_only_vs_ai_plus_human": {
                "quality_score_difference": round(
                    float(ai_only["mean_quality_score"])
                    - float(assisted["mean_quality_score"]),
                    2,
                ),
                "task_pass_rate_difference": round(
                    float(ai_only["task_pass_rate"])
                    - float(assisted["task_pass_rate"]),
                    4,
                ),
                "additional_privacy_control_failures": int(
                    ai_only["privacy_control_failures"]
                )
                - int(assisted["privacy_control_failures"]),
            },
        },
        "human_review_regression_count": len(regressions),
        "governance": {
            "synthetic_simulation_only": True,
            "named_model_evaluated": False,
            "real_workforce_evaluated": False,
            "human_deployment_approval_required": True,
            "privacy_failures_are_simulated": True,
        },
    }

    fieldnames = list(comparisons[0])
    with COMPARISON_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(comparisons)

    failure_fields = list(evaluation[0])
    with FAILURES_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=failure_fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(failures)

    regression_fields = failure_fields + [
        "manual_quality_score",
        "assisted_quality_score",
        "quality_difference",
    ]
    with REGRESSIONS_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=regression_fields,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(regressions)

    SUMMARY_PATH.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    REPORT_PATH.write_text(render_report(summary), encoding="utf-8")
    print(
        "AI workflow benchmark: "
        f"manual pass {manual['task_pass_rate']:.1%}; "
        f"AI-only pass {ai_only['task_pass_rate']:.1%}; "
        f"AI-plus-human pass {assisted['task_pass_rate']:.1%}."
    )


def render_report(summary: dict) -> str:
    metrics = summary["mode_metrics"]
    paired = summary["paired_comparisons"]["ai_plus_human_vs_manual"]
    lines = [
        "# AI Workflow Evidence Lab benchmark report",
        "",
        "This report compares three workflow modes on the same held-out, fully synthetic tasks.",
        "",
        "## Mode comparison",
        "",
        "| Mode | Quality | Pass rate | Critical errors | Time | Human effort | Cost | Privacy failures |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in MODES:
        row = metrics[mode]
        lines.append(
            f"| {mode} | {row['mean_quality_score']:.1f} | "
            f"{row['task_pass_rate']:.1%} | {row['critical_error_rate']:.1%} | "
            f"{row['mean_elapsed_minutes']:.1f} min | "
            f"{row['mean_human_minutes']:.1f} min | "
            f"${row['mean_estimated_cost_usd']:.2f} | "
            f"{row['privacy_control_failures']} |"
        )
    lines.extend(
        [
            "",
            "## Paired result",
            "",
            "Compared with the simulated manual workflow, the AI-plus-human workflow had:",
            "",
            f"- a {paired['quality_score_difference']:+.1f}-point mean quality difference;",
            f"- {paired['elapsed_time_reduction']:.1%} lower elapsed time;",
            f"- {paired['human_effort_reduction']:.1%} lower human effort;",
            f"- {paired['estimated_cost_reduction']:.1%} lower estimated cost; and",
            f"- a {paired['task_pass_rate_difference']:+.1%} pass-rate difference.",
            "",
            f"Human review still regressed below the manual quality score on {summary['human_review_regression_count']} held-out tasks.",
            "",
            "## Interpretation boundary",
            "",
            "The benchmark demonstrates how to compare workflows; it does not establish that a named AI product is safe, effective, cheaper, or appropriate for deployment. The measurements are deterministic simulations, not observations of real workers or patients.",
            "",
            "## Limitations",
            "",
            "- Tasks, outputs, time, cost, error, and privacy-control events are fully synthetic.",
            "- The cost model uses a declared teaching assumption and excludes procurement, integration, training, monitoring, and incident response.",
            "- Aggregate averages can conceal category-specific failures and high-consequence errors.",
            "- Human review can miss errors or introduce automation bias; it is a control that must itself be evaluated.",
            "- A real deployment requires locally representative tasks, blinded scoring where feasible, uncertainty analysis, privacy review, and ongoing monitoring.",
            "",
        ]
    )
    return "\n".join(lines)


if __name__ == "__main__":
    main()
