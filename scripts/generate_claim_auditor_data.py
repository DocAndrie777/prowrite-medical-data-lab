#!/usr/bin/env python3
"""Generate a deterministic synthetic claim-to-evidence audit benchmark."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "claim_auditor"
SYNTHETIC_PREFIX = "10.99999/prowrite.ceta."


TOPICS = [
    {
        "population": "adults with hypertension",
        "population_alias": "people receiving treatment for high blood pressure",
        "intervention": "home blood-pressure monitoring",
        "intervention_alias": "remote blood-pressure self-monitoring",
        "comparator": "usual care",
        "comparator_alias": "standard clinic follow-up",
        "outcome": "systolic blood pressure",
        "outcome_alias": "clinic systolic pressure",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "5 mmHg",
    },
    {
        "population": "adults with type 2 diabetes",
        "population_alias": "people living with adult-onset diabetes",
        "intervention": "SMS medication reminders",
        "intervention_alias": "text-message adherence prompts",
        "comparator": "usual care",
        "comparator_alias": "routine diabetes follow-up",
        "outcome": "medication adherence",
        "outcome_alias": "prescribed-dose completion",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "increased",
        "effect": "12 percentage points",
    },
    {
        "population": "adults with COPD",
        "population_alias": "people with chronic obstructive pulmonary disease",
        "intervention": "home pulmonary rehabilitation",
        "intervention_alias": "remote breathing and exercise rehabilitation",
        "comparator": "usual care",
        "comparator_alias": "standard respiratory follow-up",
        "outcome": "six-minute walk distance",
        "outcome_alias": "walking endurance",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "increased",
        "effect": "35 metres",
    },
    {
        "population": "adults with chronic kidney disease",
        "population_alias": "people receiving care for renal impairment",
        "intervention": "pharmacist medication review",
        "intervention_alias": "pharmacist-led treatment reconciliation",
        "comparator": "usual care",
        "comparator_alias": "standard nephrology follow-up",
        "outcome": "medication discrepancies",
        "outcome_alias": "treatment-list discrepancies",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "20 percent",
    },
    {
        "population": "postpartum women",
        "population_alias": "women after childbirth",
        "intervention": "telehealth coaching",
        "intervention_alias": "remote recovery coaching",
        "comparator": "standard follow-up",
        "comparator_alias": "routine postnatal care",
        "outcome": "depression symptom score",
        "outcome_alias": "postnatal mood score",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "3 points",
    },
    {
        "population": "adolescents with asthma",
        "population_alias": "teenagers receiving asthma care",
        "intervention": "digital inhaler feedback",
        "intervention_alias": "connected-inhaler coaching",
        "comparator": "usual care",
        "comparator_alias": "routine respiratory follow-up",
        "outcome": "asthma exacerbations",
        "outcome_alias": "acute asthma episodes",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "0.6 episodes",
    },
    {
        "population": "older adults after hospital discharge",
        "population_alias": "recently discharged older patients",
        "intervention": "medication reconciliation",
        "intervention_alias": "post-discharge medicine reconciliation",
        "comparator": "standard discharge",
        "comparator_alias": "routine discharge planning",
        "outcome": "thirty-day readmission",
        "outcome_alias": "early hospital return",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "8 percentage points",
    },
    {
        "population": "adults with chronic insomnia",
        "population_alias": "people with persistent sleep difficulty",
        "intervention": "digital cognitive behavioural therapy",
        "intervention_alias": "app-delivered CBT for insomnia",
        "comparator": "sleep-hygiene education",
        "comparator_alias": "sleep advice alone",
        "outcome": "insomnia severity score",
        "outcome_alias": "sleep-difficulty score",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "4 points",
    },
    {
        "population": "stroke survivors",
        "population_alias": "adults recovering after stroke",
        "intervention": "home telerehabilitation",
        "intervention_alias": "remote home-based rehabilitation",
        "comparator": "in-person rehabilitation",
        "comparator_alias": "clinic-based rehabilitation",
        "outcome": "mobility score",
        "outcome_alias": "functional walking score",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "increased",
        "effect": "6 points",
    },
    {
        "population": "adults with heart failure",
        "population_alias": "people receiving care for cardiac failure",
        "intervention": "nurse telemonitoring",
        "intervention_alias": "remote nurse-led monitoring",
        "comparator": "usual care",
        "comparator_alias": "routine cardiology follow-up",
        "outcome": "heart-failure hospitalization",
        "outcome_alias": "admission for cardiac failure",
        "design": "randomized trial",
        "design_alias": "controlled random allocation study",
        "direction": "decreased",
        "effect": "22 percent",
    },
]


DEVELOPMENT_SCENARIOS = [
    ("supported_direct", 10),
    ("supported_paraphrase", 5),
    ("wrong_population", 3),
    ("wrong_intervention", 3),
    ("wrong_outcome", 3),
    ("overstated_effect", 2),
    ("contradictory_direction", 2),
    ("unsupported_no_citation", 1),
    ("identifier_mismatch", 1),
]

EVALUATION_SCENARIOS = [
    ("supported_direct", 28),
    ("supported_paraphrase", 12),
    ("supported_multi_citation", 6),
    ("wrong_population", 7),
    ("wrong_intervention", 7),
    ("wrong_outcome", 7),
    ("overstated_effect", 7),
    ("contradictory_direction", 5),
    ("unsupported_no_citation", 6),
    ("identifier_mismatch", 5),
]

BROKEN_REFERENCE_IDS = ["REF005", "REF012", "REF018", "REF024", "REF030"]


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows supplied for {path}")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(rows[0]),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference_rows() -> tuple[list[dict], list[dict]]:
    registry: list[dict] = []
    references: list[dict] = []

    for index in range(1, 31):
        topic = TOPICS[(index - 1) % len(TOPICS)]
        reference_id = f"REF{index:03d}"
        canonical_doi = f"{SYNTHETIC_PREFIX}{index:04d}"
        title = (
            f"Synthetic evaluation of {topic['intervention']} for "
            f"{topic['population']}: study {index:02d}"
        )
        evidence_statement = (
            f"In {topic['population']}, {topic['intervention']} "
            f"{topic['direction']} {topic['outcome']} by {topic['effect']} "
            f"compared with {topic['comparator']} in a {topic['design']}."
        )
        registry.append(
            {
                "doi": canonical_doi,
                "title": title,
                "year": 2020 + (index % 6),
                "authors": f"Researcher {index:02d}; Analyst {index:02d}",
                "synthetic_registry": 1,
            }
        )

        doi_display = canonical_doi
        identifier_issue_planted = "none"
        if reference_id == "REF005":
            doi_display = canonical_doi.replace("/", " ")
            identifier_issue_planted = "malformed_doi"
        elif reference_id == "REF012":
            doi_display = f"{SYNTHETIC_PREFIX}0013"
            identifier_issue_planted = "doi_points_to_different_work"
        elif reference_id == "REF018":
            doi_display = f"{SYNTHETIC_PREFIX}9999"
            identifier_issue_planted = "doi_not_in_registry"
        elif reference_id == "REF024":
            doi_display = f"{SYNTHETIC_PREFIX}0023"
            identifier_issue_planted = "duplicate_doi_and_wrong_work"
        elif reference_id == "REF030":
            doi_display = ""
            identifier_issue_planted = "missing_doi"

        references.append(
            {
                "reference_id": reference_id,
                "title": title,
                "authors": f"Researcher {index:02d}; Analyst {index:02d}",
                "year": 2020 + (index % 6),
                "doi_display": doi_display,
                "canonical_doi_expected": canonical_doi,
                "identifier_issue_planted": identifier_issue_planted,
                "population": topic["population"],
                "population_terms": "|".join(
                    [topic["population"], topic["population_alias"]]
                ),
                "intervention": topic["intervention"],
                "intervention_terms": "|".join(
                    [topic["intervention"], topic["intervention_alias"]]
                ),
                "comparator": topic["comparator"],
                "comparator_terms": "|".join(
                    [topic["comparator"], topic["comparator_alias"]]
                ),
                "outcome": topic["outcome"],
                "outcome_terms": "|".join(
                    [topic["outcome"], topic["outcome_alias"]]
                ),
                "design": topic["design"],
                "design_terms": "|".join([topic["design"], topic["design_alias"]]),
                "direction": topic["direction"],
                "effect": topic["effect"],
                "evidence_statement": evidence_statement,
            }
        )
    return registry, references


def valid_reference_for(topic_index: int, offset: int = 0) -> str:
    candidates = [
        f"REF{topic_index + 1:03d}",
        f"REF{topic_index + 11:03d}",
        f"REF{topic_index + 21:03d}",
    ]
    candidates = [item for item in candidates if item not in BROKEN_REFERENCE_IDS]
    return candidates[offset % len(candidates)]


def claim_row(
    split: str,
    ordinal: int,
    scenario: str,
    topic_index: int,
    scenario_ordinal: int,
) -> dict:
    topic = TOPICS[topic_index]
    other = TOPICS[(topic_index + 1) % len(TOPICS)]
    reference_id = valid_reference_for(topic_index, scenario_ordinal)
    cited_ids = reference_id
    gold_supported = scenario.startswith("supported_")
    rationale = "Reference evidence matches the claim."

    if scenario == "supported_direct":
        claim = (
            f"In {topic['population']}, {topic['intervention']} "
            f"{topic['direction']} {topic['outcome']} by {topic['effect']} "
            f"compared with {topic['comparator']} in a {topic['design']} "
            f"[{reference_id}]."
        )
    elif scenario == "supported_paraphrase":
        if scenario_ordinal % 4 == 0:
            claim = (
                "Participants assigned to the remote programme experienced a "
                f"meaningful improvement in the prespecified endpoint [{reference_id}]."
            )
            rationale = (
                "Supported, but deliberately vague paraphrasing removes most lexical cues."
            )
        else:
            claim = (
                f"Among {topic['population_alias']}, "
                f"{topic['intervention_alias']} {topic['direction']} "
                f"{topic['outcome_alias']} by {topic['effect']} versus "
                f"{topic['comparator_alias']} in a {topic['design_alias']} "
                f"[{reference_id}]."
            )
            rationale = "Supported through documented paraphrases and synonyms."
    elif scenario == "supported_multi_citation":
        second_reference_id = valid_reference_for(topic_index, scenario_ordinal + 1)
        cited_ids = f"{reference_id};{second_reference_id}"
        claim = (
            f"Two evaluations found that {topic['intervention']} "
            f"{topic['direction']} {topic['outcome']} in {topic['population']} "
            f"[{reference_id}; {second_reference_id}]."
        )
        rationale = "At least one cited source directly supports every claim element."
    elif scenario == "wrong_population":
        claim = (
            f"In {other['population']}, {topic['intervention']} "
            f"{topic['direction']} {topic['outcome']} by {topic['effect']} "
            f"compared with {topic['comparator']} [{reference_id}]."
        )
        gold_supported = False
        rationale = "The cited study concerns a different population."
    elif scenario == "wrong_intervention":
        intervention = (
            "intensive support programme"
            if scenario_ordinal % 4 == 0
            else other["intervention"]
        )
        claim = (
            f"In {topic['population']}, {intervention} {topic['direction']} "
            f"{topic['outcome']} by {topic['effect']} compared with "
            f"{topic['comparator']} [{reference_id}]."
        )
        gold_supported = False
        rationale = "The cited study evaluates a different intervention."
    elif scenario == "wrong_outcome":
        outcome = (
            "overall functional benefit"
            if scenario_ordinal % 4 == 0
            else other["outcome"]
        )
        claim = (
            f"In {topic['population']}, {topic['intervention']} "
            f"{topic['direction']} {outcome} by {topic['effect']} compared with "
            f"{topic['comparator']} [{reference_id}]."
        )
        gold_supported = False
        rationale = "The cited study reports a different outcome."
    elif scenario == "overstated_effect":
        if scenario_ordinal % 4 == 0:
            claim = (
                f"In {topic['population']}, {topic['intervention']} produced a "
                f"large and clinically decisive change in {topic['outcome']} "
                f"[{reference_id}]."
            )
            rationale = "The qualitative claim overstates the cited effect."
        else:
            number = float(topic["effect"].split()[0])
            overstated = f"{number * 2:g} {' '.join(topic['effect'].split()[1:])}"
            claim = (
                f"In {topic['population']}, {topic['intervention']} "
                f"{topic['direction']} {topic['outcome']} by {overstated} "
                f"compared with {topic['comparator']} [{reference_id}]."
            )
            rationale = "The numerical effect is twice the cited estimate."
        gold_supported = False
    elif scenario == "contradictory_direction":
        opposite = "increased" if topic["direction"] == "decreased" else "decreased"
        claim = (
            f"In {topic['population']}, {topic['intervention']} {opposite} "
            f"{topic['outcome']} compared with {topic['comparator']} "
            f"[{reference_id}]."
        )
        gold_supported = False
        rationale = "The direction of effect contradicts the cited evidence."
    elif scenario == "unsupported_no_citation":
        claim = (
            f"{topic['intervention'].title()} is widely accepted as the most "
            f"effective way to improve {topic['outcome']}."
        )
        cited_ids = ""
        gold_supported = False
        rationale = "No reference is attached to a substantive comparative claim."
    elif scenario == "identifier_mismatch":
        reference_id = BROKEN_REFERENCE_IDS[scenario_ordinal % len(BROKEN_REFERENCE_IDS)]
        broken_topic = TOPICS[(int(reference_id[-3:]) - 1) % len(TOPICS)]
        cited_ids = reference_id
        claim = (
            f"In {broken_topic['population']}, {broken_topic['intervention']} "
            f"{broken_topic['direction']} {broken_topic['outcome']} by "
            f"{broken_topic['effect']} [{reference_id}]."
        )
        gold_supported = False
        rationale = (
            "The words appear supported, but the reference identifier is missing, "
            "malformed, unregistered in the offline registry, or points elsewhere."
        )
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    prefix = "D" if split == "development" else "E"
    return {
        "claim_id": f"CLM-{prefix}{ordinal:03d}",
        "split": split,
        "claim_text": claim,
        "cited_reference_ids": cited_ids,
        "gold_supported": int(gold_supported),
        "gold_status": "SUPPORTED" if gold_supported else "NEEDS_REVIEW",
        "scenario": scenario,
        "annotation_rationale": rationale,
        "annotation_source": "deterministic_synthetic_rule",
    }


def build_claims() -> list[dict]:
    rows: list[dict] = []
    for split, plan in (
        ("development", DEVELOPMENT_SCENARIOS),
        ("evaluation", EVALUATION_SCENARIOS),
    ):
        ordinal = 0
        scenario_global = 0
        for scenario, count in plan:
            for scenario_ordinal in range(count):
                ordinal += 1
                topic_index = (scenario_global * 3 + scenario_ordinal) % len(TOPICS)
                rows.append(
                    claim_row(
                        split,
                        ordinal,
                        scenario,
                        topic_index,
                        scenario_ordinal,
                    )
                )
            scenario_global += 1
    return rows


def manuscript_excerpt(claims: list[dict], references: list[dict]) -> str:
    evaluation = [row for row in claims if row["split"] == "evaluation"]
    lines = [
        "# Synthetic manuscript excerpt",
        "",
        "> Every claim and reference below is synthetic. It is designed for software",
        "> testing and must not be presented as observed clinical evidence.",
        "",
        "## Results narrative",
        "",
    ]
    lines.extend(f"- {row['claim_text']}" for row in evaluation[:18])
    lines.extend(["", "## References", ""])
    referenced = sorted(
        {
            item.strip()
            for row in evaluation[:18]
            for item in row["cited_reference_ids"].split(";")
            if item.strip()
        }
    )
    by_id = {row["reference_id"]: row for row in references}
    for reference_id in referenced:
        row = by_id[reference_id]
        lines.append(
            f"- {reference_id}. {row['authors']} ({row['year']}). "
            f"{row['title']}. DOI: {row['doi_display'] or '[missing]'}."
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    registry, references = reference_rows()
    claims = build_claims()

    registry_path = OUT / "offline_doi_registry.csv"
    references_path = OUT / "synthetic_references.csv"
    claims_path = OUT / "annotated_claims.csv"
    manuscript_path = OUT / "synthetic_manuscript_excerpt.md"

    write_csv(registry_path, registry)
    write_csv(references_path, references)
    write_csv(claims_path, claims)
    manuscript_path.write_text(
        manuscript_excerpt(claims, references), encoding="utf-8"
    )

    split_counts = {
        split: sum(row["split"] == split for row in claims)
        for split in ("development", "evaluation")
    }
    scenario_counts: dict[str, dict[str, int]] = {}
    for split in split_counts:
        scenario_counts[split] = {}
        for row in claims:
            if row["split"] == split:
                scenario_counts[split][row["scenario"]] = (
                    scenario_counts[split].get(row["scenario"], 0) + 1
                )

    manifest = {
        "dataset_name": "Claim-to-Evidence Auditor synthetic benchmark",
        "version": "1.0.0",
        "generated_by": "scripts/generate_claim_auditor_data.py",
        "provenance": "Fully synthetic; no patient, client, or copyrighted manuscript data.",
        "doi_notice": (
            "The 10.99999/prowrite.ceta.* strings are synthetic local test "
            "identifiers. Registry checks use offline_doi_registry.csv and do not "
            "assert registration in the global DOI system."
        ),
        "reference_count": len(references),
        "claim_count": len(claims),
        "split_counts": split_counts,
        "scenario_counts": scenario_counts,
        "planted_identifier_errors": len(BROKEN_REFERENCE_IDS),
        "files": {
            registry_path.name: sha256(registry_path),
            references_path.name: sha256(references_path),
            claims_path.name: sha256(claims_path),
            manuscript_path.name: sha256(manuscript_path),
        },
    }
    (OUT / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Wrote {references_path.relative_to(ROOT)} ({len(references)} references)")
    print(f"Wrote {claims_path.relative_to(ROOT)} ({len(claims)} annotated claims)")
    print(f"Development claims: {split_counts['development']}")
    print(f"Evaluation claims: {split_counts['evaluation']}")


if __name__ == "__main__":
    main()
