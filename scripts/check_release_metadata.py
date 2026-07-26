#!/usr/bin/env python3
"""Prevent public notebook release without required human-review metadata."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POSTS = ROOT / "posts"
APPROVED_CREDIT = "Reviewed and approved by Andrie Udal, PhD, MSHDS"
APPROVED_ROLE = (
    "Healthcare Data Science Lead, ProWrite Medical Research Support"
)
PROHIBITED_CREDENTIALS = ("Dr. Andrie Udal", "PhD Medicine")


def front_matter(text: str) -> str:
    match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
    if not match:
        raise AssertionError("Missing YAML front matter.")
    return match.group(1)


def yaml_value(block: str, key: str) -> str | None:
    match = re.search(rf"(?m)^{re.escape(key)}:\s*(.*?)\s*$", block)
    return match.group(1).strip("\"'") if match else None


def main() -> None:
    failures: list[str] = []
    posts = sorted(POSTS.glob("**/*.qmd"))
    if not posts:
        failures.append("No notebook source files found.")

    for path in posts:
        relative = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")
        try:
            metadata = front_matter(text)
        except AssertionError as exc:
            failures.append(f"{relative}: {exc}")
            continue

        draft = yaml_value(metadata, "draft")
        if draft not in {"true", "false"}:
            failures.append(f"{relative}: draft must be explicitly true or false.")

        for phrase in PROHIBITED_CREDENTIALS:
            if phrase in text:
                failures.append(f"{relative}: prohibited credential form '{phrase}'.")

        required_draft_text = (
            "Human review pending",
            "Material automation assisted this draft",
        )
        if draft == "true":
            for phrase in required_draft_text:
                if phrase not in text:
                    failures.append(
                        f"{relative}: draft is missing required notice '{phrase}'."
                    )
            if APPROVED_CREDIT in text:
                failures.append(
                    f"{relative}: a draft must not assert completed approval."
                )

        if draft == "false":
            required_release_text = (
                APPROVED_CREDIT,
                APPROVED_ROLE,
                "reviewed-date:",
                "Generative AI was used to support",
                "The reviewer independently verified",
                "No patient or client data were used.",
            )
            for phrase in required_release_text:
                if phrase not in text:
                    failures.append(
                        f"{relative}: release is missing required text '{phrase}'."
                    )
            reviewed_date = yaml_value(metadata, "reviewed-date")
            if not reviewed_date or reviewed_date in {"null", '""', "''"}:
                failures.append(f"{relative}: reviewed-date is empty.")

    if failures:
        print("Release metadata check: FAIL", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        raise SystemExit(1)

    print(f"Notebook files checked: {len(posts)}")
    print("Release metadata check: PASS")


if __name__ == "__main__":
    main()
