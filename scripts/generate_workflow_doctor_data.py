#!/usr/bin/env python3
"""Generate a deterministic synthetic registry with deliberately planted errors."""

from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 20260726
N_BASE_ROWS = 120
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "workflow_doctor"
RAW_PATH = DATA_DIR / "synthetic_health_registry_dirty.csv"
MANIFEST_PATH = DATA_DIR / "planted_error_manifest.csv"

FIELDNAMES = [
    "participant_id",
    "visit_date",
    "age_years",
    "sex_at_baseline",
    "region",
    "systolic_bp",
    "diastolic_bp",
    "smoking_status",
    "has_diabetes",
    "followup_status",
]

MANIFEST_FIELDS = [
    "error_id",
    "participant_id",
    "field",
    "error_type",
    "original_value",
    "corrupted_value",
    "expected_rule_id",
    "expected_disposition",
]


def build_base_rows() -> list[dict[str, str | int]]:
    """Return plausible synthetic observations without using external data."""

    rng = random.Random(SEED)
    start_date = date(2026, 1, 1)
    rows: list[dict[str, str | int]] = []

    for index in range(1, N_BASE_ROWS + 1):
        age = round(min(88, max(18, rng.gauss(51, 15))))
        diabetes_probability = min(0.58, max(0.04, 0.06 + (age - 30) * 0.008))
        diabetes = 1 if rng.random() < diabetes_probability else 0
        systolic = round(
            min(
                205,
                max(
                    88,
                    rng.gauss(116 + 0.38 * (age - 40) + 9 * diabetes, 13),
                ),
            )
        )
        diastolic = round(
            min(
                systolic - 12,
                max(48, rng.gauss(73 + 0.12 * (age - 40) + 3 * diabetes, 8)),
            )
        )
        smoking_roll = rng.random()
        smoking = (
            "never"
            if smoking_roll < 0.64
            else "former"
            if smoking_roll < 0.84
            else "current"
        )
        followup_roll = rng.random()
        followup = (
            "completed"
            if followup_roll < 0.78
            else "pending"
            if followup_roll < 0.93
            else "lost_to_followup"
        )

        rows.append(
            {
                "participant_id": f"HWD{index:04d}",
                "visit_date": (start_date + timedelta(days=rng.randrange(180))).isoformat(),
                "age_years": age,
                "sex_at_baseline": "female" if rng.random() < 0.55 else "male",
                "region": rng.choice(["NCR", "Luzon", "Visayas", "Mindanao"]),
                "systolic_bp": systolic,
                "diastolic_bp": diastolic,
                "smoking_status": smoking,
                "has_diabetes": diabetes,
                "followup_status": followup,
            }
        )

    return rows


def inject_errors(
    base_rows: list[dict[str, str | int]],
) -> tuple[list[dict[str, str | int]], list[dict[str, str]]]:
    """Return dirty rows plus a ground-truth manifest of deliberate corruptions."""

    rows = [dict(row) for row in base_rows]
    by_id = {str(row["participant_id"]): row for row in rows}
    manifest: list[dict[str, str]] = []

    def record(
        participant_id: str,
        field: str,
        error_type: str,
        original: object,
        corrupted: object,
        rule_id: str,
        disposition: str,
    ) -> None:
        manifest.append(
            {
                "error_id": f"E{len(manifest) + 1:03d}",
                "participant_id": participant_id,
                "field": field,
                "error_type": error_type,
                "original_value": str(original),
                "corrupted_value": str(corrupted),
                "expected_rule_id": rule_id,
                "expected_disposition": disposition,
            }
        )

    def corrupt(
        participant_id: str,
        field: str,
        value: object,
        error_type: str,
        rule_id: str,
        disposition: str,
    ) -> None:
        original = by_id[participant_id][field]
        by_id[participant_id][field] = value
        record(
            participant_id,
            field,
            error_type,
            original,
            value,
            rule_id,
            disposition,
        )

    corrupt("HWD0011", "sex_at_baseline", "F ", "category_alias", "R004", "repaired")
    corrupt("HWD0015", "region", "metro manila", "category_alias", "R004", "repaired")
    corrupt("HWD0018", "smoking_status", "Never Smoker", "category_alias", "R004", "repaired")
    corrupt("HWD0021", "visit_date", "02/03/2026", "ambiguous_date", "R010", "quarantined")
    corrupt("HWD0024", "visit_date", "2026/04/07", "date_format", "R010", "repaired")
    corrupt("HWD0027", "age_years", "", "required_missing", "R003", "quarantined")
    corrupt("HWD0031", "systolic_bp", "one twenty", "numeric_parse", "R006", "quarantined")

    original_systolic = by_id["HWD0035"]["systolic_bp"]
    original_diastolic = by_id["HWD0035"]["diastolic_bp"]
    by_id["HWD0035"]["systolic_bp"] = original_diastolic
    by_id["HWD0035"]["diastolic_bp"] = original_systolic
    record(
        "HWD0035",
        "systolic_bp|diastolic_bp",
        "swapped_blood_pressure",
        f"{original_systolic}|{original_diastolic}",
        f"{original_diastolic}|{original_systolic}",
        "R008",
        "repaired",
    )

    corrupt(
        "HWD0039",
        "systolic_bp",
        "'=120+5",
        "spreadsheet_formula",
        "R009",
        "quarantined",
    )
    corrupt("HWD0042", "diastolic_bp", " 85 ", "numeric_text", "R006", "repaired")
    corrupt("HWD0045", "has_diabetes", "Yes", "category_alias", "R004", "repaired")
    corrupt(
        "HWD0048",
        "followup_status",
        "lost follow up",
        "category_alias",
        "R004",
        "repaired",
    )
    corrupt("HWD0050", "region", "N/A", "optional_missing", "R005", "repaired")
    corrupt("HWD0054", "age_years", 9, "out_of_range", "R007", "quarantined")
    corrupt("HWD0059", "systolic_bp", 280, "out_of_range", "R007", "quarantined")
    corrupt(
        "HWD0061",
        "participant_id",
        " HWD0061 ",
        "identifier_whitespace",
        "R012",
        "repaired",
    )
    corrupt("HWD0069", "visit_date", "46069", "excel_serial_date", "R011", "repaired")
    corrupt("HWD0074", "followup_status", "", "optional_missing", "R005", "repaired")
    corrupt("HWD0080", "age_years", "67.0", "numeric_text", "R006", "repaired")
    corrupt("HWD0085", "smoking_status", "ex-smoker", "category_alias", "R004", "repaired")

    exact_duplicate = dict(by_id["HWD0003"])
    rows.append(exact_duplicate)
    record(
        "HWD0003",
        "*",
        "exact_duplicate",
        "one row",
        "two identical rows",
        "R001",
        "duplicate_removed",
    )

    conflicting_duplicate = dict(by_id["HWD0007"])
    conflicting_duplicate["systolic_bp"] = int(conflicting_duplicate["systolic_bp"]) + 25
    rows.append(conflicting_duplicate)
    record(
        "HWD0007",
        "systolic_bp",
        "conflicting_duplicate",
        by_id["HWD0007"]["systolic_bp"],
        conflicting_duplicate["systolic_bp"],
        "R002",
        "quarantined",
    )

    second_conflict = dict(by_id["HWD0090"])
    second_conflict["followup_status"] = (
        "pending"
        if second_conflict["followup_status"] != "pending"
        else "completed"
    )
    rows.append(second_conflict)
    record(
        "HWD0090",
        "followup_status",
        "conflicting_duplicate",
        by_id["HWD0090"]["followup_status"],
        second_conflict["followup_status"],
        "R002",
        "quarantined",
    )

    return rows, manifest


def render_csv(fieldnames: list[str], rows: list[dict[str, object]]) -> str:
    """Render stable UTF-8 CSV with Unix line endings."""

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def main() -> None:
    dirty_rows, manifest = inject_errors(build_base_rows())
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_PATH.write_text(
        render_csv(FIELDNAMES, dirty_rows),
        encoding="utf-8",
        newline="",
    )
    MANIFEST_PATH.write_text(
        render_csv(MANIFEST_FIELDS, manifest),
        encoding="utf-8",
        newline="",
    )
    print(f"Wrote {RAW_PATH.relative_to(ROOT)} ({len(dirty_rows)} rows)")
    print(f"Wrote {MANIFEST_PATH.relative_to(ROOT)} ({len(manifest)} planted errors)")


if __name__ == "__main__":
    main()
