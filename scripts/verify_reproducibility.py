#!/usr/bin/env python3
"""Regenerate, byte-compare, and validate the first synthetic teaching dataset."""

from __future__ import annotations

import csv
import hashlib
import io
import sys
from collections import Counter
from pathlib import Path

from generate_synthetic_trial import (
    DATA_PATH,
    DICTIONARY_PATH,
    FIELDNAMES,
    N_PER_ARM,
    ROOT,
    build_rows,
    render_csv,
    render_dictionary,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def main() -> None:
    require(DATA_PATH.exists(), f"Missing {DATA_PATH.relative_to(ROOT)}")
    require(
        DICTIONARY_PATH.exists(),
        f"Missing {DICTIONARY_PATH.relative_to(ROOT)}",
    )

    expected_data = render_csv(build_rows()).encode("utf-8")
    actual_data = DATA_PATH.read_bytes()
    expected_dictionary = render_dictionary().encode("utf-8")
    actual_dictionary = DICTIONARY_PATH.read_bytes()

    require(
        actual_data == expected_data,
        "Committed synthetic data do not match the deterministic generator.",
    )
    require(
        actual_dictionary == expected_dictionary,
        "Committed data dictionary does not match its deterministic definition.",
    )

    rows = list(csv.DictReader(io.StringIO(actual_data.decode("utf-8"))))
    require(len(rows) == N_PER_ARM * 2, "Unexpected row count.")
    require(list(rows[0]) == FIELDNAMES, "Unexpected column order.")

    identifiers = [row["participant_id"] for row in rows]
    require(len(set(identifiers)) == len(identifiers), "Duplicate identifier.")
    require(
        identifiers == [f"SYN{index:04d}" for index in range(1, len(rows) + 1)],
        "Synthetic identifiers are incomplete or out of order.",
    )

    arm_counts = Counter(row["study_arm"] for row in rows)
    require(
        arm_counts == {
            "standard_workflow": N_PER_ARM,
            "reminder_bundle": N_PER_ARM,
        },
        f"Unexpected arm allocation: {arm_counts}",
    )

    for row in rows:
        require(18 <= int(row["age_years"]) <= 80, "Age outside 18-80.")
        require(
            row["sex_at_baseline"] in {"female", "male"},
            "Unexpected sex category.",
        )
        require(
            row["baseline_comorbidity"] in {"0", "1"},
            "Unexpected comorbidity value.",
        )
        require(
            row["followup_complete_30d"] in {"", "0", "1"},
            "Unexpected outcome value.",
        )

    print(f"Rows validated: {len(rows)}")
    print(f"Arm allocation: {dict(sorted(arm_counts.items()))}")
    print(f"Data SHA-256: {digest(actual_data)}")
    print(f"Dictionary SHA-256: {digest(actual_dictionary)}")
    print("Reproducibility check: PASS")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"Reproducibility check: FAIL - {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
