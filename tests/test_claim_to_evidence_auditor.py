from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "claim_auditor"


def read_csv(name: str) -> list[dict]:
    with (DATA / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def digest(name: str) -> str:
    return hashlib.sha256((DATA / name).read_bytes()).hexdigest()


class ClaimToEvidenceAuditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(
            [sys.executable, "scripts/generate_claim_auditor_data.py"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [sys.executable, "scripts/claim_to_evidence_auditor.py"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        cls.claims = read_csv("annotated_claims.csv")
        cls.references = read_csv("synthetic_references.csv")
        cls.identifier_audit = read_csv("reference_identifier_audit.csv")
        cls.results = read_csv("claim_audit_results.csv")
        cls.summary = json.loads((DATA / "summary.json").read_text())

    def test_generator_is_deterministic(self) -> None:
        names = [
            "annotated_claims.csv",
            "synthetic_references.csv",
            "offline_doi_registry.csv",
            "synthetic_manuscript_excerpt.md",
        ]
        before = {name: digest(name) for name in names}
        subprocess.run(
            [sys.executable, "scripts/generate_claim_auditor_data.py"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        after = {name: digest(name) for name in names}
        self.assertEqual(before, after)

    def test_declared_split_is_present(self) -> None:
        development = [row for row in self.claims if row["split"] == "development"]
        evaluation = [row for row in self.claims if row["split"] == "evaluation"]
        self.assertEqual(len(development), 30)
        self.assertEqual(len(evaluation), 90)
        self.assertEqual(
            {row["gold_status"] for row in self.claims},
            {"SUPPORTED", "NEEDS_REVIEW"},
        )

    def test_claim_and_reference_identifiers_are_unique(self) -> None:
        claim_ids = [row["claim_id"] for row in self.claims]
        reference_ids = [row["reference_id"] for row in self.references]
        self.assertEqual(len(claim_ids), len(set(claim_ids)))
        self.assertEqual(len(reference_ids), len(set(reference_ids)))

    def test_all_content_is_declared_synthetic(self) -> None:
        manifest = json.loads((DATA / "dataset_manifest.json").read_text())
        self.assertIn("Fully synthetic", manifest["provenance"])
        self.assertIn("do not assert registration", manifest["doi_notice"])
        self.assertTrue(
            all(row["annotation_source"] == "deterministic_synthetic_rule" for row in self.claims)
        )

    def test_every_planted_identifier_error_is_flagged(self) -> None:
        planted = {
            row["reference_id"]
            for row in self.references
            if row["identifier_issue_planted"] != "none"
        }
        flagged = {
            row["reference_id"]
            for row in self.identifier_audit
            if row["identifier_status"] == "NEEDS_REVIEW"
        }
        self.assertEqual(len(planted), 5)
        self.assertTrue(planted.issubset(flagged))
        self.assertEqual(self.summary["identifier_problems_detected"], len(flagged))

    def test_identifier_mismatch_claims_are_never_cleared(self) -> None:
        rows = [
            row
            for row in self.results
            if row["split"] == "evaluation"
            and row["scenario"] == "identifier_mismatch"
        ]
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row["predicted_status"] == "NEEDS_REVIEW" for row in rows))

    def test_threshold_is_selected_without_evaluation_labels(self) -> None:
        thresholds = read_csv("threshold_selection.csv")
        self.assertGreater(len(thresholds), 1)
        selected = float(self.summary["selected_threshold"])
        self.assertIn(selected, {float(row["threshold"]) for row in thresholds})
        self.assertTrue(
            all(key.startswith("development_") or key == "threshold" for key in thresholds[0])
        )

    def test_held_out_accuracy_is_useful_but_imperfect(self) -> None:
        metrics = self.summary["evaluation_metrics"]
        self.assertGreaterEqual(metrics["accuracy"], 0.80)
        self.assertLess(metrics["accuracy"], 1.0)
        self.assertGreater(metrics["precision"], 0.80)
        self.assertGreater(metrics["recall"], 0.80)
        self.assertGreater(metrics["false_positive"], 0)
        self.assertGreater(metrics["false_negative"], 0)

    def test_false_positive_and_false_negative_files_match_results(self) -> None:
        false_positives = read_csv("false_positives.csv")
        false_negatives = read_csv("false_negatives.csv")
        expected_fp = {
            row["claim_id"]
            for row in self.results
            if row["split"] == "evaluation"
            and row["gold_supported"] == "0"
            and row["predicted_supported"] == "1"
        }
        expected_fn = {
            row["claim_id"]
            for row in self.results
            if row["split"] == "evaluation"
            and row["gold_supported"] == "1"
            and row["predicted_supported"] == "0"
        }
        self.assertEqual({row["claim_id"] for row in false_positives}, expected_fp)
        self.assertEqual({row["claim_id"] for row in false_negatives}, expected_fn)

    def test_human_review_queue_matches_tool_output(self) -> None:
        queue = read_csv("human_review_queue.csv")
        expected = {
            row["claim_id"]
            for row in self.results
            if row["split"] == "evaluation"
            and row["predicted_status"] == "NEEDS_REVIEW"
        }
        self.assertEqual({row["claim_id"] for row in queue}, expected)
        self.assertEqual(self.summary["review_queue_count"], len(queue))

    def test_tool_never_claims_automatic_final_authority(self) -> None:
        governance = self.summary["governance"]
        self.assertTrue(governance["human_final_authority"])
        self.assertFalse(governance["automatic_manuscript_edits"])
        self.assertFalse(governance["automatic_accusations_of_fabrication"])
        self.assertTrue(governance["offline_registry_only"])

    def test_report_discloses_limitations(self) -> None:
        report = (DATA / "evidence_audit_report.md").read_text(encoding="utf-8")
        for phrase in (
            "fully synthetic",
            "False positives",
            "False negatives",
            "What still requires a human",
            "does not read PDFs",
            "must not be generalized",
        ):
            self.assertIn(phrase, report)


if __name__ == "__main__":
    unittest.main()
