"""Validation tests for the Health-Data Workflow Doctor demonstration."""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from generate_workflow_doctor_data import (  # noqa: E402
    FIELDNAMES,
    MANIFEST_FIELDS,
    build_base_rows,
    inject_errors,
    render_csv,
)
from health_data_workflow_doctor import (  # noqa: E402
    ALIASES,
    AUDIT_FIELDS,
    REQUIRED_FIELDS,
    diagnose_and_repair,
)


class WorkflowDoctorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dirty_rows, cls.manifest = inject_errors(build_base_rows())
        cls.result = diagnose_and_repair(
            [
                {field: str(value) for field, value in row.items()}
                for row in cls.dirty_rows
            ]
        )

    def test_generator_is_deterministic(self) -> None:
        dirty_again, manifest_again = inject_errors(build_base_rows())
        self.assertEqual(
            render_csv(FIELDNAMES, self.dirty_rows),
            render_csv(FIELDNAMES, dirty_again),
        )
        self.assertEqual(
            render_csv(MANIFEST_FIELDS, self.manifest),
            render_csv(MANIFEST_FIELDS, manifest_again),
        )

    def test_every_planted_rule_is_observed(self) -> None:
        observed = {
            (event["participant_id"], event["rule_id"])
            for event in self.result.audit_rows
        }
        missing = [
            error
            for error in self.manifest
            if (error["participant_id"].strip(), error["expected_rule_id"])
            not in observed
        ]
        self.assertEqual(missing, [])

    def test_clean_identifiers_are_unique(self) -> None:
        identifiers = [row["participant_id"] for row in self.result.clean_rows]
        self.assertEqual(len(identifiers), len(set(identifiers)))

    def test_clean_rows_use_canonical_categories(self) -> None:
        for row in self.result.clean_rows:
            self.assertIn(row["sex_at_baseline"], set(ALIASES["sex_at_baseline"].values()))
            self.assertIn(
                row["region"],
                set(ALIASES["region"].values()) | {"unknown"},
            )
            self.assertIn(
                row["smoking_status"],
                set(ALIASES["smoking_status"].values()) | {"unknown"},
            )
            self.assertIn(row["has_diabetes"], {"0", "1"})
            self.assertIn(
                row["followup_status"],
                set(ALIASES["followup_status"].values()) | {"unknown"},
            )

    def test_clean_rows_have_required_values_and_ordered_bp(self) -> None:
        for row in self.result.clean_rows:
            self.assertTrue(all(row[field] for field in REQUIRED_FIELDS))
            self.assertGreater(int(row["systolic_bp"]), int(row["diastolic_bp"]))

    def test_ambiguous_and_conflicting_rows_are_not_guessed(self) -> None:
        clean_ids = {row["participant_id"] for row in self.result.clean_rows}
        for participant_id in {"HWD0007", "HWD0021", "HWD0090"}:
            self.assertNotIn(participant_id, clean_ids)

        quarantine_ids = {
            row["participant_id"].strip()
            for row in self.result.quarantined_rows
        }
        for participant_id in {"HWD0007", "HWD0021", "HWD0090"}:
            self.assertIn(participant_id, quarantine_ids)

    def test_known_safe_repairs_are_applied(self) -> None:
        clean = {row["participant_id"]: row for row in self.result.clean_rows}
        self.assertEqual(clean["HWD0011"]["sex_at_baseline"], "female")
        self.assertEqual(clean["HWD0015"]["region"], "NCR")
        self.assertEqual(clean["HWD0024"]["visit_date"], "2026-04-07")
        self.assertEqual(clean["HWD0050"]["region"], "unknown")
        self.assertEqual(clean["HWD0069"]["visit_date"], "2026-02-16")
        self.assertEqual(clean["HWD0080"]["age_years"], "67")

    def test_published_dirty_csv_escapes_formula_injection(self) -> None:
        dirty = {str(row["participant_id"]).strip(): row for row in self.dirty_rows}
        self.assertEqual(dirty["HWD0039"]["systolic_bp"], "'=120+5")
        self.assertTrue(
            any(
                event["participant_id"] == "HWD0039"
                and event["rule_id"] == "R009"
                and event["action"] == "quarantined"
                for event in self.result.audit_rows
            )
        )

    def test_summary_and_audit_are_internally_consistent(self) -> None:
        summary = self.result.summary
        self.assertEqual(summary["audit_events"], len(self.result.audit_rows))
        self.assertEqual(summary["clean_rows"], len(self.result.clean_rows))
        self.assertEqual(
            summary["quarantined_rows"],
            len(self.result.quarantined_rows),
        )
        self.assertTrue(all(summary["clean_validation"].values()))


if __name__ == "__main__":
    unittest.main()
