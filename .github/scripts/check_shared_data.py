#!/usr/bin/env python3
"""Checks that the labs share one dataset. Standard library only.

Usage:
    python3 check_shared_data.py [SITE_ROOT]

Every lab page that has a "// DATA-BEGIN" ... "// DATA-END" block must carry
the same block byte for byte, and every page that defines buildFabrikam()
must define it identically. Edit the block in one lab, then copy it to the
others.
"""
from __future__ import annotations

import sys
from pathlib import Path

BEGIN, END = "\n// DATA-BEGIN\n", "\n// DATA-END\n"
FAB = "\nfunction buildFabrikam(){"


def data_block(text: str) -> str | None:
    a = text.find(BEGIN)
    if a < 0:
        return None
    b = text.find(END, a)
    return text[a:b + len(END)] if b >= 0 else ""


def fab_block(text: str) -> str | None:
    a = text.find(FAB)
    if a < 0:
        return None
    b = text.find("\n}\n", a + 1)
    return text[a:b + 3] if b >= 0 else ""


def compare(name: str, found: dict[Path, str], root: Path) -> int:
    if not found:
        print(f"::error::no page has a {name}")
        return 1
    groups: dict[str, list[Path]] = {}
    for page, block in found.items():
        groups.setdefault(block, []).append(page)
    if any(block == "" for block in groups):
        for page in groups.get("", []):
            print(f"::error file={page.relative_to(root)}::{name} has no end marker")
        return 1
    if len(groups) == 1:
        print(f"ok  {name} identical in {len(found)} page(s)")
        return 0
    # The largest group is taken as the reference; every other page is reported.
    ref = max(groups.values(), key=len)
    for pages in groups.values():
        if pages is ref:
            continue
        for page in pages:
            print(f"::error file={page.relative_to(root)}::{name} differs from "
                  f"{ref[0].relative_to(root)}. Copy the block so every lab matches.")
    return 1


def main(argv: list[str]) -> int:
    root = Path(argv[0] if argv else ".")
    data: dict[Path, str] = {}
    fab: dict[Path, str] = {}
    for page in sorted(root.rglob("*.html")):
        if any(part.startswith(".") for part in page.relative_to(root).parts):
            continue
        text = page.read_text(encoding="utf-8")
        d, f = data_block(text), fab_block(text)
        if d is not None:
            data[page] = d
        if f is not None:
            fab[page] = f
    return compare("DATA block", data, root) | compare("buildFabrikam", fab, root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
