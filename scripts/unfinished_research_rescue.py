#!/usr/bin/env python3
"""Diagnose synthetic stalled-research cases and recommend the next action."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from generate_research_rescue_cases import ACTIONS, DATA_DIR, ROOT


INPUT_PATH = DATA_DIR / "synthetic_case_studies.csv"
RESULTS_PATH = DATA_DIR / "diagnostic_results.csv"
QUEUE_PATH = DATA_DIR / "priority_queue.csv"
FALSE_DIAGNOSES_PATH = DATA_DIR / "false_diagnoses.csv"
SUMMARY_PATH = DATA_DIR / "summary.json"
REPORT_PATH = DATA_DIR / "rescue_report.md"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def score_blockers(row: dict[str, str]) -> dict[str, float]:
    scores = {name: 0.0 for name in ACTIONS}
    if row["ethics_status"] != "approved":
        scores["ethics_dependency"] += 9
        scores["ethics_dependency"] += 0.8 * int(row["blocked_task_count"])
    if row["data_dictionary_complete"] == "0":
        scores["data_definition_gap"] += 6
    if row["source_mapping_complete"] == "0":
        scores["data_definition_gap"] += 5
    scores["decision_ownership_gap"] += 1.1 * int(row["unresolved_decisions"])
    if row["decision_owner_assigned"] == "0":
        scores["decision_ownership_gap"] += 5
    if row["analysis_plan_locked"] == "0":
        scores["analysis_plan_gap"] += 6
    if row["primary_outcome_locked"] == "0":
        scores["analysis_plan_gap"] += 5
    if row["project_stage"] == "analysis":
        scores["analysis_plan_gap"] += 1
    scores["scope_creep"] += 1.5 * int(row["scope_change_count"])
    if row["minimum_viable_scope_frozen"] == "0":
        scores["scope_creep"] += 5
    if row["analysis_complete"] == "1" and int(
        row["manuscript_sections_complete"]
    ) < 3:
        scores["writing_bottleneck"] += 10
    if row["project_stage"] == "writing":
        scores["writing_bottleneck"] += 2
    scores["coordination_overload"] += 0.8 * int(row["dependency_count"])
    scores["coordination_overload"] += 1.2 * int(row["blocked_task_count"])
    if int(row["owner_hours_per_week"]) <= 4:
        scores["coordination_overload"] += 4
    if row["project_stage"] == "submission":
        scores["submission_readiness"] += 7
    if row["reporting_checklist_complete"] == "0" and int(
        row["manuscript_sections_complete"]
    ) >= 5:
        scores["submission_readiness"] += 6
    return scores


def risk_score(row: dict[str, str]) -> int:
    score = (
        12
        + 0.60 * int(row["days_stalled"])
        + 4.7 * int(row["blocked_task_count"])
        + 2.2 * int(row["dependency_count"])
        + 1.5 * int(row["unresolved_decisions"])
    )
    if int(row["deadline_days"]) <= 14:
        score += 11
    if int(row["scope_change_count"]) >= 4:
        score += 7
    if row["decision_owner_assigned"] == "0":
        score += 5
    return min(100, round(score))


def risk_tier(score: int) -> str:
    if score >= 70:
        return "HIGH"
    if score >= 45:
        return "MODERATE"
    return "LOW"


def diagnose(row: dict[str, str]) -> dict[str, object]:
    scores = score_blockers(row)
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    blocker, top_score = ordered[0]
    second_score = ordered[1][1]
    predicted_risk = risk_score(row)
    confidence_gap = round(top_score - second_score, 1)
    return {
        **row,
        "predicted_primary_blocker": blocker,
        "recommended_next_action": ACTIONS[blocker][0],
        "diagnostic_reasoning": ACTIONS[blocker][1],
        "predicted_risk_score": predicted_risk,
        "predicted_risk_tier": risk_tier(predicted_risk),
        "confidence_gap": confidence_gap,
        "human_review_required": "YES",
        "blocker_correct": int(blocker == row["gold_primary_blocker"]),
        "action_correct": int(ACTIONS[blocker][0] == row["gold_next_action"]),
        "risk_absolute_error": abs(predicted_risk - int(row["gold_risk_score"])),
    }


def safe_rate(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def build_summary(results: list[dict[str, object]]) -> dict:
    evaluation = [row for row in results if row["split"] == "evaluation"]
    true_high = [row for row in evaluation if row["gold_risk_tier"] == "HIGH"]
    detected_high = [
        row for row in true_high if row["predicted_risk_tier"] == "HIGH"
    ]
    false_high = [
        row
        for row in evaluation
        if row["gold_risk_tier"] != "HIGH"
        and row["predicted_risk_tier"] == "HIGH"
    ]
    false_diagnoses = [row for row in evaluation if not row["blocker_correct"]]
    blocker_counts = Counter(
        str(row["predicted_primary_blocker"]) for row in evaluation
    )
    return {
        "project": "Unfinished Research Rescue System",
        "case_count": len(results),
        "development_cases": sum(row["split"] == "development" for row in results),
        "evaluation_cases": len(evaluation),
        "evaluation_metrics": {
            "primary_blocker_accuracy": safe_rate(
                sum(int(row["blocker_correct"]) for row in evaluation),
                len(evaluation),
            ),
            "next_action_accuracy": safe_rate(
                sum(int(row["action_correct"]) for row in evaluation),
                len(evaluation),
            ),
            "high_risk_recall": safe_rate(len(detected_high), len(true_high)),
            "high_risk_false_positive_count": len(false_high),
            "mean_absolute_risk_error": (
                sum(int(row["risk_absolute_error"]) for row in evaluation)
                / len(evaluation)
            ),
            "false_diagnosis_count": len(false_diagnoses),
        },
        "evaluation_predicted_blockers": dict(sorted(blocker_counts.items())),
        "governance": {
            "human_final_authority": True,
            "automatic_project_changes": False,
            "automatic_ethics_or_statistical_decisions": False,
            "synthetic_cases_only": True,
        },
    }


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def render_report(summary: dict, false_diagnoses: list[dict]) -> str:
    metrics = summary["evaluation_metrics"]
    lines = [
        "# Unfinished Research Rescue System report",
        "",
        "This report evaluates a deterministic workflow-diagnosis baseline on fully synthetic stalled-research cases.",
        "",
        "## Held-out results",
        "",
        f"- Primary-blocker accuracy: {metrics['primary_blocker_accuracy']:.1%}",
        f"- Next-action accuracy: {metrics['next_action_accuracy']:.1%}",
        f"- High-risk recall: {metrics['high_risk_recall']:.1%}",
        f"- High-risk false positives: {metrics['high_risk_false_positive_count']}",
        f"- Mean absolute risk-score error: {metrics['mean_absolute_risk_error']:.1f} points",
        f"- False diagnoses: {metrics['false_diagnosis_count']}",
        "",
        "## False diagnoses",
        "",
        "| Case | Gold blocker | Predicted blocker | Confidence gap |",
        "|---|---|---|---:|",
    ]
    for row in false_diagnoses:
        lines.append(
            f"| `{row['case_id']}` | {row['gold_primary_blocker']} | "
            f"{row['predicted_primary_blocker']} | {row['confidence_gap']} |"
        )
    lines.extend(
        [
            "",
            "## What still requires a human",
            "",
            "- Confirm whether the recorded blocker is current, consequential, and within the team's control.",
            "- Decide whether ethics, statistical, contractual, or institutional review is required.",
            "- Reconcile competing priorities and assign accountable owners.",
            "- Approve any change to objectives, data, analysis, authorship, or submission strategy.",
            "",
            "## Limitations",
            "",
            "- The cases and annotations are fully synthetic and reflect eight deliberately simplified blocker patterns.",
            "- Risk scores are transparent prioritization aids, not validated forecasts of project completion.",
            "- The tool does not inspect real protocols, contracts, ethics correspondence, datasets, or manuscripts.",
            "- Secondary blockers can overpower the planted primary blocker, as the false-diagnosis table demonstrates.",
            "- Performance must not be generalized to real research teams without local validation and human review.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Diagnose deterministic synthetic stalled-research cases and emit "
            "a risk-prioritized human review queue."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=INPUT_PATH,
        help="Synthetic case-study CSV to diagnose.",
    )
    args = parser.parse_args()

    rows = read_csv(args.input)
    results = [diagnose(row) for row in rows]
    evaluation = [row for row in results if row["split"] == "evaluation"]
    false_diagnoses = [row for row in evaluation if not row["blocker_correct"]]
    queue = sorted(
        evaluation,
        key=lambda row: (
            -int(row["predicted_risk_score"]),
            float(row["confidence_gap"]),
            str(row["case_id"]),
        ),
    )
    summary = build_summary(results)

    result_fields = list(results[0])
    write_csv(RESULTS_PATH, result_fields, results)
    write_csv(QUEUE_PATH, result_fields, queue)
    write_csv(FALSE_DIAGNOSES_PATH, result_fields, false_diagnoses)
    SUMMARY_PATH.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    REPORT_PATH.write_text(
        render_report(summary, false_diagnoses),
        encoding="utf-8",
    )
    metrics = summary["evaluation_metrics"]
    print(
        "Research rescue benchmark: "
        f"{metrics['primary_blocker_accuracy']:.1%} blocker accuracy; "
        f"{metrics['high_risk_recall']:.1%} high-risk recall; "
        f"{metrics['false_diagnosis_count']} false diagnoses."
    )


if __name__ == "__main__":
    main()
