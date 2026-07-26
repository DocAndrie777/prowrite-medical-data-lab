#!/usr/bin/env python3
"""Check that local links and embedded assets resolve in a rendered Quarto site."""

from __future__ import annotations

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.references: list[tuple[str, str]] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        attribute = "href" if tag in {"a", "link"} else "src" if tag in {
            "img",
            "script",
        } else None
        if attribute is None:
            return
        for name, value in attrs:
            if name == attribute and value:
                self.references.append((tag, value))


def local_target(site_root: Path, page: Path, reference: str) -> Path | None:
    parsed = urlsplit(reference)
    if parsed.scheme or parsed.netloc or reference.startswith(("#", "mailto:")):
        return None

    path_text = unquote(parsed.path)
    if not path_text:
        return None
    if path_text.startswith("/"):
        target = site_root / path_text.lstrip("/")
    else:
        target = page.parent / path_text

    if path_text.endswith("/"):
        target = target / "index.html"
    elif target.is_dir():
        target = target / "index.html"
    return target.resolve()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "site",
        nargs="?",
        default="_review-site",
        help="Rendered site directory to check.",
    )
    args = parser.parse_args()

    site_root = Path(args.site).resolve()
    if not site_root.is_dir():
        raise SystemExit(f"Rendered site directory not found: {site_root}")

    failures: list[str] = []
    html_files = sorted(site_root.glob("**/*.html"))
    for page in html_files:
        collector = LinkCollector()
        collector.feed(page.read_text(encoding="utf-8"))
        for tag, reference in collector.references:
            target = local_target(site_root, page, reference)
            if target is not None and not target.exists():
                failures.append(
                    f"{page.relative_to(site_root)}: <{tag}> {reference}"
                )

    if failures:
        print("Rendered-site link check: FAIL", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        raise SystemExit(1)

    print(f"HTML pages checked: {len(html_files)}")
    print("Rendered-site link check: PASS")


if __name__ == "__main__":
    main()
