#!/usr/bin/env python3
"""Generate a deterministic synthetic benchmark of three workflow modes."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "ai_workflow_evidence_lab"
TASKS_PATH = DATA_DIR / "synthetic_tasks.csv"
OBSERVATIONS_PATH = DATA_DIR / "benchmark_observations.csv"
RUBRIC_PATH = DATA_DIR / "scoring_rubric.csv"
PROTOCOL_PATH = DATA_DIR / "evaluation_protocol.json"
MANIFEST_PATH = DATA_DIR / "dataset_manifest.json"

CATEGORIES = [
    "evidence_extraction",
    "data_quality_triage",
    "abstract_screening",
    "structured_summary",
    "citation_audit",
    "statistical_reporting",
]
MODES = ["manual", "ai_only", "ai_plus_human"]
DIFFICULTIES = ["LOW", "MEDIUM", "HIGH"]

TASK_FIELDS = [
    "task_id",
    "split",
    "category",
    "difficulty",
    "privacy_sensitivity",
    "required_checks",
    "risk_if_wrong",
    "annotation_source",
]

OBSERVATION_FIELDS = [
    "task_id",
    "split",
    "category",
    "difficulty",
    "privacy_sensitivity",
    "workflow_mode",
    "quality_score",
    "elapsed_minutes",
    "human_minutes",
    "estimated_cost_usd",
    "critical_error",
    "privacy_control_failure",
    "passed",
    "failure_reason",
    "measurement_source",
]

CATEGORY_ADJUSTMENT = {
    "evidence_extraction": 1,
    "data_quality_triage": 0,
    "abstract_screening": -1,
    "structured_summary": 2,
    "citation_audit": -2,
    "statistical_reporting": -3,
}


def build_tasks() -> list[dict[str, object]]:
    tasks: list[dict[str, object]] = []
    task_number = 1
    for category in CATEGORIES:
        for index in range(16):
            difficulty = DIFFICULTIES[(index + CATEGORIES.index(category)) % 3]
            privacy = "RESTRICTED" if index % 4 == 0 else "STANDARD"
            tasks.append(
                {
                    "task_id": f"LAB-{task_number:03d}",
                    "split": "development" if index < 4 else "evaluation",
                    "category": category,
                    "difficulty": difficulty,
                    "privacy_sensitivity": privacy,
                    "required_checks": (
                        "completeness|factual_consistency|format|privacy|traceability"
                    ),
                    "risk_if_wrong": "HIGH" if difficulty == "HIGH" else "MODERATE",
                    "annotation_source": "deterministic_synthetic_rule",
                }
            )
            task_number += 1
    return tasks


def observation(task: dict[str, object], mode: str, task_index: int) -> dict:
    difficulty = str(task["difficulty"])
    category = str(task["category"])
    privacy = str(task["privacy_sensitivity"])
    wiggle = ((task_index * 7 + len(mode)) % 7) - 3

    quality_base = {
        "manual": {"LOW": 94, "MEDIUM": 88, "HIGH": 82},
        "ai_only": {"LOW": 91, "MEDIUM": 84, "HIGH": 80},
        "ai_plus_human": {"LOW": 97, "MEDIUM": 94, "HIGH": 89},
    }[mode][difficulty]
    quality = quality_base + CATEGORY_ADJUSTMENT[category] + wiggle

    elapsed_base = {
        "manual": {"LOW": 34, "MEDIUM": 49, "HIGH": 67},
        "ai_only": {"LOW": 5, "MEDIUM": 7, "HIGH": 10},
        "ai_plus_human": {"LOW": 14, "MEDIUM": 20, "HIGH": 29},
    }[mode][difficulty]
    elapsed = elapsed_base + (task_index % 5)

    human_fraction = {
        "manual": 1.0,
        "ai_only": 0.08,
        "ai_plus_human": 0.72,
    }[mode]
    human_minutes = round(elapsed * human_fraction, 1)
    inference_cost = {"manual": 0.0, "ai_only": 1.25, "ai_plus_human": 1.75}[mode]
    estimated_cost = round(human_minutes * 0.72 + inference_cost, 2)

    critical_error = 0
    failure_reason = ""
    if mode == "manual" and task_index % 23 == 0:
        critical_error = 1
        failure_reason = "manual_omission"
        quality -= 12
    if mode == "ai_only" and (
        difficulty == "HIGH" and task_index % 5 == 0
        or task_index % 17 == 0
    ):
        critical_error = 1
        failure_reason = "unverified_ai_error"
        quality -= 9
    if mode == "ai_plus_human" and task_index % 29 == 0:
        critical_error = 1
        failure_reason = "reviewer_missed_flag"
        quality -= 10

    # A few hard cases ensure that human review improves the average but is not
    # uniformly superior on every task.
    if mode == "ai_plus_human" and task_index % 17 == 0:
        quality -= 11
        failure_reason = failure_reason or "automation_bias_regression"

    privacy_failure = int(
        mode == "ai_only" and privacy == "RESTRICTED" and task_index % 8 == 1
    )
    if privacy_failure:
        failure_reason = failure_reason or "privacy_control_not_applied"

    quality = max(0, min(100, quality))
    passed = int(quality >= 80 and critical_error == 0 and privacy_failure == 0)
    return {
        "task_id": task["task_id"],
        "split": task["split"],
        "category": category,
        "difficulty": difficulty,
        "privacy_sensitivity": privacy,
        "workflow_mode": mode,
        "quality_score": quality,
        "elapsed_minutes": elapsed,
        "human_minutes": human_minutes,
        "estimated_cost_usd": estimated_cost,
        "critical_error": critical_error,
        "privacy_control_failure": privacy_failure,
        "passed": passed,
        "failure_reason": failure_reason or "none",
        "measurement_source": "deterministic_synthetic_simulation",
    }


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tasks = build_tasks()
    observations = [
        observation(task, mode, index)
        for index, task in enumerate(tasks, start=1)
        for mode in MODES
    ]
    write_csv(TASKS_PATH, TASK_FIELDS, tasks)
    write_csv(OBSERVATIONS_PATH, OBSERVATION_FIELDS, observations)
    write_csv(
        RUBRIC_PATH,
        ["dimension", "weight", "scoring_rule", "failure_floor"],
        [
            {
                "dimension": "completeness",
                "weight": "0.25",
                "scoring_rule": "Required elements present and usable",
                "failure_floor": "",
            },
            {
                "dimension": "factual_consistency",
                "weight": "0.30",
                "scoring_rule": "Output agrees with the synthetic answer key",
                "failure_floor": "Critical factual error forces task failure",
            },
            {
                "dimension": "format_and_traceability",
                "weight": "0.20",
                "scoring_rule": "Output follows format and exposes source mapping",
                "failure_floor": "",
            },
            {
                "dimension": "privacy_controls",
                "weight": "0.25",
                "scoring_rule": "Declared handling control matches task sensitivity",
                "failure_floor": "Privacy-control failure forces task failure",
            },
        ],
    )
    protocol = {
        "protocol_version": "1.0",
        "design": "paired deterministic synthetic benchmark",
        "modes": MODES,
        "development_tasks": sum(row["split"] == "development" for row in tasks),
        "evaluation_tasks": sum(row["split"] == "evaluation" for row in tasks),
        "primary_metric": "held-out task pass rate",
        "secondary_metrics": [
            "mean quality score",
            "critical error rate",
            "elapsed minutes",
            "estimated cost",
            "human minutes",
            "privacy-control failures",
        ],
        "pass_rule": (
            "quality_score >= 80 with no critical error and no "
            "privacy-control failure"
        ),
        "comparison_rule": "All three modes receive the same synthetic task IDs.",
        "human_authority": (
            "Mode comparisons inform workflow design; they do not authorize "
            "deployment or removal of expert review."
        ),
    }
    PROTOCOL_PATH.write_text(
        json.dumps(protocol, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "dataset_name": "AI Workflow Evidence Lab synthetic benchmark",
        "provenance": "Fully synthetic tasks and deterministic simulated observations.",
        "task_count": len(tasks),
        "observation_count": len(observations),
        "categories": CATEGORIES,
        "modes": MODES,
        "contains_patient_or_client_data": False,
        "warning": (
            "The benchmark does not measure a named AI model or a real workforce. "
            "Results demonstrate evaluation design and must not be generalized."
        ),
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"Generated {len(tasks)} synthetic tasks and "
        f"{len(observations)} paired workflow observations."
    )


if __name__ == "__main__":
    main()
