#!/usr/bin/env python3
"""
build-pdfs.py: print the schema map PDFs from FOCUS_Schema_Maps.html.

    FOCUS_<version>_Schema_Map.pdf   one page per version, sized to that sheet
    FOCUS_Schema_Maps.pdf            every version in one file

Each PDF is the interactive map opened with #pdf=<sheet id> (or #pdf=all) and
printed by headless Google Chrome. In that mode the map applies its own print
rules, hides the other sheets, and sizes each page to its sheet, so the PDFs
always match the HTML. Run it after changing the map.

Usage:
    python3 schema-maps/build-pdfs.py            # build every PDF
    python3 schema-maps/build-pdfs.py 1.5 all    # build only these

Needs Google Chrome (override with CHROME_BIN=/path/to/chrome) and network
access for the IBM Plex fonts. No third-party Python packages.
"""

from __future__ import annotations
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = HERE / "FOCUS_Schema_Maps.html"
CHROME = [
    os.environ.get("CHROME_BIN", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
]


def chrome() -> str:
    for c in CHROME:
        if c and (Path(c).exists() or subprocess.run(["which", c], capture_output=True).returncode == 0):
            return c
    sys.exit("Google Chrome not found; set CHROME_BIN.")


def build(bin: str, sheet: str, out: Path) -> None:
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [bin, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
             "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
             "--virtual-time-budget=20000", f"--print-to-pdf={out}", f"{MAP.as_uri()}#pdf={sheet}"],
            check=True, capture_output=True,
        )
    print(f"{out.name}: {out.stat().st_size // 1024} KB")


def main() -> None:
    versions = re.findall(r'<div class="page[^"]*" id="v([\d.]+)"', MAP.read_text())
    want = sys.argv[1:] or versions + ["all"]
    bin = chrome()
    for w in want:
        if w == "all":
            build(bin, "all", HERE / "FOCUS_Schema_Maps.pdf")
        elif w in versions:
            build(bin, "v" + w, HERE / f"FOCUS_{w}_Schema_Map.pdf")
        else:
            sys.exit(f"Unknown version {w}; the map has {', '.join(versions)}.")


if __name__ == "__main__":
    main()
