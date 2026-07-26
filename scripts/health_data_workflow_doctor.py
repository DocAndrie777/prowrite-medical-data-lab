#!/usr/bin/env python3
"""Diagnose and safely repair a deliberately messy synthetic health registry."""

from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from generate_workflow_doctor_data import (
    DATA_DIR,
    FIELDNAMES,
    MANIFEST_PATH,
    RAW_PATH,
    ROOT,
)

CLEAN_PATH = DATA_DIR / "synthetic_health_registry_clean.csv"
QUARANTINE_PATH = DATA_DIR / "quarantined_rows.csv"
AUDIT_PATH = DATA_DIR / "audit_log.csv"
RULES_PATH = DATA_DIR / "data_rules.csv"
SUMMARY_PATH = DATA_DIR / "summary.json"
REPORT_PATH = DATA_DIR / "before_after_report.md"

AUDIT_FIELDS = [
    "event_id",
    "source_row",
    "participant_id",
    "rule_id",
    "field",
    "severity",
    "action",
    "original_value",
    "new_value",
    "message",
]

QUARANTINE_FIELDS = ["source_row", *FIELDNAMES, "quarantine_reasons"]

RULES = [
    {
        "rule_id": "R001",
        "rule_name": "Exact duplicate",
        "field": "all",
        "severity": "warning",
        "diagnostic": "Rows with the same normalized identifier and identical values.",
        "automatic_action": "Keep the earliest source row and remove later copies.",
        "rationale": "No information is lost when every captured value is identical.",
    },
    {
        "rule_id": "R002",
        "rule_name": "Conflicting duplicate",
        "field": "participant_id",
        "severity": "critical",
        "diagnostic": "The same identifier appears in rows with different values.",
        "automatic_action": "Quarantine every row for that identifier.",
        "rationale": "The correct record cannot be selected without source verification.",
    },
    {
        "rule_id": "R003",
        "rule_name": "Missing required value",
        "field": "required fields",
        "severity": "critical",
        "diagnostic": "A required identifier, date, age, sex, blood pressure, or diabetes value is blank.",
        "automatic_action": "Quarantine the row; do not impute.",
        "rationale": "Silent imputation would introduce an undocumented analytical assumption.",
    },
    {
        "rule_id": "R004",
        "rule_name": "Recognized category alias",
        "field": "categorical fields",
        "severity": "warning",
        "diagnostic": "A documented alias maps unambiguously to one canonical category.",
        "automatic_action": "Replace the alias with its documented canonical value.",
        "rationale": "The mapping is explicit, deterministic, and reversible from the audit log.",
    },
    {
        "rule_id": "R005",
        "rule_name": "Optional value missing",
        "field": "region, smoking_status, followup_status",
        "severity": "info",
        "diagnostic": "A documented missing token or blank appears in an optional category.",
        "automatic_action": "Encode the value as unknown.",
        "rationale": "An explicit unknown category preserves missingness without inventing a value.",
    },
    {
        "rule_id": "R006",
        "rule_name": "Numeric parsing",
        "field": "numeric fields",
        "severity": "warning",
        "diagnostic": "A numeric field is stored as text or cannot be parsed as an integer.",
        "automatic_action": "Parse losslessly; quarantine if parsing is impossible.",
        "rationale": "Lossless type repair is safe, but interpretation of free text is not.",
    },
    {
        "rule_id": "R007",
        "rule_name": "Plausible range",
        "field": "age_years, systolic_bp, diastolic_bp",
        "severity": "critical",
        "diagnostic": "Age or blood pressure is outside the prespecified teaching range.",
        "automatic_action": "Quarantine the row; do not cap or overwrite.",
        "rationale": "An extreme value may be real, a unit error, or a transcription error.",
    },
    {
        "rule_id": "R008",
        "rule_name": "Swapped blood pressure fields",
        "field": "systolic_bp, diastolic_bp",
        "severity": "warning",
        "diagnostic": "Diastolic exceeds systolic, but swapping produces a plausible ordered pair.",
        "automatic_action": "Swap the two values and record both original values.",
        "rationale": "The repair is constrained to a recognizable two-column transposition.",
    },
    {
        "rule_id": "R009",
        "rule_name": "Spreadsheet formula or error token",
        "field": "all",
        "severity": "critical",
        "diagnostic": "A cell starts with '=' or contains a spreadsheet error token.",
        "automatic_action": "Quarantine the row; never evaluate the formula.",
        "rationale": "Evaluation is unsafe and the intended stored value is unknown.",
    },
    {
        "rule_id": "R010",
        "rule_name": "Date representation",
        "field": "visit_date",
        "severity": "warning",
        "diagnostic": "A date uses a supported alternate format or an ambiguous slash format.",
        "automatic_action": "Normalize unambiguous dates; quarantine ambiguous dates.",
        "rationale": "Day/month and month/day guesses can silently move observations in time.",
    },
    {
        "rule_id": "R011",
        "rule_name": "Excel serial date",
        "field": "visit_date",
        "severity": "warning",
        "diagnostic": "A five-digit date serial resolves inside the expected collection window.",
        "automatic_action": "Convert using the documented 1899-12-30 origin.",
        "rationale": "The conversion is deterministic and bounded to the expected years.",
    },
    {
        "rule_id": "R012",
        "rule_name": "Identifier whitespace",
        "field": "participant_id",
        "severity": "warning",
        "diagnostic": "A valid synthetic identifier has leading or trailing whitespace.",
        "automatic_action": "Trim surrounding whitespace.",
        "rationale": "Trimming restores the documented identifier without changing its content.",
    },
]

ALIASES = {
    "sex_at_baseline": {
        "female": "female",
        "f": "female",
        "woman": "female",
        "male": "male",
        "m": "male",
        "man": "male",
    },
    "region": {
        "ncr": "NCR",
        "metro manila": "NCR",
        "luzon": "Luzon",
        "visayas": "Visayas",
        "mindanao": "Mindanao",
    },
    "smoking_status": {
        "never": "never",
        "never smoker": "never",
        "former": "former",
        "ex-smoker": "former",
        "current": "current",
        "current smoker": "current",
    },
    "has_diabetes": {
        "0": "0",
        "no": "0",
        "false": "0",
        "1": "1",
        "yes": "1",
        "true": "1",
    },
    "followup_status": {
        "completed": "completed",
        "pending": "pending",
        "lost_to_followup": "lost_to_followup",
        "lost follow up": "lost_to_followup",
        "lost to followup": "lost_to_followup",
    },
}

MISSING_TOKENS = {"", "n/a", "na", "null", "none", "."}
FORMULA_ERRORS = {"#div/0!", "#n/a", "#name?", "#null!", "#num!", "#ref!", "#value!"}
RANGES = {
    "age_years": (18, 90),
    "systolic_bp": (70, 250),
    "diastolic_bp": (40, 150),
}
REQUIRED_FIELDS = {
    "participant_id",
    "visit_date",
    "age_years",
    "sex_at_baseline",
    "systolic_bp",
    "diastolic_bp",
    "has_diabetes",
}
OPTIONAL_CATEGORIES = {"region", "smoking_status", "followup_status"}


@dataclass
class Result:
    clean_rows: list[dict[str, str]]
    quarantined_rows: list[dict[str, str]]
    audit_rows: list[dict[str, str]]
    summary: dict[str, object]


class Auditor:
    """Collect deterministic audit events while normalizing rows."""

    def __init__(self) -> None:
        self.events: list[dict[str, str]] = []

    def add(
        self,
        *,
        source_row: str,
        participant_id: str,
        rule_id: str,
        field: str,
        severity: str,
        action: str,
        original_value: object,
        new_value: object,
        message: str,
    ) -> None:
        self.events.append(
            {
                "event_id": f"A{len(self.events) + 1:04d}",
                "source_row": source_row,
                "participant_id": participant_id,
                "rule_id": rule_id,
                "field": field,
                "severity": severity,
                "action": action,
                "original_value": str(original_value),
                "new_value": str(new_value),
                "message": message,
            }
        )


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def render_csv(fieldnames: list[str], rows: list[dict[str, object]]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def normalize_identifier(
    raw: str,
    source_row: int,
    auditor: Auditor,
) -> tuple[str, str | None]:
    normalized = raw.strip()
    if normalized != raw:
        auditor.add(
            source_row=str(source_row),
            participant_id=normalized,
            rule_id="R012",
            field="participant_id",
            severity="warning",
            action="normalized",
            original_value=raw,
            new_value=normalized,
            message="Trimmed identifier whitespace.",
        )
    if not normalized:
        return normalized, "R003: participant_id is required"
    if not re.fullmatch(r"HWD\d{4}", normalized):
        return normalized, "R003: participant_id does not match HWD####"
    return normalized, None


def contains_formula_token(value: str) -> bool:
    stripped = value.strip().casefold()
    formula_candidate = stripped[1:] if stripped.startswith("'") else stripped
    return formula_candidate.startswith("=") or formula_candidate in FORMULA_ERRORS


def normalize_integer(
    field: str,
    raw: str,
    source_row: int,
    participant_id: str,
    auditor: Auditor,
) -> tuple[str, str | None]:
    stripped = raw.strip()
    if contains_formula_token(raw):
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R009",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Spreadsheet formula or error token was not evaluated.",
        )
        return "", f"R009: {field} contains a spreadsheet token"
    if stripped.casefold() in MISSING_TOKENS:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R003",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Required numeric value is missing.",
        )
        return "", f"R003: {field} is required"

    try:
        numeric = float(stripped.replace(",", ""))
        if not numeric.is_integer():
            raise ValueError
        value = int(numeric)
    except ValueError:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R006",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Value cannot be losslessly parsed as an integer.",
        )
        return "", f"R006: {field} is not an integer"

    lower, upper = RANGES[field]
    if not lower <= value <= upper:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R007",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message=f"Value is outside the documented range {lower}-{upper}.",
        )
        return "", f"R007: {field} outside {lower}-{upper}"

    normalized = str(value)
    if raw != normalized:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R006",
            field=field,
            severity="warning",
            action="normalized",
            original_value=raw,
            new_value=normalized,
            message="Losslessly normalized numeric text to an integer.",
        )
    return normalized, None


def normalize_category(
    field: str,
    raw: str,
    source_row: int,
    participant_id: str,
    auditor: Auditor,
) -> tuple[str, str | None]:
    stripped = raw.strip()
    key = stripped.casefold()

    if contains_formula_token(raw):
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R009",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Spreadsheet formula or error token was not evaluated.",
        )
        return "", f"R009: {field} contains a spreadsheet token"

    if key in MISSING_TOKENS:
        if field in OPTIONAL_CATEGORIES:
            auditor.add(
                source_row=str(source_row),
                participant_id=participant_id,
                rule_id="R005",
                field=field,
                severity="info",
                action="normalized",
                original_value=raw,
                new_value="unknown",
                message="Encoded a documented optional missing value as unknown.",
            )
            return "unknown", None
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R003",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Required categorical value is missing.",
        )
        return "", f"R003: {field} is required"

    if key not in ALIASES[field]:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R004",
            field=field,
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Category is not canonical and has no documented alias.",
        )
        return "", f"R004: unrecognized {field} category"

    canonical = ALIASES[field][key]
    if raw != canonical:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R004",
            field=field,
            severity="warning",
            action="normalized",
            original_value=raw,
            new_value=canonical,
            message="Mapped a documented category alias to its canonical value.",
        )
    return canonical, None


def normalize_date(
    raw: str,
    source_row: int,
    participant_id: str,
    auditor: Auditor,
) -> tuple[str, str | None]:
    stripped = raw.strip()
    if contains_formula_token(raw):
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R009",
            field="visit_date",
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Spreadsheet formula or error token was not evaluated.",
        )
        return "", "R009: visit_date contains a spreadsheet token"
    if stripped.casefold() in MISSING_TOKENS:
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R003",
            field="visit_date",
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Required visit date is missing.",
        )
        return "", "R003: visit_date is required"

    if re.fullmatch(r"\d{5}", stripped):
        converted = date(1899, 12, 30) + timedelta(days=int(stripped))
        if date(2025, 1, 1) <= converted <= date(2027, 12, 31):
            normalized = converted.isoformat()
            auditor.add(
                source_row=str(source_row),
                participant_id=participant_id,
                rule_id="R011",
                field="visit_date",
                severity="warning",
                action="normalized",
                original_value=raw,
                new_value=normalized,
                message="Converted a bounded Excel serial date using the 1899-12-30 origin.",
            )
            return normalized, None

    try:
        normalized = date.fromisoformat(stripped).isoformat()
        return normalized, None
    except ValueError:
        pass

    try:
        normalized = datetime.strptime(stripped, "%Y/%m/%d").date().isoformat()
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R010",
            field="visit_date",
            severity="warning",
            action="normalized",
            original_value=raw,
            new_value=normalized,
            message="Normalized an unambiguous alternate date format.",
        )
        return normalized, None
    except ValueError:
        pass

    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", stripped):
        auditor.add(
            source_row=str(source_row),
            participant_id=participant_id,
            rule_id="R010",
            field="visit_date",
            severity="critical",
            action="quarantined",
            original_value=raw,
            new_value="",
            message="Slash date is ambiguous between day-first and month-first conventions.",
        )
        return "", "R010: visit_date is ambiguous"

    auditor.add(
        source_row=str(source_row),
        participant_id=participant_id,
        rule_id="R010",
        field="visit_date",
        severity="critical",
        action="quarantined",
        original_value=raw,
        new_value="",
        message="Visit date cannot be parsed using a supported representation.",
    )
    return "", "R010: visit_date is invalid"


def diagnose_and_repair(raw_rows: list[dict[str, str]]) -> Result:
    auditor = Auditor()
    grouped: dict[str, list[tuple[int, dict[str, str]]]] = defaultdict(list)
    preliminary_quarantine: list[dict[str, str]] = []

    for source_row, raw in enumerate(raw_rows, start=2):
        participant_id, identifier_error = normalize_identifier(
            raw["participant_id"],
            source_row,
            auditor,
        )
        if identifier_error:
            quarantined = {"source_row": str(source_row), **raw}
            quarantined["quarantine_reasons"] = identifier_error
            preliminary_quarantine.append(quarantined)
            auditor.add(
                source_row=str(source_row),
                participant_id=participant_id,
                rule_id="R003",
                field="participant_id",
                severity="critical",
                action="quarantined",
                original_value=raw["participant_id"],
                new_value="",
                message=identifier_error,
            )
            continue
        normalized_raw = dict(raw)
        normalized_raw["participant_id"] = participant_id
        grouped[participant_id].append((source_row, normalized_raw))

    candidates: list[tuple[int, dict[str, str]]] = []
    quarantined_rows = list(preliminary_quarantine)
    duplicate_rows_removed = 0
    conflicting_identifiers = 0

    for participant_id in sorted(grouped):
        entries = grouped[participant_id]
        unique_payloads = {
            tuple(row[field] for field in FIELDNAMES)
            for _, row in entries
        }
        if len(entries) > 1 and len(unique_payloads) > 1:
            conflicting_identifiers += 1
            source_rows = "|".join(str(source_row) for source_row, _ in entries)
            auditor.add(
                source_row=source_rows,
                participant_id=participant_id,
                rule_id="R002",
                field="participant_id",
                severity="critical",
                action="quarantined",
                original_value=f"{len(entries)} rows",
                new_value="",
                message="All rows were quarantined because duplicate values conflict.",
            )
            for source_row, row in entries:
                quarantined = {"source_row": str(source_row), **row}
                quarantined["quarantine_reasons"] = "R002: conflicting duplicate"
                quarantined_rows.append(quarantined)
            continue

        candidates.append(entries[0])
        for source_row, row in entries[1:]:
            duplicate_rows_removed += 1
            auditor.add(
                source_row=str(source_row),
                participant_id=participant_id,
                rule_id="R001",
                field="*",
                severity="warning",
                action="duplicate_removed",
                original_value="identical row",
                new_value="",
                message="Removed an exact duplicate and retained the earliest source row.",
            )

    clean_rows: list[dict[str, str]] = []
    for source_row, raw in sorted(candidates):
        participant_id = raw["participant_id"]
        clean = {"participant_id": participant_id}
        reasons: list[str] = []

        clean["visit_date"], error = normalize_date(
            raw["visit_date"],
            source_row,
            participant_id,
            auditor,
        )
        if error:
            reasons.append(error)

        for field in ("age_years", "systolic_bp", "diastolic_bp"):
            clean[field], error = normalize_integer(
                field,
                raw[field],
                source_row,
                participant_id,
                auditor,
            )
            if error:
                reasons.append(error)

        for field in (
            "sex_at_baseline",
            "region",
            "smoking_status",
            "has_diabetes",
            "followup_status",
        ):
            clean[field], error = normalize_category(
                field,
                raw[field],
                source_row,
                participant_id,
                auditor,
            )
            if error:
                reasons.append(error)

        if not reasons:
            systolic = int(clean["systolic_bp"])
            diastolic = int(clean["diastolic_bp"])
            if systolic <= diastolic:
                if (
                    RANGES["systolic_bp"][0] <= diastolic <= RANGES["systolic_bp"][1]
                    and RANGES["diastolic_bp"][0] <= systolic <= RANGES["diastolic_bp"][1]
                    and diastolic - systolic >= 10
                ):
                    original_pair = f"{systolic}|{diastolic}"
                    clean["systolic_bp"], clean["diastolic_bp"] = (
                        str(diastolic),
                        str(systolic),
                    )
                    auditor.add(
                        source_row=str(source_row),
                        participant_id=participant_id,
                        rule_id="R008",
                        field="systolic_bp|diastolic_bp",
                        severity="warning",
                        action="repaired",
                        original_value=original_pair,
                        new_value=f"{clean['systolic_bp']}|{clean['diastolic_bp']}",
                        message="Swapped a plausible transposed blood-pressure pair.",
                    )
                else:
                    reasons.append("R008: blood-pressure order is implausible")
                    auditor.add(
                        source_row=str(source_row),
                        participant_id=participant_id,
                        rule_id="R008",
                        field="systolic_bp|diastolic_bp",
                        severity="critical",
                        action="quarantined",
                        original_value=f"{systolic}|{diastolic}",
                        new_value="",
                        message="Blood-pressure order is implausible and cannot be safely repaired.",
                    )

        if reasons:
            quarantined = {"source_row": str(source_row), **raw}
            quarantined["quarantine_reasons"] = "; ".join(sorted(set(reasons)))
            quarantined_rows.append(quarantined)
        else:
            clean_rows.append({field: clean[field] for field in FIELDNAMES})

    rule_counts = Counter(event["rule_id"] for event in auditor.events)
    action_counts = Counter(event["action"] for event in auditor.events)
    severity_counts = Counter(event["severity"] for event in auditor.events)
    dirty_unique_ids = len(
        {row["participant_id"].strip() for row in raw_rows if row["participant_id"].strip()}
    )
    summary: dict[str, object] = {
        "dataset": "synthetic_health_registry",
        "synthetic_only": True,
        "input_rows": len(raw_rows),
        "input_unique_identifiers": dirty_unique_ids,
        "clean_rows": len(clean_rows),
        "quarantined_rows": len(quarantined_rows),
        "exact_duplicate_rows_removed": duplicate_rows_removed,
        "conflicting_identifiers_quarantined": conflicting_identifiers,
        "audit_events": len(auditor.events),
        "rules_triggered": dict(sorted(rule_counts.items())),
        "actions": dict(sorted(action_counts.items())),
        "severities": dict(sorted(severity_counts.items())),
        "clean_unique_identifiers": len({row["participant_id"] for row in clean_rows}),
        "clean_validation": {
            "unique_identifiers": len({row["participant_id"] for row in clean_rows})
            == len(clean_rows),
            "canonical_categories": all(
                row["sex_at_baseline"] in {"female", "male"}
                and row["region"] in {"NCR", "Luzon", "Visayas", "Mindanao", "unknown"}
                and row["smoking_status"] in {"never", "former", "current", "unknown"}
                and row["has_diabetes"] in {"0", "1"}
                and row["followup_status"]
                in {"completed", "pending", "lost_to_followup", "unknown"}
                for row in clean_rows
            ),
            "required_values_present": all(
                all(row[field] != "" for field in REQUIRED_FIELDS)
                for row in clean_rows
            ),
            "blood_pressure_ordered": all(
                int(row["systolic_bp"]) > int(row["diastolic_bp"])
                for row in clean_rows
            ),
        },
    }
    return Result(
        clean_rows=clean_rows,
        quarantined_rows=sorted(
            quarantined_rows,
            key=lambda row: int(row["source_row"].split("|")[0]),
        ),
        audit_rows=auditor.events,
        summary=summary,
    )


def build_report(summary: dict[str, object]) -> str:
    rules = summary["rules_triggered"]
    actions = summary["actions"]
    validation = summary["clean_validation"]
    return "\n".join(
        [
            "# Health-Data Workflow Doctor: before-and-after report",
            "",
            "> Educational synthetic-data demonstration. No patient, client, hospital, or study data were used.",
            "",
            "## Executive diagnosis",
            "",
            f"The input contained **{summary['input_rows']} rows** representing "
            f"**{summary['input_unique_identifiers']} normalized identifiers**. "
            f"The pipeline produced **{summary['clean_rows']} analysis-ready rows**, "
            f"quarantined **{summary['quarantined_rows']} source rows**, and removed "
            f"**{summary['exact_duplicate_rows_removed']} exact duplicate**.",
            "",
            "Automatic repairs were limited to transformations that were deterministic, "
            "documented, and reversible from the audit log. Ambiguous or conflicting "
            "records were quarantined rather than guessed.",
            "",
            "## Before and after",
            "",
            "| Measure | Before | After |",
            "|---|---:|---:|",
            f"| Source rows | {summary['input_rows']} | {summary['clean_rows']} analysis-ready |",
            f"| Unique normalized identifiers | {summary['input_unique_identifiers']} | {summary['clean_unique_identifiers']} |",
            f"| Exact duplicate rows | {summary['exact_duplicate_rows_removed']} detected | 0 |",
            f"| Conflicting identifiers | {summary['conflicting_identifiers_quarantined']} detected | 0 retained |",
            f"| Audit events | 0 | {summary['audit_events']} |",
            f"| Quarantined source rows | 0 | {summary['quarantined_rows']} |",
            "",
            "## Audit actions",
            "",
            "| Action | Events |",
            "|---|---:|",
            *[
                f"| {action.replace('_', ' ').title()} | {count} |"
                for action, count in sorted(actions.items())
            ],
            "",
            "## Rule-level findings",
            "",
            "| Rule | Events |",
            "|---|---:|",
            *[
                f"| {rule_id} | {count} |"
                for rule_id, count in sorted(rules.items())
            ],
            "",
            "## Clean-output validation",
            "",
            "| Check | Result |",
            "|---|---|",
            *[
                f"| {name.replace('_', ' ').title()} | {'PASS' if passed else 'FAIL'} |"
                for name, passed in validation.items()
            ],
            "",
            "## Interpretation boundary",
            "",
            "This pipeline demonstrates defensive data engineering, not clinical "
            "validation. The plausible ranges and aliases are teaching rules, not "
            "universal medical definitions. A real deployment requires a study-specific "
            "data-management plan, source-system owners, privacy review, and documented "
            "human decisions for quarantined records.",
            "",
        ]
    )


def write_outputs(result: Result) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CLEAN_PATH.write_text(
        render_csv(FIELDNAMES, result.clean_rows),
        encoding="utf-8",
        newline="",
    )
    QUARANTINE_PATH.write_text(
        render_csv(QUARANTINE_FIELDS, result.quarantined_rows),
        encoding="utf-8",
        newline="",
    )
    AUDIT_PATH.write_text(
        render_csv(AUDIT_FIELDS, result.audit_rows),
        encoding="utf-8",
        newline="",
    )
    RULES_PATH.write_text(
        render_csv(
            [
                "rule_id",
                "rule_name",
                "field",
                "severity",
                "diagnostic",
                "automatic_action",
                "rationale",
            ],
            RULES,
        ),
        encoding="utf-8",
        newline="",
    )
    SUMMARY_PATH.write_text(
        json.dumps(result.summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    REPORT_PATH.write_text(
        build_report(result.summary),
        encoding="utf-8",
        newline="",
    )


def main() -> None:
    if not RAW_PATH.exists() or not MANIFEST_PATH.exists():
        raise SystemExit(
            "Missing generated inputs. Run scripts/generate_workflow_doctor_data.py first."
        )
    raw_rows = read_rows(RAW_PATH)
    if not raw_rows or list(raw_rows[0]) != FIELDNAMES:
        raise SystemExit("Dirty input has an unexpected schema.")
    result = diagnose_and_repair(raw_rows)
    write_outputs(result)
    print(
        "Workflow Doctor complete: "
        f"{result.summary['input_rows']} input rows -> "
        f"{result.summary['clean_rows']} clean, "
        f"{result.summary['quarantined_rows']} quarantined."
    )
    print(f"Audit events: {result.summary['audit_events']}")
    if not all(result.summary["clean_validation"].values()):
        print("Clean-output validation: FAIL", file=sys.stderr)
        raise SystemExit(1)
    print("Clean-output validation: PASS")


if __name__ == "__main__":
    main()
