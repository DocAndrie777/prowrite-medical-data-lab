#!/usr/bin/env python3
"""Generate a deterministic synthetic abstract-screening benchmark."""

from __future__ import annotations

import csv
import io
import json
import random
from collections import Counter
from pathlib import Path

SEED = 20260727
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "screening_copilot"
ABSTRACTS_PATH = DATA_DIR / "synthetic_abstracts.csv"
CRITERIA_PATH = DATA_DIR / "eligibility_criteria.json"
MANIFEST_PATH = DATA_DIR / "dataset_manifest.json"

FIELDNAMES = [
    "record_id",
    "split",
    "title",
    "abstract",
    "publication_year",
    "population_match",
    "intervention_match",
    "comparator_match",
    "outcome_match",
    "design_match",
    "duration_weeks",
    "report_status",
    "scenario",
    "edge_case",
    "gold_decision",
    "gold_exclusion_reason",
]

EVALUATION_COUNTS = {
    "eligible_standard": 24,
    "eligible_edge": 12,
    "wrong_population": 24,
    "wrong_intervention": 24,
    "wrong_design": 24,
    "wrong_outcome": 18,
    "short_duration": 18,
    "protocol_only": 18,
    "wrong_comparator": 9,
    "animal_or_lab": 9,
}

CALIBRATION_COUNTS = {
    "eligible_standard": 12,
    "wrong_population": 4,
    "wrong_intervention": 4,
    "wrong_design": 4,
    "wrong_outcome": 4,
    "short_duration": 4,
    "protocol_only": 4,
    "animal_or_lab": 4,
}

ELIGIBILITY_CRITERIA = {
    "review_question": (
        "Among adults with type 2 diabetes, do structured digital "
        "medication-adherence programmes, compared with usual care or "
        "non-digital reminders, improve medication adherence in randomized "
        "controlled trials lasting at least 12 weeks?"
    ),
    "population": "Adults aged 18 years or older with type 2 diabetes.",
    "intervention": (
        "A structured digital programme intended to improve medication "
        "adherence, such as an app, SMS programme, or connected dose log."
    ),
    "comparator": "Usual care or a non-digital minimal reminder.",
    "outcome": "Medication adherence or medication-taking behaviour is measured.",
    "study_design": "Randomized controlled trial.",
    "minimum_duration_weeks": 12,
    "report_status": "Completed primary study report with results.",
    "screening_rule": (
        "At title/abstract stage, retain uncertain records for full-text review. "
        "Do not infer an exclusion when required information is unreported."
    ),
    "data_provenance": (
        "Entirely synthetic educational records generated deterministically. "
        "No patient, client, bibliographic, or unpublished study data were used."
    ),
}


def scenario_values(scenario: str) -> dict[str, object]:
    values: dict[str, object] = {
        "population_match": "yes",
        "intervention_match": "yes",
        "comparator_match": "yes",
        "outcome_match": "yes",
        "design_match": "yes",
        "duration_weeks": 24,
        "report_status": "results",
        "edge_case": "no",
        "gold_decision": "include",
        "gold_exclusion_reason": "",
    }

    if scenario == "eligible_edge":
        values["edge_case"] = "yes"
    elif scenario == "wrong_population":
        values.update(
            population_match="no",
            gold_decision="exclude",
            gold_exclusion_reason="wrong population",
        )
    elif scenario == "wrong_intervention":
        values.update(
            intervention_match="no",
            gold_decision="exclude",
            gold_exclusion_reason="wrong intervention",
        )
    elif scenario == "wrong_design":
        values.update(
            design_match="no",
            gold_decision="exclude",
            gold_exclusion_reason="not randomized",
        )
    elif scenario == "wrong_outcome":
        values.update(
            outcome_match="no",
            gold_decision="exclude",
            gold_exclusion_reason="adherence outcome not measured",
            edge_case="yes",
        )
    elif scenario == "short_duration":
        values.update(
            duration_weeks=8,
            gold_decision="exclude",
            gold_exclusion_reason="duration shorter than 12 weeks",
            edge_case="yes",
        )
    elif scenario == "protocol_only":
        values.update(
            report_status="protocol",
            gold_decision="exclude",
            gold_exclusion_reason="protocol without results",
            edge_case="yes",
        )
    elif scenario == "wrong_comparator":
        values.update(
            comparator_match="no",
            gold_decision="exclude",
            gold_exclusion_reason="ineligible active digital comparator",
            edge_case="yes",
        )
    elif scenario == "animal_or_lab":
        values.update(
            population_match="no",
            design_match="no",
            report_status="laboratory",
            gold_decision="exclude",
            gold_exclusion_reason="non-human laboratory study",
        )
    elif scenario != "eligible_standard":
        raise ValueError(f"Unknown scenario: {scenario}")

    return values


def render_text(scenario: str, variant: int) -> tuple[str, str]:
    programme = [
        "smartphone medication-adherence programme",
        "SMS dose-reminder service",
        "connected medication log with pharmacist feedback",
        "web-based adherence coaching platform",
    ][variant % 4]
    duration = [12, 16, 24, 26][variant % 4]
    measure = [
        "electronic dose monitoring",
        "pharmacy refill adherence",
        "pill counts",
        "a validated medication-taking questionnaire",
    ][variant % 4]

    if scenario == "eligible_standard":
        title = (
            f"{programme.title()} for adults with type 2 diabetes: "
            "a randomized controlled trial"
        )
        abstract = (
            f"Adults with type 2 diabetes were randomized to a {programme} or "
            f"usual care for {duration} weeks. The intervention combined dose "
            f"reminders, self-monitoring, and structured feedback. Medication "
            f"adherence measured by {measure} was the primary outcome. Results "
            "for both trial groups are reported."
        )
    elif scenario == "eligible_edge":
        edge_templates = [
            (
                "Connected messaging to support long-term tablet use in adult-onset hyperglycaemia",
                "Adults receiving oral glucose-lowering therapy were allocated by "
                "a computer-generated sequence to connected messaging with dose "
                "logging or routine follow-up. Over sixteen weeks, pill-taking "
                "consistency was assessed and results were reported for both groups.",
            ),
            (
                "A mobile dose diary for people treated for non-insulin-dependent diabetes",
                "Participants aged 35 to 74 years were assigned using concealed "
                "blocks to a mobile dose diary with pharmacist feedback or ordinary "
                "clinic follow-up. Prescription-taking behaviour was measured after "
                "six months and group results are presented.",
            ),
            (
                "Improving persistence with glucose-lowering tablets through interactive messages",
                "In a parallel allocation study, adults using oral agents for "
                "chronic hyperglycaemia received interactive mobile messages and a "
                "connected dose record or routine services. Tablet-use consistency "
                "was evaluated at 24 weeks, with outcomes reported by assignment.",
            ),
        ]
        title, abstract = edge_templates[variant % len(edge_templates)]
    elif scenario == "wrong_population":
        populations = [
            "adolescents with type 1 diabetes",
            "pregnant adults with gestational diabetes",
            "children using insulin pumps",
            "adults with hypertension but no diabetes",
        ]
        population = populations[variant % len(populations)]
        title = f"Digital medication adherence support in {population}"
        abstract = (
            f"We randomized {population} to a {programme} or usual care for "
            f"{duration} weeks. Medication adherence measured by {measure} was "
            "reported as the primary outcome."
        )
    elif scenario == "wrong_intervention":
        interventions = [
            "printed medication calendar",
            "group education without digital support",
            "weekly in-person counselling",
            "colour-coded pillbox",
        ]
        intervention = interventions[variant % len(interventions)]
        title = (
            f"{intervention.title()} for medication adherence in type 2 diabetes"
        )
        abstract = (
            f"Adults with type 2 diabetes were randomized to a {intervention} or "
            f"usual care for {duration} weeks. Medication adherence measured by "
            f"{measure} was reported. No app, messaging, web, or connected "
            "component was used."
        )
    elif scenario == "wrong_design":
        designs = [
            "prospective cohort",
            "cross-sectional survey",
            "before-and-after service evaluation",
            "retrospective database study",
        ]
        design = designs[variant % len(designs)]
        title = f"Use of a {programme} in type 2 diabetes: a {design}"
        abstract = (
            f"This {design} compared adults with type 2 diabetes who chose a "
            f"{programme} with non-users over {duration} weeks. Medication "
            f"adherence was measured by {measure}; treatment assignment was not "
            "randomized."
        )
    elif scenario == "wrong_outcome":
        outcomes = [
            "glycated haemoglobin",
            "clinic attendance",
            "diabetes knowledge",
            "self-efficacy",
        ]
        outcome = outcomes[variant % len(outcomes)]
        title = f"{programme.title()} and {outcome} in type 2 diabetes"
        abstract = (
            f"Adults with type 2 diabetes were randomized to a {programme} or "
            f"usual care for {duration} weeks. The trial measured {outcome}. "
            "Medication adherence and medication-taking behaviour were not measured."
        )
    elif scenario == "short_duration":
        short_duration = [4, 6, 8, 10][variant % 4]
        title = f"Short pilot of a {programme} in type 2 diabetes"
        abstract = (
            f"Adults with type 2 diabetes were randomized to a {programme} or "
            f"usual care for {short_duration} weeks. Medication adherence measured "
            f"by {measure} was reported at the end of this short pilot."
        )
    elif scenario == "protocol_only":
        title = f"Protocol for a randomized trial of a {programme} in type 2 diabetes"
        abstract = (
            f"This protocol describes a planned {duration}-week randomized trial "
            f"of a {programme} versus usual care in adults with type 2 diabetes. "
            "The planned primary outcome is medication adherence. Recruitment is "
            "ongoing and no results are available."
        )
    elif scenario == "wrong_comparator":
        comparator = [
            "a commercial adherence app",
            "automated SMS reminders",
            "a connected smart pillbox",
        ][variant % 3]
        title = f"Comparison of two digital adherence systems in type 2 diabetes"
        abstract = (
            f"Adults with type 2 diabetes were randomized to a {programme} or "
            f"{comparator} for {duration} weeks. Medication adherence measured by "
            f"{measure} was reported. Both groups received structured digital "
            "adherence support."
        )
    elif scenario == "animal_or_lab":
        subjects = [
            "diabetic mice",
            "cultured pancreatic cells",
            "a simulated pharmacy database",
        ][variant % 3]
        title = f"Digital dose sensing in {subjects}"
        abstract = (
            f"A laboratory experiment evaluated a connected dose sensor in "
            f"{subjects}. The study did not enrol human participants and was not "
            "a randomized clinical trial."
        )
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    return title, abstract


def build_split(split: str, counts: dict[str, int]) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for scenario, count in counts.items():
        for variant in range(count):
            title, abstract = render_text(scenario, variant)
            values = scenario_values(scenario)
            records.append(
                {
                    "split": split,
                    "title": title,
                    "abstract": abstract,
                    "publication_year": 2018 + (variant % 9),
                    **values,
                    "scenario": scenario,
                }
            )
    return records


def build_records() -> list[dict[str, object]]:
    """Return stable calibration and held-out evaluation records."""

    rng = random.Random(SEED)
    calibration = build_split("calibration", CALIBRATION_COUNTS)
    evaluation = build_split("evaluation", EVALUATION_COUNTS)
    rng.shuffle(calibration)
    rng.shuffle(evaluation)

    for index, row in enumerate(calibration, start=1):
        row["record_id"] = f"CAL{index:03d}"
    for index, row in enumerate(evaluation, start=1):
        row["record_id"] = f"SR{index:03d}"

    return calibration + evaluation


def render_csv(rows: list[dict[str, object]]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FIELDNAMES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def manifest(records: list[dict[str, object]]) -> dict[str, object]:
    split_counts = Counter(str(row["split"]) for row in records)
    evaluation = [row for row in records if row["split"] == "evaluation"]
    return {
        "seed": SEED,
        "total_records": len(records),
        "calibration_records": split_counts["calibration"],
        "evaluation_records": split_counts["evaluation"],
        "evaluation_included": sum(
            row["gold_decision"] == "include" for row in evaluation
        ),
        "evaluation_excluded": sum(
            row["gold_decision"] == "exclude" for row in evaluation
        ),
        "evaluation_edge_cases": sum(row["edge_case"] == "yes" for row in evaluation),
        "evaluation_scenarios": dict(
            sorted(Counter(str(row["scenario"]) for row in evaluation).items())
        ),
        "synthetic_data": True,
        "intended_use": (
            "Education and workflow benchmarking only; not a validated screening "
            "tool and not evidence for production performance."
        ),
    }


def main() -> None:
    records = build_records()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ABSTRACTS_PATH.write_text(
        render_csv(records),
        encoding="utf-8",
        newline="",
    )
    CRITERIA_PATH.write_text(
        json.dumps(ELIGIBILITY_CRITERIA, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    MANIFEST_PATH.write_text(
        json.dumps(manifest(records), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"Wrote {ABSTRACTS_PATH.relative_to(ROOT)} "
        f"({len(records)} synthetic records)"
    )
    print(f"Wrote {CRITERIA_PATH.relative_to(ROOT)}")
    print(f"Wrote {MANIFEST_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
