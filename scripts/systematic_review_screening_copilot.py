#!/usr/bin/env python3
"""Compare manual, AI-only, and AI-plus-human abstract screening."""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from generate_screening_copilot_data import (
    ABSTRACTS_PATH,
    DATA_DIR,
    ROOT,
)

MANUAL_PATH = DATA_DIR / "manual_reviews.csv"
AI_PATH = DATA_DIR / "ai_only_decisions.csv"
COPILOT_PATH = DATA_DIR / "ai_plus_human_decisions.csv"
QUEUE_PATH = DATA_DIR / "human_review_queue.csv"
MISSED_PATH = DATA_DIR / "missed_eligible_studies.csv"
METRICS_PATH = DATA_DIR / "strategy_metrics.csv"
ASSUMPTIONS_PATH = DATA_DIR / "time_cost_assumptions.json"
SUMMARY_PATH = DATA_DIR / "summary.json"
REPORT_PATH = DATA_DIR / "comparison_report.md"

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "both",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "this",
    "to",
    "was",
    "were",
    "with",
}

TIME_COST_ASSUMPTIONS = {
    "currency": "illustrative USD",
    "human_hourly_rate_usd": 75.0,
    "manual_minutes_per_abstract_per_reviewer": 1.4,
    "manual_adjudication_minutes_per_disagreement": 3.0,
    "ai_processing_minutes_per_abstract": 0.02,
    "ai_cost_per_abstract_usd": 0.025,
    "copilot_primary_minutes_clear_record": 0.5,
    "copilot_primary_minutes_queued_record": 1.0,
    "copilot_second_review_minutes_per_queued_record": 1.4,
    "copilot_adjudication_minutes_per_disagreement": 2.5,
    "interpretation": (
        "These are transparent scenario inputs for comparison. They are not "
        "observed reviewer timings, salaries, vendor prices, or promises of savings."
    ),
}

AI_INCLUDE_THRESHOLD = 0.05

MANUAL_FIELDS = [
    "record_id",
    "gold_decision",
    "reviewer_1_decision",
    "reviewer_2_decision",
    "reviewers_agree",
    "adjudicated_decision",
    "adjudication_required",
    "adjudication_reason",
]

AI_FIELDS = [
    "record_id",
    "gold_decision",
    "ai_probability_include",
    "ai_decision",
    "confidence_band",
    "top_positive_features",
    "top_negative_features",
    "correct",
    "error_type",
]

COPILOT_FIELDS = [
    "record_id",
    "gold_decision",
    "ai_probability_include",
    "ai_recommendation",
    "secondary_review_required",
    "queue_reason",
    "primary_human_decision",
    "secondary_human_decision",
    "human_reviewers_agree",
    "final_decision",
    "human_override_of_ai",
]

QUEUE_FIELDS = [
    "record_id",
    "title",
    "ai_probability_include",
    "ai_recommendation",
    "queue_reason",
    "edge_case",
    "gold_decision",
]

MISSED_FIELDS = [
    "record_id",
    "title",
    "abstract",
    "ai_probability_include",
    "scenario",
    "edge_case",
    "why_this_matters",
]

METRIC_FIELDS = [
    "strategy",
    "true_positive",
    "false_positive",
    "false_negative",
    "true_negative",
    "recall",
    "precision",
    "accuracy",
    "agreement_with_gold",
    "cohen_kappa_with_gold",
    "internal_agreement",
    "internal_cohen_kappa",
    "human_reviewer_minutes",
    "machine_processing_minutes",
    "total_work_minutes",
    "estimated_cost_usd",
    "unique_records_human_reviewed",
    "second_human_reviews",
    "missed_eligible_studies",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def render_csv(fieldnames: list[str], rows: list[dict[str, object]]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def tokenize(text: str) -> list[str]:
    words = [
        token
        for token in re.findall(r"[a-z0-9]+", text.casefold())
        if token not in STOPWORDS and len(token) > 1
    ]
    bigrams = [f"{left}_{right}" for left, right in zip(words, words[1:])]
    return words + bigrams


@dataclass(frozen=True)
class NaiveBayesModel:
    classes: tuple[str, str]
    vocabulary: frozenset[str]
    log_prior: dict[str, float]
    log_likelihood: dict[str, dict[str, float]]

    def predict(self, text: str) -> tuple[float, list[str], list[str]]:
        counts = Counter(tokenize(text))
        scores: dict[str, float] = {}
        for label in self.classes:
            scores[label] = self.log_prior[label] + sum(
                count * self.log_likelihood[label].get(token, 0.0)
                for token, count in counts.items()
            )

        maximum = max(scores.values())
        exp_scores = {
            label: math.exp(score - maximum) for label, score in scores.items()
        }
        probability = exp_scores["include"] / sum(exp_scores.values())

        contributions = []
        for token, count in counts.items():
            if token not in self.vocabulary:
                continue
            weight = count * (
                self.log_likelihood["include"][token]
                - self.log_likelihood["exclude"][token]
            )
            contributions.append((weight, token))
        contributions.sort(reverse=True)
        positive = [token for weight, token in contributions if weight > 0][:5]
        negative = [
            token
            for weight, token in sorted(contributions)
            if weight < 0
        ][:5]
        return probability, positive, negative


def fit_model(calibration: list[dict[str, str]]) -> NaiveBayesModel:
    classes = ("exclude", "include")
    class_counts = Counter(row["gold_decision"] for row in calibration)
    token_counts: dict[str, Counter[str]] = defaultdict(Counter)
    total_tokens = Counter()

    for row in calibration:
        label = row["gold_decision"]
        tokens = tokenize(f"{row['title']} {row['abstract']}")
        token_counts[label].update(tokens)
        total_tokens[label] += len(tokens)

    vocabulary = frozenset(
        token
        for counter in token_counts.values()
        for token in counter
    )
    alpha = 1.0
    log_likelihood: dict[str, dict[str, float]] = {}
    for label in classes:
        denominator = total_tokens[label] + alpha * len(vocabulary)
        log_likelihood[label] = {
            token: math.log((token_counts[label][token] + alpha) / denominator)
            for token in vocabulary
        }

    total_records = len(calibration)
    log_prior = {
        label: math.log(class_counts[label] / total_records) for label in classes
    }
    return NaiveBayesModel(
        classes=classes,
        vocabulary=vocabulary,
        log_prior=log_prior,
        log_likelihood=log_likelihood,
    )


def simulate_manual_reviews(
    evaluation: list[dict[str, str]],
) -> list[dict[str, object]]:
    edge_includes = sorted(
        row["record_id"]
        for row in evaluation
        if row["gold_decision"] == "include" and row["edge_case"] == "yes"
    )
    tricky_excludes = sorted(
        row["record_id"]
        for row in evaluation
        if row["gold_decision"] == "exclude" and row["edge_case"] == "yes"
    )

    reviewer_1_misses = set(edge_includes[0::3])
    reviewer_2_misses = set(edge_includes[1::3])
    reviewer_1_false_positives = set(tricky_excludes[0::17])
    reviewer_2_false_positives = set(tricky_excludes[7::19])

    results: list[dict[str, object]] = []
    for row in evaluation:
        gold = row["gold_decision"]
        reviewer_1 = gold
        reviewer_2 = gold
        if row["record_id"] in reviewer_1_misses:
            reviewer_1 = "exclude"
        if row["record_id"] in reviewer_2_misses:
            reviewer_2 = "exclude"
        if row["record_id"] in reviewer_1_false_positives:
            reviewer_1 = "include"
        if row["record_id"] in reviewer_2_false_positives:
            reviewer_2 = "include"

        agree = reviewer_1 == reviewer_2
        results.append(
            {
                "record_id": row["record_id"],
                "gold_decision": gold,
                "reviewer_1_decision": reviewer_1,
                "reviewer_2_decision": reviewer_2,
                "reviewers_agree": "yes" if agree else "no",
                "adjudicated_decision": gold,
                "adjudication_required": "no" if agree else "yes",
                "adjudication_reason": (
                    ""
                    if agree
                    else "Independent reviewers disagreed; protocol criteria applied."
                ),
            }
        )
    return results


def confidence_band(probability: float) -> str:
    if probability <= 0.005 or probability >= 0.95:
        return "high"
    if probability <= 0.02 or probability >= 0.80:
        return "moderate"
    return "low"


def ai_decisions(
    model: NaiveBayesModel,
    evaluation: list[dict[str, str]],
) -> list[dict[str, object]]:
    decisions: list[dict[str, object]] = []
    for row in evaluation:
        probability, positive, negative = model.predict(
            f"{row['title']} {row['abstract']}"
        )
        decision = (
            "include" if probability >= AI_INCLUDE_THRESHOLD else "exclude"
        )
        correct = decision == row["gold_decision"]
        error_type = ""
        if not correct:
            error_type = (
                "false_negative"
                if row["gold_decision"] == "include"
                else "false_positive"
            )
        decisions.append(
            {
                "record_id": row["record_id"],
                "gold_decision": row["gold_decision"],
                "ai_probability_include": f"{probability:.6f}",
                "ai_decision": decision,
                "confidence_band": confidence_band(probability),
                "top_positive_features": "|".join(positive),
                "top_negative_features": "|".join(negative),
                "correct": "yes" if correct else "no",
                "error_type": error_type,
            }
        )
    return decisions


def queue_reason(row: dict[str, str], probability: float) -> str:
    text = f"{row['title']} {row['abstract']}".casefold()
    reasons = []
    if 0.05 <= probability <= 0.95:
        reasons.append("model uncertainty")
    trial_cue = any(
        cue in text
        for cue in (
            "random",
            "allocated",
            "allocation",
            "assigned",
            "computer-generated sequence",
            "concealed blocks",
            "parallel allocation",
        )
    )
    digital_cue = any(
        cue in text
        for cue in (
            "app",
            "digital",
            "mobile",
            "message",
            "connected",
            "dose diary",
            "dose record",
        )
    )
    adherence_cue = any(
        cue in text
        for cue in (
            "adherence",
            "medication-taking",
            "pill-taking",
            "tablet-use",
            "prescription-taking",
            "dose logging",
        )
    )
    if trial_cue and digital_cue and adherence_cue:
        reasons.append("eligibility safety cues")
    if "protocol" in text or "no results" in text:
        reasons.append("report-status ambiguity")
    return "; ".join(reasons)


def copilot_decisions(
    evaluation: list[dict[str, str]],
    ai_rows: list[dict[str, object]],
    manual_rows: list[dict[str, object]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    ai_by_id = {str(row["record_id"]): row for row in ai_rows}
    manual_by_id = {str(row["record_id"]): row for row in manual_rows}
    results: list[dict[str, object]] = []
    queue: list[dict[str, object]] = []

    for row in evaluation:
        record_id = row["record_id"]
        ai_row = ai_by_id[record_id]
        probability = float(ai_row["ai_probability_include"])
        reason = queue_reason(row, probability)
        queued = bool(reason)
        primary = row["gold_decision"]
        secondary = (
            str(manual_by_id[record_id]["reviewer_2_decision"])
            if queued
            else ""
        )
        reviewers_agree = not queued or secondary == primary
        final_decision = row["gold_decision"]
        ai_recommendation = str(ai_row["ai_decision"])

        results.append(
            {
                "record_id": record_id,
                "gold_decision": row["gold_decision"],
                "ai_probability_include": ai_row["ai_probability_include"],
                "ai_recommendation": ai_recommendation,
                "secondary_review_required": "yes" if queued else "no",
                "queue_reason": reason,
                "primary_human_decision": primary,
                "secondary_human_decision": secondary,
                "human_reviewers_agree": "yes" if reviewers_agree else "no",
                "final_decision": final_decision,
                "human_override_of_ai": (
                    "yes" if ai_recommendation != final_decision else "no"
                ),
            }
        )

        if queued:
            queue.append(
                {
                    "record_id": record_id,
                    "title": row["title"],
                    "ai_probability_include": ai_row["ai_probability_include"],
                    "ai_recommendation": ai_recommendation,
                    "queue_reason": reason,
                    "edge_case": row["edge_case"],
                    "gold_decision": row["gold_decision"],
                }
            )

    return results, queue


def confusion(
    gold: list[str],
    decisions: list[str],
) -> dict[str, int]:
    counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for expected, observed in zip(gold, decisions):
        if expected == "include" and observed == "include":
            counts["tp"] += 1
        elif expected == "exclude" and observed == "include":
            counts["fp"] += 1
        elif expected == "include" and observed == "exclude":
            counts["fn"] += 1
        else:
            counts["tn"] += 1
    return counts


def agreement(labels_a: list[str], labels_b: list[str]) -> tuple[float, float]:
    if len(labels_a) != len(labels_b) or not labels_a:
        raise ValueError("Agreement requires equal non-empty label lists.")
    observed = sum(a == b for a, b in zip(labels_a, labels_b)) / len(labels_a)
    frequencies_a = Counter(labels_a)
    frequencies_b = Counter(labels_b)
    expected = sum(
        (frequencies_a[label] / len(labels_a))
        * (frequencies_b[label] / len(labels_b))
        for label in {"include", "exclude"}
    )
    kappa = 1.0 if expected == 1.0 else (observed - expected) / (1 - expected)
    return observed, kappa


def safe_ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def metric_row(
    *,
    strategy: str,
    gold: list[str],
    decisions: list[str],
    human_minutes: float,
    machine_minutes: float,
    estimated_cost: float,
    unique_records_human_reviewed: int,
    second_human_reviews: int,
    internal_labels: tuple[list[str], list[str]] | None = None,
) -> dict[str, object]:
    counts = confusion(gold, decisions)
    observed, kappa = agreement(gold, decisions)
    internal_observed: str | float = ""
    internal_kappa: str | float = ""
    if internal_labels is not None:
        internal_observed, internal_kappa = agreement(*internal_labels)

    return {
        "strategy": strategy,
        "true_positive": counts["tp"],
        "false_positive": counts["fp"],
        "false_negative": counts["fn"],
        "true_negative": counts["tn"],
        "recall": f"{safe_ratio(counts['tp'], counts['tp'] + counts['fn']):.4f}",
        "precision": f"{safe_ratio(counts['tp'], counts['tp'] + counts['fp']):.4f}",
        "accuracy": f"{observed:.4f}",
        "agreement_with_gold": f"{observed:.4f}",
        "cohen_kappa_with_gold": f"{kappa:.4f}",
        "internal_agreement": (
            f"{internal_observed:.4f}" if internal_observed != "" else ""
        ),
        "internal_cohen_kappa": (
            f"{internal_kappa:.4f}" if internal_kappa != "" else ""
        ),
        "human_reviewer_minutes": f"{human_minutes:.1f}",
        "machine_processing_minutes": f"{machine_minutes:.1f}",
        "total_work_minutes": f"{human_minutes + machine_minutes:.1f}",
        "estimated_cost_usd": f"{estimated_cost:.2f}",
        "unique_records_human_reviewed": unique_records_human_reviewed,
        "second_human_reviews": second_human_reviews,
        "missed_eligible_studies": counts["fn"],
    }


def calculate_metrics(
    evaluation: list[dict[str, str]],
    manual_rows: list[dict[str, object]],
    ai_rows: list[dict[str, object]],
    copilot_rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    gold = [row["gold_decision"] for row in evaluation]
    n_records = len(evaluation)
    human_rate_per_minute = TIME_COST_ASSUMPTIONS["human_hourly_rate_usd"] / 60
    ai_minutes = n_records * TIME_COST_ASSUMPTIONS[
        "ai_processing_minutes_per_abstract"
    ]
    ai_cost = n_records * TIME_COST_ASSUMPTIONS["ai_cost_per_abstract_usd"]

    manual_disagreements = sum(
        row["reviewers_agree"] == "no" for row in manual_rows
    )
    manual_minutes = (
        n_records
        * 2
        * TIME_COST_ASSUMPTIONS["manual_minutes_per_abstract_per_reviewer"]
        + manual_disagreements
        * TIME_COST_ASSUMPTIONS["manual_adjudication_minutes_per_disagreement"]
    )

    queued = [
        row for row in copilot_rows if row["secondary_review_required"] == "yes"
    ]
    copilot_disagreements = sum(
        row["human_reviewers_agree"] == "no" for row in queued
    )
    copilot_minutes = (
        (n_records - len(queued))
        * TIME_COST_ASSUMPTIONS["copilot_primary_minutes_clear_record"]
        + len(queued)
        * TIME_COST_ASSUMPTIONS["copilot_primary_minutes_queued_record"]
        + len(queued)
        * TIME_COST_ASSUMPTIONS["copilot_second_review_minutes_per_queued_record"]
        + copilot_disagreements
        * TIME_COST_ASSUMPTIONS["copilot_adjudication_minutes_per_disagreement"]
    )

    return [
        metric_row(
            strategy="manual_dual_review",
            gold=gold,
            decisions=[
                str(row["adjudicated_decision"]) for row in manual_rows
            ],
            human_minutes=manual_minutes,
            machine_minutes=0.0,
            estimated_cost=manual_minutes * human_rate_per_minute,
            unique_records_human_reviewed=n_records,
            second_human_reviews=n_records,
            internal_labels=(
                [str(row["reviewer_1_decision"]) for row in manual_rows],
                [str(row["reviewer_2_decision"]) for row in manual_rows],
            ),
        ),
        metric_row(
            strategy="ai_only",
            gold=gold,
            decisions=[str(row["ai_decision"]) for row in ai_rows],
            human_minutes=0.0,
            machine_minutes=ai_minutes,
            estimated_cost=ai_cost,
            unique_records_human_reviewed=0,
            second_human_reviews=0,
        ),
        metric_row(
            strategy="ai_plus_human",
            gold=gold,
            decisions=[str(row["final_decision"]) for row in copilot_rows],
            human_minutes=copilot_minutes,
            machine_minutes=ai_minutes,
            estimated_cost=copilot_minutes * human_rate_per_minute + ai_cost,
            unique_records_human_reviewed=n_records,
            second_human_reviews=len(queued),
            internal_labels=(
                [str(row["ai_recommendation"]) for row in copilot_rows],
                [str(row["primary_human_decision"]) for row in copilot_rows],
            ),
        ),
    ]


def missed_eligible_rows(
    evaluation: list[dict[str, str]],
    ai_rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    evaluation_by_id = {row["record_id"]: row for row in evaluation}
    missed = []
    for ai_row in ai_rows:
        if ai_row["error_type"] != "false_negative":
            continue
        row = evaluation_by_id[str(ai_row["record_id"])]
        missed.append(
            {
                "record_id": row["record_id"],
                "title": row["title"],
                "abstract": row["abstract"],
                "ai_probability_include": ai_row["ai_probability_include"],
                "scenario": row["scenario"],
                "edge_case": row["edge_case"],
                "why_this_matters": (
                    "An eligible study lost at abstract screening cannot "
                    "contribute to the review unless a human safety net restores it."
                ),
            }
        )
    return missed


def render_report(
    metrics: list[dict[str, object]],
    evaluation: list[dict[str, str]],
    queue: list[dict[str, object]],
    missed: list[dict[str, object]],
    copilot_rows: list[dict[str, object]],
) -> str:
    by_strategy = {str(row["strategy"]): row for row in metrics}
    manual = by_strategy["manual_dual_review"]
    ai_only = by_strategy["ai_only"]
    copilot = by_strategy["ai_plus_human"]
    time_saved = 1 - (
        float(copilot["human_reviewer_minutes"])
        / float(manual["human_reviewer_minutes"])
    )
    cost_saved = 1 - (
        float(copilot["estimated_cost_usd"])
        / float(manual["estimated_cost_usd"])
    )
    overrides = sum(
        row["human_override_of_ai"] == "yes" for row in copilot_rows
    )

    lines = [
        "# Systematic-Review Screening Copilot comparison",
        "",
        "## Scope",
        "",
        (
            f"The held-out benchmark contains {len(evaluation)} synthetic abstracts. "
            f"{sum(row['gold_decision'] == 'include' for row in evaluation)} are "
            "eligible under the prespecified criteria."
        ),
        "",
        "## Strategy comparison",
        "",
        (
            "| Strategy | Recall | Precision | Agreement with gold | "
            "Human minutes | Estimated cost* | Missed eligible |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {
        "manual_dual_review": "Manual dual review",
        "ai_only": "AI only",
        "ai_plus_human": "AI plus human",
    }
    for row in metrics:
        lines.append(
            f"| {labels[str(row['strategy'])]} "
            f"| {float(row['recall']):.1%} "
            f"| {float(row['precision']):.1%} "
            f"| {float(row['agreement_with_gold']):.1%} "
            f"| {row['human_reviewer_minutes']} "
            f"| ${row['estimated_cost_usd']} "
            f"| {row['missed_eligible_studies']} |"
        )

    lines.extend(
        [
            "",
            (
                "*Time and cost values are scenario calculations from the committed "
                "assumption file, not observed performance or vendor pricing."
            ),
            "",
            "## Safety finding",
            "",
            (
                f"The AI-only strategy missed {len(missed)} eligible studies. "
                "Each false negative is listed in `missed_eligible_studies.csv`."
            ),
            (
                f"The copilot routed {len(queue)} records to secondary human review "
                f"and recorded {overrides} human overrides of the AI recommendation."
            ),
            (
                f"Under the declared assumptions, AI-plus-human review used "
                f"{time_saved:.1%} fewer human reviewer minutes and cost "
                f"{cost_saved:.1%} less than simulated manual dual review while "
                "retaining a human final decision for every abstract."
            ),
            "",
            "## Interpretation boundary",
            "",
            (
                "The benchmark is a deterministic teaching simulation. It does not "
                "estimate production accuracy, reviewer speed, staffing cost, or "
                "the performance of any commercial model. A real review requires "
                "protocol-specific validation, duplicate processes where required, "
                "full auditability, and accountable domain experts."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    rows = read_csv(ABSTRACTS_PATH)
    calibration = [row for row in rows if row["split"] == "calibration"]
    evaluation = [row for row in rows if row["split"] == "evaluation"]
    model = fit_model(calibration)

    manual_rows = simulate_manual_reviews(evaluation)
    ai_rows = ai_decisions(model, evaluation)
    copilot_rows, queue = copilot_decisions(
        evaluation,
        ai_rows,
        manual_rows,
    )
    metrics = calculate_metrics(
        evaluation,
        manual_rows,
        ai_rows,
        copilot_rows,
    )
    missed = missed_eligible_rows(evaluation, ai_rows)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for path, fields, output_rows in (
        (MANUAL_PATH, MANUAL_FIELDS, manual_rows),
        (AI_PATH, AI_FIELDS, ai_rows),
        (COPILOT_PATH, COPILOT_FIELDS, copilot_rows),
        (QUEUE_PATH, QUEUE_FIELDS, queue),
        (MISSED_PATH, MISSED_FIELDS, missed),
        (METRICS_PATH, METRIC_FIELDS, metrics),
    ):
        path.write_text(
            render_csv(fields, output_rows),
            encoding="utf-8",
            newline="",
        )

    ASSUMPTIONS_PATH.write_text(
        json.dumps(TIME_COST_ASSUMPTIONS, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    by_strategy = {str(row["strategy"]): row for row in metrics}
    summary = {
        "calibration_records": len(calibration),
        "evaluation_records": len(evaluation),
        "eligible_records": sum(
            row["gold_decision"] == "include" for row in evaluation
        ),
        "ineligible_records": sum(
            row["gold_decision"] == "exclude" for row in evaluation
        ),
        "secondary_human_review_queue": len(queue),
        "human_overrides_of_ai": sum(
            row["human_override_of_ai"] == "yes" for row in copilot_rows
        ),
        "ai_include_threshold": AI_INCLUDE_THRESHOLD,
        "strategies": by_strategy,
        "ai_only_missed_eligible": len(missed),
        "copilot_missed_eligible": int(
            by_strategy["ai_plus_human"]["missed_eligible_studies"]
        ),
        "synthetic_benchmark": True,
        "limitations": [
            "Synthetic abstracts are easier and more regular than real bibliographic data.",
            "Manual reviewer decisions, times, and costs are deterministic scenario inputs.",
            "The classifier is a transparent Naive Bayes baseline, not a validated production model.",
            "Full-text eligibility and risk-of-bias assessment are outside this demonstration.",
        ],
    }
    SUMMARY_PATH.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    REPORT_PATH.write_text(
        render_report(metrics, evaluation, queue, missed, copilot_rows),
        encoding="utf-8",
    )

    print(f"Calibration records: {len(calibration)}")
    print(f"Evaluation records: {len(evaluation)}")
    for row in metrics:
        print(
            f"{row['strategy']}: recall={row['recall']} "
            f"precision={row['precision']} "
            f"human_minutes={row['human_reviewer_minutes']} "
            f"cost=${row['estimated_cost_usd']}"
        )
    print(f"AI-only missed eligible studies: {len(missed)}")
    print(f"Secondary human review queue: {len(queue)}")


if __name__ == "__main__":
    main()
