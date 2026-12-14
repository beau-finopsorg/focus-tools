#!/usr/bin/env python3
"""Checks shared by the FOCUS community site repos. Standard library only.

Usage:
    python3 check_site.py links SITE_ROOT [--skip PREFIX ...]
        Every relative href and src in SITE_ROOT's HTML pages must resolve to a
        file (a directory counts when it has index.html). Targets under a
        --skip prefix (site-root relative) belong to another repo on the same
        origin and are not checked. Root-relative links (/...) are checked only
        when SITE_ROOT is the origin root, that is, when --skip is given; in a
        project site they point into another repo. External links are left to
        the weekly lychee run.

    python3 check_site.py shared LOCAL=URL [LOCAL=URL ...]
        Each LOCAL file must match the file at URL byte for byte. Use it for
        files copied from another repo, such as bf.css or agent-toggle.js.
        raw.githubusercontent.com URLs are read through the GitHub API, which
        is not CDN-cached, so a change is visible as soon as it merges; set
        GITHUB_TOKEN to avoid the anonymous rate limit.

Source: beau-finopsorg.github.io/scripts/check_site.py. Each site repo keeps a
copy in .github/scripts/, and its "shared" check keeps that copy current.
"""
from __future__ import annotations

import html
import os
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import unquote
from urllib.request import Request, urlopen

ATTR_RE = re.compile(r"""\s(?:href|src)\s*=\s*(["'])(.*?)\1""", re.I | re.S)
# Script and style bodies hold strings that only look like links.
SKIP_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>|<!--.*?-->", re.I | re.S)
SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def check_links(root: Path, skip: tuple[str, ...] = ()) -> int:
    problems = []
    pages = sorted(root.rglob("*.html"))
    for page in pages:
        if any(part.startswith(".") for part in page.relative_to(root).parts):
            continue
        text = SKIP_RE.sub("", page.read_text(encoding="utf-8", errors="replace"))
        for m in ATTR_RE.finditer(text):
            raw = html.unescape(m.group(2)).strip()
            if not raw or raw.startswith(("#", "?", "//")) or SCHEME_RE.match(raw):
                continue
            path = unquote(raw.split("#", 1)[0].split("?", 1)[0])
            if not path:
                continue
            if path.startswith("/"):
                if not skip:
                    continue
                target = root / path.lstrip("/")
            else:
                target = page.parent / path
            target = Path(posixpath.normpath(str(target)))
            rel = posixpath.relpath(str(target), str(root.resolve()) if target.is_absolute() else str(root))
            if skip and (rel + "/").startswith(skip):
                continue
            if target.is_dir():
                target = target / "index.html"
            if not target.exists():
                problems.append(f"{page.relative_to(root)}: {raw}")
    for p in problems:
        print(f"::error::broken link {p}")
    print(f"{len(pages)} pages checked, {len(problems)} broken internal link(s).")
    return 1 if problems else 0


RAW_RE = re.compile(r"^https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$")


def fetch(url: str) -> bytes:
    headers = {"User-Agent": "check_site.py"}
    m = RAW_RE.match(url)
    if m:
        owner, repo, ref, path = m.groups()
        url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={ref}"
        headers["Accept"] = "application/vnd.github.raw"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return urlopen(Request(url, headers=headers), timeout=30).read()


def check_shared(pairs: list[str]) -> int:
    failed = 0
    for pair in pairs:
        local, url = pair.split("=", 1)
        want = fetch(url)
        have = Path(local).read_bytes()
        if have != want:
            print(f"::error file={local}::{local} differs from {url}. Copy the current file from its source repo.")
            failed += 1
        else:
            print(f"ok  {local}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "links":
        skip = tuple(a.strip("/") + "/" for a in argv[3:]) if argv[2:3] == ["--skip"] else ()
        return check_links(Path(argv[1]), skip)
    if len(argv) >= 2 and argv[0] == "shared":
        return check_shared(argv[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
