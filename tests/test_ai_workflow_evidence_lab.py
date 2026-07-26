from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "ai_workflow_evidence_lab"


def read_csv(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def digest(name: str) -> str:
    return hashlib.sha256((DATA / name).read_bytes()).hexdigest()


class AIWorkflowEvidenceLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        for script in (
            "scripts/generate_ai_workflow_benchmark.py",
            "scripts/ai_workflow_evidence_lab.py",
        ):
            subprocess.run(
                [sys.executable, script],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
        cls.tasks = read_csv("synthetic_tasks.csv")
        cls.observations = read_csv("benchmark_observations.csv")
        cls.summary = json.loads((DATA / "summary.json").read_text())

    def test_generator_is_deterministic(self) -> None:
        names = [
            "synthetic_tasks.csv",
            "benchmark_observations.csv",
            "scoring_rubric.csv",
            "evaluation_protocol.json",
        ]
        before = {name: digest(name) for name in names}
        subprocess.run(
            [sys.executable, "scripts/generate_ai_workflow_benchmark.py"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        after = {name: digest(name) for name in names}
        self.assertEqual(before, after)

    def test_task_and_observation_counts(self) -> None:
        self.assertEqual(len(self.tasks), 96)
        self.assertEqual(len(self.observations), 288)
        self.assertEqual(
            Counter(row["split"] for row in self.tasks),
            {"development": 24, "evaluation": 72},
        )

    def test_every_task_has_all_three_modes(self) -> None:
        modes: dict[str, set[str]] = defaultdict(set)
        for row in self.observations:
            modes[row["task_id"]].add(row["workflow_mode"])
        self.assertEqual(len(modes), 96)
        self.assertTrue(
            all(values == {"manual", "ai_only", "ai_plus_human"} for values in modes.values())
        )

    def test_task_mode_pairs_are_unique(self) -> None:
        pairs = [
            (row["task_id"], row["workflow_mode"]) for row in self.observations
        ]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_pass_rule_is_applied_exactly(self) -> None:
        for row in self.observations:
            expected = int(
                int(row["quality_score"]) >= 80
                and row["critical_error"] == "0"
                and row["privacy_control_failure"] == "0"
            )
            self.assertEqual(int(row["passed"]), expected)

    def test_summary_matches_comparison_export(self) -> None:
        exported = {
            row["workflow_mode"]: row for row in read_csv("mode_comparison.csv")
        }
        for mode, metrics in self.summary["mode_metrics"].items():
            self.assertAlmostEqual(
                float(exported[mode]["task_pass_rate"]),
                metrics["task_pass_rate"],
                places=4,
            )
            self.assertEqual(
                int(exported[mode]["privacy_control_failures"]),
                metrics["privacy_control_failures"],
            )

    def test_assisted_mode_improves_average_but_not_every_task(self) -> None:
        modes = self.summary["mode_metrics"]
        self.assertGreater(
            modes["ai_plus_human"]["mean_quality_score"],
            modes["manual"]["mean_quality_score"],
        )
        self.assertLess(
            modes["ai_plus_human"]["mean_elapsed_minutes"],
            modes["manual"]["mean_elapsed_minutes"],
        )
        self.assertGreater(self.summary["human_review_regression_count"], 0)
        self.assertEqual(
            len(read_csv("human_review_regressions.csv")),
            self.summary["human_review_regression_count"],
        )

    def test_ai_only_is_faster_but_less_reliable(self) -> None:
        modes = self.summary["mode_metrics"]
        self.assertLess(
            modes["ai_only"]["mean_elapsed_minutes"],
            modes["ai_plus_human"]["mean_elapsed_minutes"],
        )
        self.assertLess(
            modes["ai_only"]["task_pass_rate"],
            modes["ai_plus_human"]["task_pass_rate"],
        )

    def test_simulated_privacy_failures_are_scoped(self) -> None:
        failures = [
            row
            for row in self.observations
            if row["privacy_control_failure"] == "1"
        ]
        self.assertGreater(len(failures), 0)
        self.assertTrue(
            all(
                row["workflow_mode"] == "ai_only"
                and row["privacy_sensitivity"] == "RESTRICTED"
                for row in failures
            )
        )

    def test_governance_and_limitations_are_explicit(self) -> None:
        governance = self.summary["governance"]
        self.assertTrue(governance["synthetic_simulation_only"])
        self.assertFalse(governance["named_model_evaluated"])
        self.assertFalse(governance["real_workforce_evaluated"])
        self.assertTrue(governance["human_deployment_approval_required"])
        report = (DATA / "benchmark_report.md").read_text(encoding="utf-8")
        for phrase in (
            "does not establish",
            "fully synthetic",
            "Human review can miss errors",
            "locally representative tasks",
        ):
            self.assertIn(phrase, report)


if __name__ == "__main__":
    unittest.main()
