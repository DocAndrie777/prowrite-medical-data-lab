#!/usr/bin/env python3
"""Audit synthetic manuscript claims against cited reference evidence."""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "claim_auditor"
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)
REFERENCE_PATTERN = re.compile(r"REF\d{3}")
NUMBER_PATTERN = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")

STOPWORDS = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "by",
    "compared",
    "for",
    "found",
    "in",
    "of",
    "on",
    "the",
    "to",
    "versus",
    "with",
}

DIRECTION_TERMS = {
    "increased": {"increased", "improved", "higher", "rose", "greater"},
    "decreased": {"decreased", "reduced", "lower", "fell", "fewer"},
}


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    if fieldnames is None:
        if not rows:
            raise ValueError(f"Field names required for empty output {path}")
        fieldnames = list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def normalize_doi(value: str) -> str:
    cleaned = value.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
    return cleaned.rstrip(".,;)")


def token_set(value: str) -> set[str]:
    tokens = re.findall(r"[a-z][a-z0-9-]+", value.lower())
    return {token for token in tokens if token not in STOPWORDS and not token.startswith("ref")}


def title_similarity(left: str, right: str) -> float:
    left_tokens = token_set(left)
    right_tokens = token_set(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def identifier_audit(
    references: list[dict], registry: list[dict]
) -> tuple[list[dict], dict[str, dict]]:
    registry_by_doi = {normalize_doi(row["doi"]): row for row in registry}
    normalized_counts = Counter(
        normalize_doi(row["doi_display"])
        for row in references
        if normalize_doi(row["doi_display"])
    )
    rows: list[dict] = []
    by_reference: dict[str, dict] = {}

    for reference in references:
        raw = reference["doi_display"]
        normalized = normalize_doi(raw)
        syntax_valid = bool(normalized and DOI_PATTERN.match(normalized))
        registry_record = registry_by_doi.get(normalized) if syntax_valid else None
        registry_match = registry_record is not None
        similarity = (
            title_similarity(reference["title"], registry_record["title"])
            if registry_record
            else 0.0
        )
        title_match = bool(registry_record and similarity >= 0.85)
        duplicate = bool(normalized and normalized_counts[normalized] > 1)

        issues: list[str] = []
        if not raw.strip():
            issues.append("missing_doi")
        elif not syntax_valid:
            issues.append("malformed_doi")
        elif not registry_match:
            issues.append("doi_not_in_offline_registry")
        elif not title_match:
            issues.append("doi_title_mismatch")
        if duplicate:
            issues.append("duplicate_doi")

        status = "PASS" if not issues else "NEEDS_REVIEW"
        row = {
            "reference_id": reference["reference_id"],
            "doi_display": raw,
            "normalized_doi": normalized,
            "syntax_valid": int(syntax_valid),
            "offline_registry_match": int(registry_match),
            "title_match": int(title_match),
            "title_similarity": f"{similarity:.4f}",
            "duplicate_doi": int(duplicate),
            "identifier_status": status,
            "identifier_issues": ";".join(issues),
            "planted_issue": reference["identifier_issue_planted"],
        }
        rows.append(row)
        by_reference[reference["reference_id"]] = row
    return rows, by_reference


def term_catalog(references: list[dict]) -> dict[str, dict[str, set[str]]]:
    catalog: dict[str, dict[str, set[str]]] = {}
    for dimension in ("population", "intervention", "comparator", "outcome", "design"):
        catalog[dimension] = {}
        for reference in references:
            canonical = reference[dimension]
            terms = {
                item.strip().lower()
                for item in reference[f"{dimension}_terms"].split("|")
                if item.strip()
            }
            catalog[dimension].setdefault(canonical, set()).update(terms)
    return catalog


def detect_dimension_values(
    claim_text: str, dimension_catalog: dict[str, set[str]]
) -> set[str]:
    lowered = claim_text.lower()
    detected: set[str] = set()
    for canonical, terms in dimension_catalog.items():
        if any(term in lowered for term in sorted(terms, key=len, reverse=True)):
            detected.add(canonical)
    return detected


def detected_direction(claim_text: str) -> str:
    lowered = claim_text.lower()
    matches = [
        direction
        for direction, terms in DIRECTION_TERMS.items()
        if any(term in lowered for term in terms)
    ]
    return matches[0] if len(matches) == 1 else ""


def numeric_tokens(text: str) -> set[str]:
    return set(NUMBER_PATTERN.findall(REFERENCE_PATTERN.sub("", text)))


def claim_reference_score(
    claim: dict,
    reference: dict,
    identifier: dict,
    catalog: dict[str, dict[str, set[str]]],
) -> dict:
    claim_text = claim["claim_text"]
    evidence_text = f"{reference['title']} {reference['evidence_statement']}"
    claim_tokens = token_set(claim_text)
    evidence_tokens = token_set(evidence_text)
    overlap = (
        len(claim_tokens & evidence_tokens) / len(evidence_tokens)
        if evidence_tokens
        else 0.0
    )

    mismatches: list[str] = []
    matched_dimensions = 0
    detected_dimensions: list[str] = []
    for dimension in ("population", "intervention", "comparator", "outcome", "design"):
        detected = detect_dimension_values(claim_text, catalog[dimension])
        if detected:
            detected_dimensions.append(f"{dimension}={','.join(sorted(detected))}")
            if reference[dimension] in detected:
                matched_dimensions += 1
            else:
                mismatches.append(f"{dimension}_mismatch")

    claim_direction = detected_direction(claim_text)
    if claim_direction:
        if claim_direction == reference["direction"]:
            matched_dimensions += 1
        else:
            mismatches.append("direction_mismatch")

    claim_numbers = numeric_tokens(claim_text)
    reference_numbers = numeric_tokens(reference["evidence_statement"])
    extra_numbers = claim_numbers - reference_numbers
    if extra_numbers:
        mismatches.append("numeric_mismatch")

    if identifier["identifier_status"] != "PASS":
        mismatches.append("identifier_problem")

    dimension_score = matched_dimensions / 6
    support_score = 0.62 * overlap + 0.38 * dimension_score
    return {
        "reference_id": reference["reference_id"],
        "support_score": support_score,
        "lexical_coverage": overlap,
        "matched_dimensions": matched_dimensions,
        "detected_dimensions": ";".join(detected_dimensions),
        "hard_issues": sorted(set(mismatches)),
        "extra_numbers": ";".join(sorted(extra_numbers)),
    }


def predict_claim(
    claim: dict,
    references_by_id: dict[str, dict],
    identifiers_by_id: dict[str, dict],
    catalog: dict[str, dict[str, set[str]]],
    threshold: float,
) -> dict:
    cited_ids = [
        item.strip()
        for item in claim["cited_reference_ids"].split(";")
        if item.strip()
    ]
    parsed_ids = REFERENCE_PATTERN.findall(claim["claim_text"])
    mapping_issues: list[str] = []
    if not cited_ids:
        mapping_issues.append("no_citation")
    if sorted(cited_ids) != sorted(set(parsed_ids)):
        mapping_issues.append("citation_parse_mismatch")

    scores: list[dict] = []
    for reference_id in cited_ids:
        reference = references_by_id.get(reference_id)
        identifier = identifiers_by_id.get(reference_id)
        if not reference or not identifier:
            mapping_issues.append(f"unknown_reference:{reference_id}")
            continue
        scores.append(
            claim_reference_score(claim, reference, identifier, catalog)
        )

    supporting = [
        row
        for row in scores
        if not row["hard_issues"] and row["support_score"] >= threshold
    ]
    predicted_supported = bool(supporting) and not mapping_issues
    best = max(scores, key=lambda item: item["support_score"]) if scores else None
    all_issues = sorted(
        set(mapping_issues).union(
            issue for row in scores for issue in row["hard_issues"]
        )
    )
    if predicted_supported:
        rationale = (
            f"At least one cited reference passed all hard checks and met the "
            f"{threshold:.2f} support threshold."
        )
    elif all_issues:
        rationale = "Human review required: " + ", ".join(all_issues) + "."
    else:
        rationale = (
            f"Human review required: best support score was "
            f"{(best or {}).get('support_score', 0.0):.3f}, below {threshold:.2f}."
        )

    return {
        "claim_id": claim["claim_id"],
        "split": claim["split"],
        "scenario": claim["scenario"],
        "claim_text": claim["claim_text"],
        "cited_reference_ids": claim["cited_reference_ids"],
        "gold_supported": int(claim["gold_supported"]),
        "gold_status": claim["gold_status"],
        "predicted_supported": int(predicted_supported),
        "predicted_status": "SUPPORTED" if predicted_supported else "NEEDS_REVIEW",
        "best_reference_id": best["reference_id"] if best else "",
        "best_support_score": f"{(best or {}).get('support_score', 0.0):.4f}",
        "best_lexical_coverage": f"{(best or {}).get('lexical_coverage', 0.0):.4f}",
        "best_matched_dimensions": (best or {}).get("matched_dimensions", 0),
        "audit_issues": ";".join(all_issues),
        "audit_rationale": rationale,
        "annotation_rationale": claim["annotation_rationale"],
    }


def binary_metrics(rows: list[dict]) -> dict:
    tp = sum(
        int(row["gold_supported"]) == 1 and int(row["predicted_supported"]) == 1
        for row in rows
    )
    fp = sum(
        int(row["gold_supported"]) == 0 and int(row["predicted_supported"]) == 1
        for row in rows
    )
    fn = sum(
        int(row["gold_supported"]) == 1 and int(row["predicted_supported"]) == 0
        for row in rows
    )
    tn = sum(
        int(row["gold_supported"]) == 0 and int(row["predicted_supported"]) == 0
        for row in rows
    )
    total = len(rows)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    accuracy = (tp + tn) / total if total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    balanced_accuracy = (recall + specificity) / 2
    return {
        "n": total,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "f1": f1,
        "balanced_accuracy": balanced_accuracy,
    }


def choose_threshold(
    claims: list[dict],
    references_by_id: dict[str, dict],
    identifiers_by_id: dict[str, dict],
    catalog: dict[str, dict[str, set[str]]],
) -> tuple[float, list[dict]]:
    development = [row for row in claims if row["split"] == "development"]
    candidates = [round(value / 100, 2) for value in range(30, 76, 5)]
    results: list[dict] = []
    for threshold in candidates:
        audited = [
            predict_claim(
                claim,
                references_by_id,
                identifiers_by_id,
                catalog,
                threshold,
            )
            for claim in development
        ]
        metrics = binary_metrics(audited)
        results.append(
            {
                "threshold": f"{threshold:.2f}",
                "development_accuracy": f"{metrics['accuracy']:.4f}",
                "development_precision": f"{metrics['precision']:.4f}",
                "development_recall": f"{metrics['recall']:.4f}",
                "development_f1": f"{metrics['f1']:.4f}",
                "development_balanced_accuracy": (
                    f"{metrics['balanced_accuracy']:.4f}"
                ),
            }
        )
    best = max(
        results,
        key=lambda row: (
            float(row["development_balanced_accuracy"]),
            float(row["development_f1"]),
            float(row["development_recall"]),
            -float(row["threshold"]),
        ),
    )
    return float(best["threshold"]), results


def report_markdown(summary: dict, identifier_rows: list[dict]) -> str:
    metrics = summary["evaluation_metrics"]
    scenario = summary["scenario_performance"]
    false_positives = summary["false_positive_count"]
    false_negatives = summary["false_negative_count"]
    identifier_failures = sum(
        row["identifier_status"] == "NEEDS_REVIEW" for row in identifier_rows
    )
    lines = [
        "# Claim-to-Evidence Auditor report",
        "",
        "## Benchmark scope",
        "",
        f"- {summary['claim_count']} fully synthetic annotated claims",
        f"- {summary['reference_count']} fully synthetic references",
        f"- {summary['development_claims']} development claims used only to choose the threshold",
        f"- {summary['evaluation_claims']} held-out evaluation claims",
        f"- {summary['planted_identifier_errors']} planted identifier problems",
        f"- {identifier_failures} reference rows flagged (duplicates can flag both records)",
        "",
        "The DOI-like strings are local synthetic test identifiers. The offline",
        "registry test does not assert that they are registered in the global DOI system.",
        "",
        "## Held-out claim-support performance",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Accuracy | {metrics['accuracy']:.1%} |",
        f"| Precision | {metrics['precision']:.1%} |",
        f"| Recall | {metrics['recall']:.1%} |",
        f"| Specificity | {metrics['specificity']:.1%} |",
        f"| F1 | {metrics['f1']:.1%} |",
        f"| False positives | {false_positives} |",
        f"| False negatives | {false_negatives} |",
        "",
        "## Performance by planted scenario",
        "",
        "| Scenario | Claims | Correct | Accuracy |",
        "|---|---:|---:|---:|",
    ]
    for name, values in sorted(scenario.items()):
        lines.append(
            f"| {name} | {values['n']} | {values['correct']} | "
            f"{values['accuracy']:.1%} |"
        )
    lines.extend(
        [
            "",
            "## What the tool checks",
            "",
            "- citation-to-reference mapping;",
            "- DOI syntax, normalization, duplicates, and offline registry presence;",
            "- DOI-to-title metadata consistency;",
            "- population, intervention, comparator, outcome, and design mismatches;",
            "- direction-of-effect contradictions;",
            "- numerical effect discrepancies; and",
            "- low lexical and structured support scores.",
            "",
            "## What still requires a human",
            "",
            "- judging whether a paraphrase preserves scientific meaning;",
            "- deciding whether an effect is clinically important;",
            "- reading full text, tables, supplements, and corrections;",
            "- resolving valid sources that are absent from the selected registry;",
            "- reviewing false positives before accusing an author of fabrication; and",
            "- approving every correction to the manuscript or reference list.",
            "",
            "## Limitations",
            "",
            "This is a deterministic teaching baseline evaluated on synthetic text. It",
            "does not read PDFs, infer study quality, detect every form of negation,",
            "replace a librarian, or validate production manuscripts. Accuracy from",
            "this benchmark must not be generalized to journals, specialties, or models.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    references = read_csv(DATA / "synthetic_references.csv")
    registry = read_csv(DATA / "offline_doi_registry.csv")
    claims = read_csv(DATA / "annotated_claims.csv")
    references_by_id = {row["reference_id"]: row for row in references}

    identifier_rows, identifiers_by_id = identifier_audit(references, registry)
    catalog = term_catalog(references)
    threshold, threshold_rows = choose_threshold(
        claims, references_by_id, identifiers_by_id, catalog
    )
    claim_results = [
        predict_claim(
            claim,
            references_by_id,
            identifiers_by_id,
            catalog,
            threshold,
        )
        for claim in claims
    ]
    evaluation = [row for row in claim_results if row["split"] == "evaluation"]
    metrics = binary_metrics(evaluation)
    false_positives = [
        row
        for row in evaluation
        if int(row["gold_supported"]) == 0
        and int(row["predicted_supported"]) == 1
    ]
    false_negatives = [
        row
        for row in evaluation
        if int(row["gold_supported"]) == 1
        and int(row["predicted_supported"]) == 0
    ]
    review_queue = [
        row for row in evaluation if row["predicted_status"] == "NEEDS_REVIEW"
    ]

    scenario_performance: dict[str, dict] = {}
    for scenario in sorted({row["scenario"] for row in evaluation}):
        scenario_rows = [row for row in evaluation if row["scenario"] == scenario]
        correct = sum(
            int(row["gold_supported"]) == int(row["predicted_supported"])
            for row in scenario_rows
        )
        scenario_performance[scenario] = {
            "n": len(scenario_rows),
            "correct": correct,
            "accuracy": correct / len(scenario_rows),
        }

    summary = {
        "project": "Claim-to-Evidence Auditor",
        "data_type": "fully synthetic",
        "claim_count": len(claims),
        "reference_count": len(references),
        "development_claims": sum(row["split"] == "development" for row in claims),
        "evaluation_claims": len(evaluation),
        "selected_threshold": threshold,
        "evaluation_metrics": metrics,
        "false_positive_count": len(false_positives),
        "false_negative_count": len(false_negatives),
        "review_queue_count": len(review_queue),
        "identifier_problems_detected": sum(
            row["identifier_status"] == "NEEDS_REVIEW"
            for row in identifier_rows
        ),
        "planted_identifier_errors": sum(
            row["identifier_issue_planted"] != "none" for row in references
        ),
        "scenario_performance": scenario_performance,
        "governance": {
            "human_final_authority": True,
            "automatic_manuscript_edits": False,
            "automatic_accusations_of_fabrication": False,
            "offline_registry_only": True,
        },
    }

    write_csv(DATA / "reference_identifier_audit.csv", identifier_rows)
    write_csv(DATA / "claim_audit_results.csv", claim_results)
    write_csv(DATA / "threshold_selection.csv", threshold_rows)
    result_fields = list(claim_results[0])
    write_csv(DATA / "false_positives.csv", false_positives, result_fields)
    write_csv(DATA / "false_negatives.csv", false_negatives, result_fields)
    write_csv(DATA / "human_review_queue.csv", review_queue, result_fields)
    (DATA / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / "evidence_audit_report.md").write_text(
        report_markdown(summary, identifier_rows), encoding="utf-8"
    )

    print(
        "Held-out evaluation: "
        f"accuracy={metrics['accuracy']:.4f} "
        f"precision={metrics['precision']:.4f} "
        f"recall={metrics['recall']:.4f} "
        f"f1={metrics['f1']:.4f}"
    )
    print(f"Selected development threshold: {threshold:.2f}")
    print(f"False positives: {len(false_positives)}")
    print(f"False negatives: {len(false_negatives)}")
    print(
        "Identifier problems detected: "
        f"{summary['identifier_problems_detected']}"
    )


if __name__ == "__main__":
    main()
