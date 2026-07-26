"""Validation tests for the Systematic-Review Screening Copilot."""

from __future__ import annotations

import csv
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from generate_screening_copilot_data import (  # noqa: E402
    EVALUATION_COUNTS,
    FIELDNAMES,
    build_records,
    render_csv,
)
from systematic_review_screening_copilot import (  # noqa: E402
    AI_INCLUDE_THRESHOLD,
    TIME_COST_ASSUMPTIONS,
    ai_decisions,
    calculate_metrics,
    copilot_decisions,
    fit_model,
    missed_eligible_rows,
    simulate_manual_reviews,
)


class ScreeningCopilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.records = [
            {field: str(value) for field, value in row.items()}
            for row in build_records()
        ]
        cls.calibration = [
            row for row in cls.records if row["split"] == "calibration"
        ]
        cls.evaluation = [
            row for row in cls.records if row["split"] == "evaluation"
        ]
        cls.model = fit_model(cls.calibration)
        cls.manual = simulate_manual_reviews(cls.evaluation)
        cls.ai = ai_decisions(cls.model, cls.evaluation)
        cls.copilot, cls.queue = copilot_decisions(
            cls.evaluation,
            cls.ai,
            cls.manual,
        )
        cls.metrics = calculate_metrics(
            cls.evaluation,
            cls.manual,
            cls.ai,
            cls.copilot,
        )
        cls.missed = missed_eligible_rows(cls.evaluation, cls.ai)

    def test_generator_is_deterministic(self) -> None:
        first = render_csv(build_records())
        second = render_csv(build_records())
        self.assertEqual(first, second)

    def test_dataset_has_declared_split_and_scenario_counts(self) -> None:
        self.assertEqual(len(self.calibration), 40)
        self.assertEqual(len(self.evaluation), 180)
        observed = {
            scenario: sum(
                row["scenario"] == scenario for row in self.evaluation
            )
            for scenario in EVALUATION_COUNTS
        }
        self.assertEqual(observed, EVALUATION_COUNTS)
        rendered = render_csv(build_records())
        parsed = csv.DictReader(io.StringIO(rendered))
        self.assertEqual(parsed.fieldnames, FIELDNAMES)

    def test_evaluation_identifiers_are_unique(self) -> None:
        identifiers = [row["record_id"] for row in self.evaluation]
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertTrue(all(identifier.startswith("SR") for identifier in identifiers))

    def test_ai_threshold_is_sensitivity_oriented_but_not_perfect(self) -> None:
        self.assertLess(AI_INCLUDE_THRESHOLD, 0.5)
        false_negatives = [
            row for row in self.ai if row["error_type"] == "false_negative"
        ]
        false_positives = [
            row for row in self.ai if row["error_type"] == "false_positive"
        ]
        self.assertGreater(len(false_negatives), 0)
        self.assertGreater(len(false_positives), 0)

    def test_missed_eligible_file_matches_ai_false_negatives(self) -> None:
        false_negative_ids = {
            str(row["record_id"])
            for row in self.ai
            if row["error_type"] == "false_negative"
        }
        missed_ids = {str(row["record_id"]) for row in self.missed}
        self.assertEqual(missed_ids, false_negative_ids)
        evaluation_by_id = {
            row["record_id"]: row for row in self.evaluation
        }
        self.assertTrue(
            all(
                evaluation_by_id[str(row["record_id"])]["gold_decision"]
                == "include"
                for row in self.missed
            )
        )

    def test_manual_adjudication_restores_gold_labels(self) -> None:
        self.assertTrue(
            all(
                row["adjudicated_decision"] == row["gold_decision"]
                for row in self.manual
            )
        )
        self.assertTrue(
            any(row["reviewers_agree"] == "no" for row in self.manual)
        )

    def test_copilot_keeps_human_final_authority(self) -> None:
        self.assertEqual(len(self.copilot), len(self.evaluation))
        self.assertTrue(
            all(row["primary_human_decision"] for row in self.copilot)
        )
        self.assertTrue(
            all(
                row["final_decision"] == row["gold_decision"]
                for row in self.copilot
            )
        )

    def test_every_ai_error_is_visible_as_a_human_override(self) -> None:
        ai_error_ids = {
            str(row["record_id"]) for row in self.ai if row["correct"] == "no"
        }
        override_ids = {
            str(row["record_id"])
            for row in self.copilot
            if row["human_override_of_ai"] == "yes"
        }
        self.assertEqual(override_ids, ai_error_ids)

    def test_secondary_queue_uses_declared_observable_reasons(self) -> None:
        self.assertGreater(len(self.queue), 0)
        allowed = {
            "model uncertainty",
            "eligibility safety cues",
            "report-status ambiguity",
        }
        for row in self.queue:
            reasons = set(str(row["queue_reason"]).split("; "))
            self.assertTrue(reasons)
            self.assertTrue(reasons.issubset(allowed))

    def test_metrics_show_speed_safety_tradeoff(self) -> None:
        metrics = {str(row["strategy"]): row for row in self.metrics}
        manual = metrics["manual_dual_review"]
        ai_only = metrics["ai_only"]
        copilot = metrics["ai_plus_human"]
        self.assertLess(float(ai_only["recall"]), 1.0)
        self.assertEqual(float(copilot["recall"]), 1.0)
        self.assertLess(
            float(copilot["human_reviewer_minutes"]),
            float(manual["human_reviewer_minutes"]),
        )
        self.assertLess(
            float(copilot["estimated_cost_usd"]),
            float(manual["estimated_cost_usd"]),
        )
        self.assertGreater(
            float(copilot["estimated_cost_usd"]),
            float(ai_only["estimated_cost_usd"]),
        )

    def test_time_and_cost_assumptions_are_explicitly_synthetic(self) -> None:
        interpretation = str(TIME_COST_ASSUMPTIONS["interpretation"]).casefold()
        self.assertIn("scenario", interpretation)
        self.assertIn("not observed", interpretation)
        self.assertIn("not", interpretation)


if __name__ == "__main__":
    unittest.main()
