#!/usr/bin/env python3
"""Create the deterministic synthetic dataset used by the first Data Lab note."""

from __future__ import annotations

import csv
import io
import random
from pathlib import Path

SEED = 20260726
N_PER_ARM = 160
ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "synthetic_followup_trial.csv"
DICTIONARY_PATH = ROOT / "data" / "data_dictionary.csv"

FIELDNAMES = [
    "participant_id",
    "study_arm",
    "age_years",
    "sex_at_baseline",
    "baseline_comorbidity",
    "followup_complete_30d",
]

DATA_DICTIONARY = [
    {
        "variable": "participant_id",
        "type": "string",
        "allowed_values": "SYN0001-SYN0320",
        "missing_allowed": "No",
        "definition": "Synthetic row identifier; not derived from a real person.",
    },
    {
        "variable": "study_arm",
        "type": "categorical",
        "allowed_values": "standard_workflow | reminder_bundle",
        "missing_allowed": "No",
        "definition": "Synthetic randomized workflow assignment.",
    },
    {
        "variable": "age_years",
        "type": "integer",
        "allowed_values": "18-80",
        "missing_allowed": "No",
        "definition": "Synthetic age at baseline in completed years.",
    },
    {
        "variable": "sex_at_baseline",
        "type": "categorical",
        "allowed_values": "female | male",
        "missing_allowed": "No",
        "definition": "Synthetic binary category generated for the teaching example.",
    },
    {
        "variable": "baseline_comorbidity",
        "type": "integer",
        "allowed_values": "0 | 1",
        "missing_allowed": "No",
        "definition": "Synthetic indicator of at least one baseline comorbidity.",
    },
    {
        "variable": "followup_complete_30d",
        "type": "integer",
        "allowed_values": "0 | 1 | blank",
        "missing_allowed": "Yes",
        "definition": "Synthetic completion of a 30-day follow-up assessment; blank means outcome status was not observed.",
    },
]


def build_rows() -> list[dict[str, str | int]]:
    """Return stable synthetic rows without reading any external data."""

    rng = random.Random(SEED)
    arms = ["standard_workflow"] * N_PER_ARM + ["reminder_bundle"] * N_PER_ARM
    rng.shuffle(arms)
    rows: list[dict[str, str | int]] = []

    for index, arm in enumerate(arms, start=1):
        age = round(min(80, max(18, rng.gauss(49, 13))))
        sex = "female" if rng.random() < 0.55 else "male"
        comorbidity_probability = min(0.78, max(0.10, 0.20 + 0.010 * (age - 30)))
        comorbidity = 1 if rng.random() < comorbidity_probability else 0

        completion_probability = (
            0.68
            + (0.11 if arm == "reminder_bundle" else 0.0)
            - 0.0025 * (age - 50)
            - 0.055 * comorbidity
        )
        completion_probability = min(0.92, max(0.35, completion_probability))
        completed = 1 if rng.random() < completion_probability else 0

        missing_probability = 0.035 + (0.010 if arm == "standard_workflow" else 0.0)
        observed: str | int = "" if rng.random() < missing_probability else completed

        rows.append(
            {
                "participant_id": f"SYN{index:04d}",
                "study_arm": arm,
                "age_years": age,
                "sex_at_baseline": sex,
                "baseline_comorbidity": comorbidity,
                "followup_complete_30d": observed,
            }
        )

    return rows


def render_csv(rows: list[dict[str, str | int]]) -> str:
    """Render rows with stable ordering and Unix line endings."""

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FIELDNAMES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def render_dictionary() -> str:
    """Render the fixed data dictionary."""

    fieldnames = [
        "variable",
        "type",
        "allowed_values",
        "missing_allowed",
        "definition",
    ]
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(DATA_DICTIONARY)
    return buffer.getvalue()


def main() -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(render_csv(build_rows()), encoding="utf-8", newline="")
    DICTIONARY_PATH.write_text(render_dictionary(), encoding="utf-8", newline="")
    print(f"Wrote {DATA_PATH.relative_to(ROOT)}")
    print(f"Wrote {DICTIONARY_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
