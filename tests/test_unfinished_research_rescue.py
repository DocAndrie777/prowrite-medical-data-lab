from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "research_rescue"


def read_csv(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def digest(name: str) -> str:
    return hashlib.sha256((DATA / name).read_bytes()).hexdigest()


class UnfinishedResearchRescueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        for script in (
            "scripts/generate_research_rescue_cases.py",
            "scripts/unfinished_research_rescue.py",
        ):
            subprocess.run(
                [sys.executable, script],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
        cls.cases = read_csv("synthetic_case_studies.csv")
        cls.results = read_csv("diagnostic_results.csv")
        cls.summary = json.loads((DATA / "summary.json").read_text())

    def test_generator_is_deterministic(self) -> None:
        names = [
            "synthetic_case_studies.csv",
            "action_playbook.csv",
            "dataset_manifest.json",
        ]
        before = {name: digest(name) for name in names}
        subprocess.run(
            [sys.executable, "scripts/generate_research_rescue_cases.py"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        after = {name: digest(name) for name in names}
        self.assertEqual(before, after)

    def test_case_count_split_and_patterns(self) -> None:
        self.assertEqual(len(self.cases), 72)
        self.assertEqual(
            Counter(row["split"] for row in self.cases),
            {"development": 24, "evaluation": 48},
        )
        pattern_counts = Counter(row["case_pattern"] for row in self.cases)
        self.assertEqual(len(pattern_counts), 8)
        self.assertEqual(set(pattern_counts.values()), {9})

    def test_case_identifiers_are_unique(self) -> None:
        identifiers = [row["case_id"] for row in self.cases]
        self.assertEqual(len(identifiers), len(set(identifiers)))

    def test_provenance_is_synthetic(self) -> None:
        manifest = json.loads((DATA / "dataset_manifest.json").read_text())
        self.assertIn("Fully synthetic", manifest["provenance"])
        self.assertFalse(manifest["contains_patient_or_client_data"])
        self.assertTrue(
            all(
                row["annotation_source"] == "deterministic_synthetic_rule"
                for row in self.cases
            )
        )

    def test_held_out_diagnosis_is_useful_but_imperfect(self) -> None:
        metrics = self.summary["evaluation_metrics"]
        self.assertGreaterEqual(metrics["primary_blocker_accuracy"], 0.80)
        self.assertLess(metrics["primary_blocker_accuracy"], 1.0)
        self.assertGreaterEqual(metrics["high_risk_recall"], 0.80)
        self.assertGreater(metrics["false_diagnosis_count"], 0)

    def test_false_diagnosis_export_matches_results(self) -> None:
        exported = read_csv("false_diagnoses.csv")
        expected = {
            row["case_id"]
            for row in self.results
            if row["split"] == "evaluation" and row["blocker_correct"] == "0"
        }
        self.assertEqual({row["case_id"] for row in exported}, expected)
        self.assertEqual(
            len(exported),
            self.summary["evaluation_metrics"]["false_diagnosis_count"],
        )

    def test_priority_queue_is_risk_sorted(self) -> None:
        queue = read_csv("priority_queue.csv")
        scores = [int(row["predicted_risk_score"]) for row in queue]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(len(queue), 48)

    def test_recommendations_follow_the_public_playbook(self) -> None:
        playbook = {
            row["blocker_code"]: row["next_best_action"]
            for row in read_csv("action_playbook.csv")
        }
        for row in self.results:
            self.assertEqual(
                row["recommended_next_action"],
                playbook[row["predicted_primary_blocker"]],
            )

    def test_tool_preserves_human_final_authority(self) -> None:
        governance = self.summary["governance"]
        self.assertTrue(governance["human_final_authority"])
        self.assertFalse(governance["automatic_project_changes"])
        self.assertFalse(governance["automatic_ethics_or_statistical_decisions"])
        self.assertTrue(
            all(row["human_review_required"] == "YES" for row in self.results)
        )

    def test_report_discloses_limitations(self) -> None:
        report = (DATA / "rescue_report.md").read_text(encoding="utf-8")
        for phrase in (
            "fully synthetic",
            "False diagnoses",
            "What still requires a human",
            "not validated forecasts",
            "must not be generalized",
        ):
            self.assertIn(phrase, report)


if __name__ == "__main__":
    unittest.main()
