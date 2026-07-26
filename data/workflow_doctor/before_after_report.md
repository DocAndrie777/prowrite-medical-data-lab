# Health-Data Workflow Doctor: before-and-after report

> Educational synthetic-data demonstration. No patient, client, hospital, or study data were used.

## Executive diagnosis

The input contained **123 rows** representing **120 normalized identifiers**. The pipeline produced **112 analysis-ready rows**, quarantined **10 source rows**, and removed **1 exact duplicate**.

Automatic repairs were limited to transformations that were deterministic, documented, and reversible from the audit log. Ambiguous or conflicting records were quarantined rather than guessed.

## Before and after

| Measure | Before | After |
|---|---:|---:|
| Source rows | 123 | 112 analysis-ready |
| Unique normalized identifiers | 120 | 112 |
| Exact duplicate rows | 1 detected | 0 |
| Conflicting identifiers | 2 detected | 0 retained |
| Audit events | 0 | 23 |
| Quarantined source rows | 0 | 10 |

## Audit actions

| Action | Events |
|---|---:|
| Duplicate Removed | 1 |
| Normalized | 13 |
| Quarantined | 8 |
| Repaired | 1 |

## Rule-level findings

| Rule | Events |
|---|---:|
| R001 | 1 |
| R002 | 2 |
| R003 | 1 |
| R004 | 6 |
| R005 | 2 |
| R006 | 3 |
| R007 | 2 |
| R008 | 1 |
| R009 | 1 |
| R010 | 2 |
| R011 | 1 |
| R012 | 1 |

## Clean-output validation

| Check | Result |
|---|---|
| Unique Identifiers | PASS |
| Canonical Categories | PASS |
| Required Values Present | PASS |
| Blood Pressure Ordered | PASS |

## Interpretation boundary

This pipeline demonstrates defensive data engineering, not clinical validation. The plausible ranges and aliases are teaching rules, not universal medical definitions. A real deployment requires a study-specific data-management plan, source-system owners, privacy review, and documented human decisions for quarantined records.
