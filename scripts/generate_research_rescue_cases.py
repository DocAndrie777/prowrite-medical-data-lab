#!/usr/bin/env python3
"""Generate deterministic synthetic stalled-research case studies."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "research_rescue"
CASES_PATH = DATA_DIR / "synthetic_case_studies.csv"
PLAYBOOK_PATH = DATA_DIR / "action_playbook.csv"
MANIFEST_PATH = DATA_DIR / "dataset_manifest.json"

PATTERNS = [
    "ethics_dependency",
    "data_definition_gap",
    "decision_ownership_gap",
    "analysis_plan_gap",
    "scope_creep",
    "writing_bottleneck",
    "coordination_overload",
    "submission_readiness",
]

ACTIONS = {
    "ethics_dependency": (
        "Resolve the ethics submission dependency",
        "Confirm the required ethics documents, assign an owner, and record the next external decision date.",
    ),
    "data_definition_gap": (
        "Complete the data dictionary and source map",
        "Lock variable definitions, permitted values, provenance, and source-to-analysis mappings before cleaning.",
    ),
    "decision_ownership_gap": (
        "Assign a decision owner and deadline",
        "Name the person accountable for the unresolved decision and document the decision rule and due date.",
    ),
    "analysis_plan_gap": (
        "Lock the minimum analysis plan",
        "Define the primary question, estimand, population, outcome, and sensitivity checks before running models.",
    ),
    "scope_creep": (
        "Freeze the minimum viable research scope",
        "Separate must-have outputs from later extensions and pause new objectives until the core deliverable is complete.",
    ),
    "writing_bottleneck": (
        "Draft results from locked analytical outputs",
        "Build the results narrative directly from approved tables and figures, leaving interpretation decisions visible.",
    ),
    "coordination_overload": (
        "Sequence the critical dependency",
        "Choose the one dependency that unlocks the most downstream work and pause lower-value parallel tasks.",
    ),
    "submission_readiness": (
        "Complete the target-journal readiness check",
        "Run the relevant reporting checklist, reconcile files, and assign final approval rather than reopening the analysis.",
    ),
}

CASE_FIELDS = [
    "case_id",
    "split",
    "case_pattern",
    "project_stage",
    "days_stalled",
    "deadline_days",
    "ethics_status",
    "data_dictionary_complete",
    "source_mapping_complete",
    "decision_owner_assigned",
    "unresolved_decisions",
    "analysis_plan_locked",
    "primary_outcome_locked",
    "analysis_complete",
    "manuscript_sections_complete",
    "reporting_checklist_complete",
    "scope_change_count",
    "minimum_viable_scope_frozen",
    "dependency_count",
    "blocked_task_count",
    "owner_hours_per_week",
    "gold_primary_blocker",
    "gold_next_action",
    "gold_risk_score",
    "gold_risk_tier",
    "annotation_rationale",
    "annotation_source",
]


def gold_risk_score(row: dict[str, object]) -> int:
    score = (
        14
        + 0.62 * int(row["days_stalled"])
        + 4.5 * int(row["blocked_task_count"])
        + 2.1 * int(row["dependency_count"])
        + 1.8 * int(row["unresolved_decisions"])
    )
    if int(row["deadline_days"]) <= 14:
        score += 11
    if int(row["scope_change_count"]) >= 4:
        score += 8
    if int(row["decision_owner_assigned"]) == 0:
        score += 6
    return min(100, round(score))


def risk_tier(score: int) -> str:
    if score >= 70:
        return "HIGH"
    if score >= 45:
        return "MODERATE"
    return "LOW"


def base_case(pattern: str, index: int) -> dict[str, object]:
    row: dict[str, object] = {
        "project_stage": "protocol",
        "days_stalled": 9 + index * 4,
        "deadline_days": 55 - index * 5,
        "ethics_status": "approved",
        "data_dictionary_complete": 1,
        "source_mapping_complete": 1,
        "decision_owner_assigned": 1,
        "unresolved_decisions": 1,
        "analysis_plan_locked": 1,
        "primary_outcome_locked": 1,
        "analysis_complete": 0,
        "manuscript_sections_complete": 0,
        "reporting_checklist_complete": 0,
        "scope_change_count": 1,
        "minimum_viable_scope_frozen": 1,
        "dependency_count": 2,
        "blocked_task_count": 1,
        "owner_hours_per_week": 8,
    }

    if pattern == "ethics_dependency":
        row.update(
            project_stage="ethics",
            ethics_status="pending",
            dependency_count=4,
            blocked_task_count=3,
        )
    elif pattern == "data_definition_gap":
        row.update(
            project_stage="data_preparation",
            data_dictionary_complete=0,
            source_mapping_complete=0,
            blocked_task_count=2,
        )
    elif pattern == "decision_ownership_gap":
        row.update(
            project_stage="protocol",
            decision_owner_assigned=0,
            unresolved_decisions=5 + index % 2,
            blocked_task_count=2,
        )
    elif pattern == "analysis_plan_gap":
        row.update(
            project_stage="analysis",
            analysis_plan_locked=0,
            primary_outcome_locked=0,
            blocked_task_count=3,
        )
    elif pattern == "scope_creep":
        row.update(
            project_stage="analysis",
            scope_change_count=5 + index % 2,
            minimum_viable_scope_frozen=0,
            unresolved_decisions=3,
        )
    elif pattern == "writing_bottleneck":
        row.update(
            project_stage="writing",
            analysis_complete=1,
            manuscript_sections_complete=1 + index % 2,
            blocked_task_count=2,
        )
    elif pattern == "coordination_overload":
        row.update(
            project_stage="mixed",
            dependency_count=7 + index % 2,
            blocked_task_count=5,
            owner_hours_per_week=3,
        )
    elif pattern == "submission_readiness":
        row.update(
            project_stage="submission",
            analysis_complete=1,
            manuscript_sections_complete=6,
            reporting_checklist_complete=0,
            blocked_task_count=2,
        )

    # The last two held-out cases in each pattern contain plausible secondary
    # signals. They prevent the rules from looking perfect and make diagnostic
    # failure analysis possible.
    if index == 7:
        row["unresolved_decisions"] = 5
        row["decision_owner_assigned"] = 0
    if index == 8:
        row["scope_change_count"] = 6
        row["minimum_viable_scope_frozen"] = 0
        row["dependency_count"] = int(row["dependency_count"]) + 3

    return row


def build_cases() -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []
    case_number = 1
    for pattern in PATTERNS:
        for index in range(9):
            row = base_case(pattern, index)
            score = gold_risk_score(row)
            cases.append(
                {
                    "case_id": f"RESCUE-{case_number:03d}",
                    "split": "development" if index < 3 else "evaluation",
                    "case_pattern": pattern,
                    **row,
                    "gold_primary_blocker": pattern,
                    "gold_next_action": ACTIONS[pattern][0],
                    "gold_risk_score": score,
                    "gold_risk_tier": risk_tier(score),
                    "annotation_rationale": ACTIONS[pattern][1],
                    "annotation_source": "deterministic_synthetic_rule",
                }
            )
            case_number += 1
    return cases


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cases = build_cases()
    write_csv(CASES_PATH, CASE_FIELDS, cases)
    write_csv(
        PLAYBOOK_PATH,
        ["blocker_code", "next_best_action", "reasoning"],
        [
            {
                "blocker_code": blocker,
                "next_best_action": action,
                "reasoning": reasoning,
            }
            for blocker, (action, reasoning) in ACTIONS.items()
        ],
    )
    manifest = {
        "dataset_name": "Unfinished Research Rescue System synthetic benchmark",
        "provenance": "Fully synthetic case studies generated by deterministic rules.",
        "case_count": len(cases),
        "development_cases": sum(row["split"] == "development" for row in cases),
        "evaluation_cases": sum(row["split"] == "evaluation" for row in cases),
        "blocker_patterns": PATTERNS,
        "intended_use": (
            "Teaching and testing workflow diagnosis, dependency triage, "
            "risk prioritization, and next-action recommendations."
        ),
        "prohibited_use": (
            "Do not treat the scores as validated predictions of real project "
            "completion or as a substitute for investigator, ethics, statistical, "
            "legal, or institutional decisions."
        ),
        "contains_patient_or_client_data": False,
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"Generated {len(cases)} synthetic cases "
        f"({manifest['development_cases']} development, "
        f"{manifest['evaluation_cases']} evaluation)."
    )


if __name__ == "__main__":
    main()
