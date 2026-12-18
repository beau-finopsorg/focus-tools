#!/usr/bin/env python3
"""Build upgrade-planner/data/planner.js from the FOCUS specification source.

The specification repository (FinOps-Open-Cost-and-Usage-Spec/FOCUS_Spec) is the source of truth.
For each release tag from v1.0 to v1.5 this script follows the !INCLUDE tree from
specification/spec.mdpp, reads every column, dataset presence rule, and supported feature that
the release actually includes, and classifies each change between consecutive releases as
identical, editorial, normative, new, removed, or deprecated. The use case snapshot in
data/use-cases.json (taken from the FOCUS site's use case library) is grouped into one history
per use case. The method and its limits are described in README.md.

Usage:
    python3 upgrade-planner/build-data.py                  # rewrite data/planner.js
    python3 upgrade-planner/build-data.py --check          # exit 1 if data/planner.js is stale
    python3 upgrade-planner/build-data.py --spec PATH      # FOCUS_Spec clone (or FOCUS_SPEC_REPO)
    python3 upgrade-planner/build-data.py --review         # also print the uncertain cases

The spec clone is read with `git show TAG:path` only; nothing is checked out. --check exits 0
with a note when no clone is available (CI runners do not have one). Standard library only.
"""
from __future__ import annotations

import difflib
import html
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "upgrade-planner"
OUT = HERE / "data" / "planner.js"
USE_CASES = HERE / "data" / "use-cases.json"
HISTORY = ROOT / "column-history" / "data" / "columns.js"

VERSIONS = ["1.0", "1.1", "1.2", "1.3", "1.4", "1.5"]
DATASETS = {  # spec folder -> (slug, display name); before 1.3 every column is Cost and Usage
    "cost_and_usage": ("cost-and-usage", "Cost and Usage"),
    "contract_commitment": ("contract-commitment", "Contract Commitment"),
    "billing_period": ("billing-period", "Billing Period"),
    "invoice_detail": ("invoice-detail", "Invoice Detail"),
    "sku_price": ("sku-price", "SKU Price"),
}
# Column IDs referenced under an older name. Applied to requirement text and feature column
# lists so that a reference that only follows a rename does not count as a change.
RENAMES = [(r"(?<![A-Za-z])ProviderName\b", "ServiceProviderName"),
           (r"(?<![A-Za-z])InvoiceIssuer\b(?!Name)", "InvoiceIssuerName")]
FEATURE_RENAMES = {"Provider": "ServiceProviderName", "ProviderName": "ServiceProviderName",
                   "InvoiceIssuer": "InvoiceIssuerName"}
# Words whose addition, removal, or substitution alone does not change what a requirement asks.
GLUE = {"the", "a", "an", "is", "are", "be", "of", "in", "to", "its", "this", "column", "columns",
        "requirements", "requirement", "following", "adhere", "adheres", "defined", "as", "follows",
        "e", "g", "eg", "i", "ie", "col", "must"}
KW_RE = re.compile(r"\b(MUST NOT|MUST|SHALL NOT|SHALL|SHOULD NOT|SHOULD|MAY|REQUIRED|RECOMMENDED|OPTIONAL|NOT RECOMMENDED)\b")
KW_MAP = {"REQUIRED": "MUST", "SHALL": "MUST", "SHALL NOT": "MUST NOT", "RECOMMENDED": "SHOULD",
          "NOT RECOMMENDED": "SHOULD NOT", "OPTIONAL": "MAY"}
SPLIT_RE = re.compile(r"(?:,\s*and|,|;|\s+and)\s+(?=(?:MUST|SHOULD|MAY|is RECOMMENDED|is REQUIRED|is OPTIONAL)\b)")
IGNORED_CONSTRAINTS = {"dataset", "operating model conditions"}
CONTRACT_KEYS = ("column type", "data type", "feature level", "allows nulls", "value format")
CHANGELOG_12 = ("Normative requirements guidelines have been applied to all columns. While the formatting has "
                "changed significantly, the vast majority of such changes are not material unless specifically "
                "called out in the below list.")
REASON_12 = ("1.2 restructured all columns into requirement lists; the 1.2 changelog says these changes are "
             "not material unless listed")
# Manual decisions after human review: {"<ds>/<ColumnId>@<to version>": {"c": class, "why": text}}.
def _o(c: str, why: str) -> dict:
    return {"c": c, "why": why}


OVERRIDES: dict[str, dict] = {
    "cost-and-usage/BillingAccountId@1.2": _o("normative", "'globally unique' became 'unique within a provider', a weaker guarantee"),
    "cost-and-usage/ContractedUnitPrice@1.1": _o("editorial", "presence wording only: 'billing data' and 'concept' became 'FOCUS dataset' and 'concepts'"),
    "cost-and-usage/ChargeClass@1.1": _o("editorial", "not in the 1.1 changelog; 'charges invoiced in a previous billing period' restated as 'a previously invoiced billing period'"),
    "cost-and-usage/CommitmentDiscountStatus@1.1": _o("editorial", "drops a 1.0 sentence that wrongly named CommitmentDiscountCategory; values unchanged"),
    "cost-and-usage/AvailabilityZone@1.3": _o("normative", "presence now depends on the host provider, not the provider"),
    "cost-and-usage/RegionId@1.3": _o("normative", "presence now depends on the host provider, not the provider"),
    "cost-and-usage/RegionName@1.3": _o("normative", "presence now depends on the host provider, not the provider"),
    "cost-and-usage/BillingAccountType@1.3": _o("normative", "presence now depends on the invoice issuer, not the provider"),
    "cost-and-usage/Tags@1.3": _o("normative", "tag duties move from the provider to the data generator"),
    "cost-and-usage/InvoiceIssuerName@1.3": _o("editorial", "changelog: display name changed; 'the column ID and definition remains the same'"),
    "cost-and-usage/AllocatedResourceId@1.4": _o("normative", "presence now depends on the data generator, not the service provider"),
    "cost-and-usage/AllocatedResourceName@1.4": _o("normative", "presence now depends on the data generator, not the service provider"),
    "cost-and-usage/AllocatedTags@1.4": _o("normative", "data generator tag requirements removed and rewritten"),
    "cost-and-usage/ChargeClass@1.4": _o("normative", "corrections now keyed to a previously closed, not invoiced, billing period"),
    "cost-and-usage/ContractedCost@1.4": _o("editorial", "'match' and 'be equal to' are the same requirement"),
    "cost-and-usage/ListCost@1.4": _o("editorial", "'match' and 'be equal to' are the same requirement"),
    "cost-and-usage/HostProviderName@1.4": _o("editorial", "'equal' became 'match'"),
    "cost-and-usage/SkuId@1.4": _o("editorial", "'equal' became 'match'"),
    "cost-and-usage/SkuPriceId@1.4": _o("normative", "'support the lookup' became 'be a valid reference to' ListUnitPrice and ContractedUnitPrice"),
    "cost-and-usage/ServiceCategory@1.5": _o("editorial", "changelog: descriptions made technology-agnostic; 'Values are unchanged'"),
}


# ----------------------------------------------------------------------------- spec access
class Spec:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.cache: dict[tuple[str, str], str | None] = {}

    def show(self, tag: str, path: str) -> str | None:
        key = (tag, path)
        if key not in self.cache:
            r = subprocess.run(["git", "-C", str(self.path), "show", f"{tag}:{path}"],
                               capture_output=True, text=True)
            self.cache[key] = r.stdout if r.returncode == 0 else None
        return self.cache[key]

    def sha(self, tag: str) -> str:
        r = subprocess.run(["git", "-C", str(self.path), "rev-parse", f"{tag}^{{commit}}"],
                           capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def includes(self, tag: str) -> list[str]:
        """Every file reachable from specification/spec.mdpp through !INCLUDE, in order."""
        out: list[str] = []

        def walk(path: str) -> None:
            text = self.show(tag, path)
            if text is None or path in out:
                return
            out.append(path)
            base = path.rsplit("/", 1)[0]
            for m in re.finditer(r'^!INCLUDE\s+"([^"]+)"', text, re.M):
                walk(os.path.normpath(f"{base}/{m.group(1)}"))
        walk("specification/spec.mdpp")
        return out


def find_spec(argv: list[str]) -> Path | None:
    cands = []
    if "--spec" in argv:
        i = argv.index("--spec")
        if i + 1 < len(argv):
            cands.append(Path(argv[i + 1]).expanduser())
    if os.environ.get("FOCUS_SPEC_REPO"):
        cands.append(Path(os.environ["FOCUS_SPEC_REPO"]).expanduser())
    if not cands:  # explicit paths are not second-guessed; otherwise look beside the repo
        cands += [ROOT.parent / "FOCUS_Spec", ROOT.parent.parent / "FOCUS_Spec"]
    for c in cands:
        if (c / ".git").exists() and subprocess.run(["git", "-C", str(c), "rev-parse", "v1.0"],
                                                    capture_output=True).returncode == 0:
            return c.resolve()
    return None


# ----------------------------------------------------------------------------- markdown helpers
def strip_md(s: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\[[^\]]*\]", r"\1", s)
    s = s.replace("\\<", "<").replace("\\>", ">").replace("\\_", "_")
    s = re.sub(r"[*`]", "", s)
    s = re.sub(r"(?<![A-Za-z0-9])_([^_]+)_(?![A-Za-z0-9])", r"\1", s)
    s = re.sub(r"<!--.*?-->", "", s)
    return " ".join(s.split())


def sections(text: str, level: int = 2) -> tuple[str, list[tuple[str, str]]]:
    """Split markdown into the text before the first heading of `level` and (heading, body) pairs."""
    marker = "#" * level + " "
    head, out, cur, buf = [], [], None, []
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        if not in_code and line.startswith(marker):
            if cur is None:
                head = buf
            else:
                out.append((cur, "\n".join(buf)))
            cur, buf = line[len(marker):].strip(), []
        else:
            buf.append(line)
    if cur is None:
        head = buf
    else:
        out.append((cur, "\n".join(buf)))
    return "\n".join(head), out


def tables(text: str) -> list[tuple[str, list[str], list[list[str]]]]:
    """Markdown tables with the nearest preceding non-blank text line as context."""
    out, lines, i, ctx = [], text.splitlines(), 0, ""
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            header = cells(ln)
            rows, i = [], i + 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            out.append((ctx, header, rows))
            continue
        if ln:
            ctx = ln
        i += 1
    return out


def norm_ws(s: str) -> str:
    return " ".join(strip_md(s).split()).lower()


def words(s: str) -> list[str]:
    return re.sub(r"[^a-z0-9<>]+", " ", s.lower()).split()


def kws(s: str) -> list[str]:
    return [KW_MAP.get(k, k) for k in KW_RE.findall(s)]


def short(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# ----------------------------------------------------------------------------- requirements
def requirement_atoms(block: str) -> list[str]:
    """Requirement clauses from prose and bullets. Each clause carries one RFC 2119 keyword run."""
    items: list[str] = []
    para: list[str] = []

    def flush_para():
        if para:
            text = " ".join(para)
            text = text.replace("e.g.", "e_g_").replace("i.e.", "i_e_")
            for sent in re.split(r"(?<=[.;])\s+(?=[A-Z\[])", text):
                items.append(sent.replace("e_g_", "e.g.").replace("i_e_", "i.e."))
            para.clear()

    in_code = False
    for line in block.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or line.strip().startswith("|") or line.startswith("#"):
            flush_para()
            continue
        m = re.match(r"^(\s*)[*-]\s+(.*)$", line)
        if m:
            flush_para()
            items.append(m.group(2))
        elif not line.strip():
            flush_para()
        elif items and not para and line.startswith("  "):
            items[-1] += " " + line.strip()
        else:
            para.append(line.strip())
    flush_para()
    atoms: list[str] = []
    for it in items:
        it = " ".join(it.split())
        if not KW_RE.search(it) or it.rstrip().endswith(":"):
            continue
        for a in SPLIT_RE.split(it):
            a = a.strip(" ,;")
            if not a:
                continue
            parts = re.split(r",?\s+and\s+(?=be\b)", a)
            k = KW_RE.findall(parts[0])
            atoms.append(parts[0])
            atoms += [(k[-1] + " " + x) if k else x for x in parts[1:]]
    return atoms


def norm_req(atom: str, col: dict) -> str:
    s = strip_md(atom)
    for pat, rep in RENAMES:
        s = re.sub(pat, rep, s)
    names = sorted({col["id"], col["name"], col.get("title", "")} - {""}, key=len, reverse=True)
    for n in names:
        s = re.sub(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", "COL", s)
    s = re.sub(r"\b(?:The|the|This|this) COL column\b|\b(?:This|this) column\b|\bCOL column\b", "COL", s)
    s = s.lower()
    for a, b in ((r"\bbilling data\b", "focus dataset"), (r"\bcost data\b", "focus dataset"), (r"\bis of type\b", "must be of type"),
                 (r"\bmay contain null values\b", "may be null"), (r"\bis recommended to\b", "should"),
                 (r"\bis required to\b", "must"), (r"\bnot recommended\b", "should not"),
                 (r"\badheres to\b", "must adhere to"), (r"\be\.g\.,?", "e.g."), (r"\bi\.e\.,?", "i.e.")):
        s = re.sub(a, b, s)
    s = " ".join(terms(words(s)))
    if not s.startswith("col ") and re.match(r"(must|should|may)\b", s):
        s = "col " + s
    return s


def terms(ws: list[str]) -> list[str]:
    """Glossary renames that do not change meaning: 1.1 'commitment-based discount' became
    'commitment discount'; 1.3 renamed the generic 'provider' to 'service provider' when it split
    out host provider and invoice issuer (those two substitutions are not normalized)."""
    out: list[str] = []
    i = 0
    while i < len(ws):
        w = ws[i]
        if w == "commitment" and ws[i + 1:i + 2] == ["based"] and ws[i + 2:i + 3] in (["discount"], ["discounts"]):
            out += ["commitment", ws[i + 2]]
            i += 3
            continue
        if w in ("provider", "providers") and (not out or out[-1] not in ("service", "host")):
            out += ["service", w]
        else:
            out.append(w)
        i += 1
    return out


def is_presence(atom: str) -> bool:
    return bool(re.search(r"\bbe present\b|\bto be present\b", atom))


def presence_key(atom: str) -> tuple[str, str]:
    """(keyword, condition) for a presence clause, in either 1.0-1.3 or 1.4+ wording."""
    s = strip_md(atom)
    for pat, rep in RENAMES:
        s = re.sub(pat, rep, s)
    k = kws(s)
    kw = k[0] if k else "?"
    m = re.search(r"present(?:\s+in\s+(?:an?\s+|the\s+)?.*?(?:dataset|billing data|cost data))?|\binclude\s+\w+", s, re.I)
    cond = s[m.end():] if m else s
    cond = re.sub(r"\.$", "", cond.strip())
    cond = re.sub(r"^(?:in a [a-z ]*?focus dataset)\s*", "", cond, flags=re.I)
    return kw, " ".join(terms(words(cond)))


# ----------------------------------------------------------------------------- columns
def parse_column(text: str, path: str, ds_folder: str) -> dict:
    title = (re.search(r"^# (.+)$", text, re.M) or [None, ""])[1].strip()
    head, secs = sections(text)
    sd = {h.lower(): b for h, b in secs}
    get = lambda *names: next((sd[n] for n in names if n in sd), "")
    cid = get("column id").strip().splitlines()[0].strip() if get("column id").strip() else ""
    name = strip_md(get("display name").strip().splitlines()[0]) if get("display name").strip() else ""
    req_block = head + "\n" + get("requirements")
    atoms = requirement_atoms(req_block)
    # Constraints table, then value tables (allowed values, FOCUS-defined properties, expected formats)
    # from the normative parts of the file. Example and guidance tables are left out.
    cons: dict[str, str] = {}
    allowed: dict[str, str] = {}
    normative = [head] + [body for h, body in secs if re.search(
        r"requirement|allowed value|content constraint|defined propert|expected format", h, re.I)]
    for block in normative:
        for ctx, header, rows in tables(block):
            if header and header[0].strip().lower() == "constraint":
                for r in rows:
                    if len(r) < 2:
                        continue
                    k = strip_md(r[0])
                    if k[:1] in "├└│":
                        sub = k.lstrip("├└│─ ").upper()
                        cons["operating model conditions"] = (cons.get("operating model conditions", "") + f" {sub}: " + strip_md(r[1])).strip()
                    else:
                        cons[k.lower()] = strip_md(r[1])
                continue
            # Key on the value itself (or category and subcategory); other cells are its description,
            # so a new descriptive table column does not look like every value being replaced.
            key_idx = [0, 1] if len(header) > 1 and "subcategory" in header[1].lower() else [0]
            desc_idx = [i for i in range(len(header)) if i not in key_idx]
            for r in rows:
                if len(r) >= len(header):
                    allowed[" / ".join(strip_md(r[i]) for i in key_idx)] = " ".join(strip_md(r[i]) for i in desc_idx)
    prose_head = "\n".join(l for l in head.splitlines() if not l.startswith("# "))
    text_parts = [prose_head] + [b for h, b in secs if h.lower() not in
                                 {"column id", "display name", "content constraints", "requirements",
                                  "introduced (version)", "version introduced", "deprecated (version)"}
                                 and "allowed value" not in h.lower()]
    dep = get("deprecated (version)").strip()
    return {
        "id": cid, "name": name, "title": re.sub(r"\s*-\s*DEPRECATED\s*$", "", title, flags=re.I),
        "ds": ds_folder, "path": path, "atoms": atoms, "cons": cons, "allowed": allowed,
        "text": "\n".join(text_parts),
        "desc": strip_md(get("description")),
        "deprecated": bool(dep) or "DEPRECATED" in title.upper(), "depnote": strip_md(dep),
        "introduced": strip_md(get("introduced (version)", "version introduced")),
    }


def dataset_presence(text: str, ds_folder: str) -> dict[str, list[str]]:
    """1.4+: presence rules live in each dataset's dataset.md as '<Dataset> MUST include <Column>'."""
    out: dict[str, list[str]] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*[*-]\s+(.*)$", line)
        if not m:
            continue
        s = strip_md(m.group(1))
        mm = re.search(r"\b(?:MUST|SHOULD|MAY)(?: NOT)? include (\w+)", s)
        if mm and not s.rstrip().endswith(":"):
            out.setdefault(mm.group(1), []).append(s)
    return out


def load_columns(spec: Spec, tag: str) -> list[dict]:
    files = spec.includes(tag)
    cols = []
    presence: dict[str, dict[str, list[str]]] = {}
    for f in files:
        m = re.match(r"specification/datasets/(\w+)/dataset\.md$", f)
        if m:
            presence[m.group(1)] = dataset_presence(spec.show(tag, f) or "", m.group(1))
    for f in files:
        m = re.match(r"specification/(?:columns|datasets/(\w+)/columns)/(\w+)\.md$", f)
        if not m:
            continue
        ds = m.group(1) or "cost_and_usage"
        c = parse_column(spec.show(tag, f), f, ds)
        pres = [a for a in c["atoms"] if is_presence(a)]
        c["atoms"] = [a for a in c["atoms"] if not is_presence(a)]
        c["presence"] = pres + presence.get(ds, {}).get(c["id"], [])
        c["omc"] = c["cons"].get("operating model conditions", "")
        cols.append(c)
    return cols


def constraint_value(v: str) -> str:
    """Compact form: 'Key-Value Format' and 'KeyValueFormat' compare equal."""
    v = strip_md(v).replace("\\", "")
    return "".join(words(v))


def word_change(a: str, b: str) -> tuple[float, set[str]]:
    wa, wb = a.split(), b.split()
    sm = difflib.SequenceMatcher(a=wa, b=wb, autojunk=False)
    changed = set()
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op != "equal":
            changed |= set(wa[i1:i2]) | set(wb[j1:j2])
    return sm.ratio(), changed


RESTATE = [
    (r"^col (?:must|should) be of type (\w+)$", "data type"),
    (r"^col must conform to (.+?)(?: requirements)?$", "value format"),
    (r"^col must not be null$", "allows nulls"),
    (r"^col must be a valid decimal value$", "number range"),
    (r"^col must be one of the allowed values$", "value format"),
]


def is_restatement(key: str, ca: dict, cb: dict) -> bool:
    for pat, field in RESTATE:
        m = re.match(pat, key)
        if not m:
            continue
        if constraint_value(ca.get(field, "")) != constraint_value(cb.get(field, "")):
            return False
        val = constraint_value(cb.get(field, "")).replace(" ", "")
        if field == "data type":
            return m.group(1).replace(" ", "") == val
        if field == "value format" and m.groups():
            return m.group(1).replace(" ", "") in val or val in m.group(1).replace(" ", "")
        if field == "allows nulls":
            return val == "false"
        return True
    return False


def compare_columns(a: dict, b: dict, step: str, log: dict) -> dict:
    """Classify one column between consecutive releases a -> b."""
    reasons: list[str] = []   # normative
    notes: list[str] = []     # editorial
    unsure: list[str] = []
    # Constraints.
    keys = (set(a["cons"]) | set(b["cons"])) - IGNORED_CONSTRAINTS
    for k in sorted(keys):
        va, vb = a["cons"].get(k), b["cons"].get(k)
        if va is None:
            reasons.append(f"constraint added: {k} = {vb}")
        elif vb is None:
            reasons.append(f"constraint removed: {k} (was {va})")
        elif constraint_value(va) != constraint_value(vb):
            reasons.append(f"{k} {va} -> {vb}")
    # Data contract: constraints and listed values only, no judgment involved.
    contract = [r for r in reasons if r.split(" ")[0] in ("constraint",) and any(
        r.split(": ", 1)[-1].startswith(k) or f" {k} " in r for k in CONTRACT_KEYS)
                or any(r.startswith(k + " ") for k in CONTRACT_KEYS)]
    # Allowed values.
    ka, kb = set(a["allowed"]), set(b["allowed"])
    if kb - ka:
        reasons.append("allowed values added: " + ", ".join(sorted(kb - ka)))
    if ka - kb:
        reasons.append("allowed values removed: " + ", ".join(sorted(ka - kb)))
    contract += [r for r in reasons if r.startswith("allowed values ")]
    for k in sorted(ka & kb):
        da, db = norm_ws(a["allowed"][k]), norm_ws(b["allowed"][k])
        if da != db:
            ratio, ch = word_change(" ".join(words(da)), " ".join(words(db)))
            if ch - GLUE:
                notes.append(f"allowed value description reworded: {k}")
            else:
                notes.append(f"allowed value description edited: {k}")
    if any(n.startswith("allowed value description reworded") for n in notes) and not (kb - ka or ka - kb):
        unsure.append("allowed value descriptions reworded; values unchanged")
    # Requirements (presence handled separately).
    # Match on the compact form so 'String Handling' and 'StringHandling' are the same reference.
    na = {norm_req(x, a).replace(" ", ""): norm_req(x, a) for x in a["atoms"]}
    nb = {norm_req(x, b).replace(" ", ""): norm_req(x, b) for x in b["atoms"]}
    ra = Counter(norm_req(x, a).replace(" ", "") for x in a["atoms"])
    rb = Counter(norm_req(x, b).replace(" ", "") for x in b["atoms"])
    ua = [na[k] for k in (ra - rb).elements()]
    ub = [nb[k] for k in (rb - ra).elements()]
    ua = [x for x in ua if not is_restatement(x, a["cons"], b["cons"])]
    ub = [x for x in ub if not is_restatement(x, a["cons"], b["cons"])]
    raw_a = {norm_req(x, a): x for x in a["atoms"]}
    raw_b = {norm_req(x, b): x for x in b["atoms"]}
    reworded = 0
    for x in list(ua):
        best, best_r, best_ch = None, 0.0, set()
        for y in ub:
            if sorted(kws(raw_a[x])) != sorted(kws(raw_b[y])):
                continue
            r, ch = word_change(x, y)
            if r > best_r:
                best, best_r, best_ch = y, r, ch
        if best is not None and best_r >= 0.6:
            ua.remove(x)
            ub.remove(best)
            sig = best_ch - GLUE
            if not sig:
                reworded += 1
                continue
            reasons.append(f"requirement changed: \"{short(strip_md(raw_a[x]))}\" -> \"{short(strip_md(raw_b[best]))}\"")
            if len(sig) <= 2 and best_r >= 0.75:
                unsure.append(f"small wording change may be editorial ({', '.join(sorted(sig))})")
    for x in ua:
        reasons.append(f"requirement removed: \"{short(strip_md(raw_a[x]))}\"")
    for y in ub:
        reasons.append(f"requirement added: \"{short(strip_md(raw_b[y]))}\"")
    if reworded:
        notes.append(f"{reworded} requirement(s) reworded without changing what they ask")
    # Presence.
    pa = sorted(presence_key(x) for x in a["presence"])
    pb = sorted(presence_key(x) for x in b["presence"])
    if pa != pb:
        kwa, kwb = sorted(k for k, _ in pa), sorted(k for k, _ in pb)
        ta = "; ".join(short(strip_md(x), 160) for x in a["presence"]) or "none stated"
        tb = "; ".join(short(strip_md(x), 160) for x in b["presence"]) or "none stated"
        if step == "1.5" and kwa == kwb and all("operating model" in c for _, c in pb if c):
            notes.append("presence condition re-expressed as an operating model condition (" + (b["omc"] or "none") + ")")
        elif kwa == kwb and all(ca == "" for _, ca in pa) and all(cb == "" for _, cb in pb):
            notes.append("presence rule moved or reworded")
        else:
            reasons.append(f"presence: {ta} -> {tb}")
            if kwa == kwb:
                unsure.append("presence condition reworded; keywords unchanged")
    # Text and names.
    if norm_ws(a["text"]) != norm_ws(b["text"]) or norm_ws(a["desc"]) != norm_ws(b["desc"]):
        notes.append("definition text reworded")
    if a["name"] != b["name"]:
        notes.append(f"display name {a['name']} -> {b['name']}")
    # Changelog cross-check.
    logged = log.get((step, b["ds"], b["id"]), []) or log.get((step, None, b["id"]), [])
    identical = (not reasons and not notes and
                 [norm_ws(x) for x in a["atoms"] + a["presence"]] == [norm_ws(x) for x in b["atoms"] + b["presence"]])
    cls = "normative" if reasons else ("identical" if identical else "editorial")
    if step == "1.2" and cls == "normative" and not logged:
        # CHANGELOG 1.2 (quoted in CHANGELOG_12): differences in columns it does not list are not material.
        cls = "editorial"
        notes = [REASON_12] + ["detected: " + r for r in reasons] + notes
        reasons, unsure = [], []
    if cls != "normative" and logged:
        cls = "normative"
        reasons.append("listed as changed in the CHANGELOG for " + step)
        if not any(n.startswith("presence condition re-expressed") for n in notes):
            unsure.append("CHANGELOG lists this column but only editorial differences were detected"
                          if notes else "CHANGELOG lists this column but no difference was detected")
    elif cls == "normative" and logged:
        # The CHANGELOG confirms a change; wording doubts about the detected differences no longer matter.
        unsure = [x for x in unsure if x.startswith("allowed value")] if reasons and not any(
            r.startswith(("requirement", "presence", "allowed values", "constraint")) or " -> " in r for r in reasons) else []
    if not a["deprecated"] and b["deprecated"]:
        cls = "deprecated"
        reasons.insert(0, "deprecated" + (f": {b['depnote']}" if b["depnote"] else ""))
    key = f"{DATASETS[b['ds']][0]}/{b['id']}@{step}"
    out = {"c": cls}
    if contract:
        out["k"] = contract
    if key in OVERRIDES:
        out["c"] = OVERRIDES[key]["c"]
        if out["c"] in ("editorial", "identical") and reasons:
            notes = ["detected: " + r for r in reasons] + notes
            reasons = []
        notes.insert(0, "reviewed: " + OVERRIDES[key]["why"])
        unsure = []
    if reasons:
        out["r"] = reasons
    if notes:
        out["e"] = notes
    if unsure and out["c"] == "normative":
        out["u"] = "; ".join(dict.fromkeys(unsure))
    if logged:
        out["log"] = [short(x, 400) for x in logged]
    return out


# ----------------------------------------------------------------------------- changelog
def parse_changelog(text: str, known: dict[str, set[str]]) -> dict[tuple, list[str]]:
    """Map (version, ds folder or None, column id) -> changelog lines that list it as changed.

    Only the 'Changed' and 'Changes to Supported Features' parts count, not 'Added' or 'Removed'.
    In 'Changed columns' only the column a bullet is about counts, not columns its text mentions."""
    out: dict[tuple, list[str]] = {}
    ver, zone, sub = None, None, ""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^## v(\d+\.\d+)", line)
        if m:
            ver, zone, sub = m.group(1), None, ""
            continue
        if ver not in VERSIONS:
            continue
        if re.match(r"^### |^\*\*\w+:?\*\*", line):
            t = line.lower()
            zone = "changed" if ("changed" in t or "changes to" in t) else ("added" if "added" in t else "other")
            sub = ""
            continue
        if line.startswith("#### "):
            sub = line.lower()
            continue
        if zone != "changed" or not re.match(r"^\s*[*-]\s", line):
            continue
        indent = len(line) - len(line.lstrip())
        block = [line.strip()]
        for nxt in lines[i + 1:]:
            if not nxt.strip() or (len(nxt) - len(nxt.lstrip())) <= indent:
                break
            block.append(nxt.strip())
        body = strip_md(" ".join(block))
        primary = "changed columns" in sub or ver == "1.1"
        mentions = []
        lm = re.match(r"^\s*[*-]\s+\[?`(\w+)`\]?(\(([^)]*)\))?", line)
        if primary:
            # Only the bullet that names a column (top level, or linked to its file), not its sub-bullets.
            if lm and (indent == 0 or "/columns/" in (lm.group(3) or "")):
                dsm = re.search(r"/datasets/(\w+)/columns/", lm.group(3) or "")
                mentions.append((lm.group(1), dsm.group(1) if dsm else None))
        else:
            mentions += run_mentions(strip_bullet(line))
        for cid, ds in mentions:
            if cid not in known.get(ver, set()):
                continue
            reason = body if not primary else strip_md(" ".join(block[1:])) or body
            out.setdefault((ver, ds, cid), []).append(reason)
    return out


def strip_bullet(line: str) -> str:
    return re.sub(r"^\s*[*-]\s+", "", line)


MENTION = r"(?:\[`(\w+)`\]\(([^)]*)\)|`(\w+)`)"


def run_mentions(text: str) -> list[tuple[str, str | None]]:
    """Columns a prose changelog bullet is about. A run is a list of backticked IDs joined by
    commas or 'and'. It counts when it opens the bullet, holds a link to a column file, or is
    followed by 'presence', 'identity', 'requirements', or a colon; a lone ID mid-sentence
    ('should include `ServiceProviderName`') does not."""
    out = []
    run_re = re.compile(r"(?:Presence of\s+)?" + MENTION + r"(?:(?:,\s*(?:and\s+)?|\s+and\s+)" + MENTION + r")*")
    for m in run_re.finditer(text):
        items = [(a or c, re.search(r"/datasets/(\w+)/columns/", b or "")) for a, b, c in re.findall(MENTION, m.group(0))]
        linked = any(d for _, d in items)
        after = text[m.end():m.end() + 16]
        if m.start() == 0 or linked or re.match(r"\s*(?:presence|identity|requirements|:)", after):
            out += [(cid, d.group(1) if d else None) for cid, d in items]
    return out


# ----------------------------------------------------------------------------- features
def parse_feature(text: str, slug: str, overview: str) -> dict:
    title = (re.search(r"^# (.+)$", text, re.M) or [None, slug])[1].strip()
    head, secs = sections(text)
    dep, sup, sql, desc = [], [], [], ""
    for h, body in secs:
        hl = h.lower()
        items = [strip_md(m.group(1)) for m in re.finditer(r"^\s*[*-]\s+(.+)$", body, re.M)]
        if "column" in hl and "support" in hl:
            sup += items
        elif "column" in hl:
            dep += items
        elif hl == "description":
            desc = body
        if "sql" in hl or "quer" in hl:
            sql += re.findall(r"```sql\s*\n(.*?)```", body, re.S)
    norm = lambda xs: sorted({FEATURE_RENAMES.get(x.split()[0], x.split()[0]) for x in xs if x.strip()})
    preview = bool(re.search(r"\(preview\)", title, re.I)) or bool(
        re.search(r"\[" + re.escape(title) + r"\]\([^)]*\)\s*\(preview\)", overview))
    return {"slug": slug, "name": re.sub(r"\s*\(preview\)\s*$", "", title, flags=re.I),
            "desc": desc, "dep": norm(dep), "sup": norm(sup), "depRaw": sorted(set(dep)),
            "supRaw": sorted(set(sup)), "sql": [" ".join(q.split()) for q in sql], "preview": preview}


def load_features(spec: Spec, tag: str) -> list[dict]:
    files = [f for f in spec.includes(tag) if re.match(r"specification/supported_features/\w+\.md$", f)]
    overview = spec.show(tag, "specification/supported_features/supported_features_overview.md") or ""
    out = []
    for f in files:
        slug = f.rsplit("/", 1)[1][:-3]
        if slug == "supported_features_overview":
            continue
        out.append(parse_feature(spec.show(tag, f), slug, overview))
    return out


def compare_features(a: dict, b: dict) -> dict:
    reasons, notes = [], []
    for k, label in (("dep", "directly dependent columns"), ("sup", "supporting columns")):
        la, lb = {x.lower(): x for x in a[k]}, {x.lower(): x for x in b[k]}
        add = sorted(lb[x] for x in set(lb) - set(la))
        rem = sorted(la[x] for x in set(la) - set(lb))
        if add:
            reasons.append(f"{label} added: " + ", ".join(add))
        if rem:
            reasons.append(f"{label} removed: " + ", ".join(rem))
        if not add and not rem and a[k + "Raw"] != b[k + "Raw"]:
            notes.append(f"{label} list follows a column rename")
    if len(b["sql"]) != len(a["sql"]):
        reasons.append(f"example queries {len(a['sql'])} -> {len(b['sql'])}")
    elif a["sql"] != b["sql"]:
        notes.append("example query edited")
    if norm_ws(a["desc"]) != norm_ws(b["desc"]):
        notes.append("description reworded")
    if a["name"] != b["name"]:
        notes.append(f"renamed from {a['name']}")
    if a["preview"] != b["preview"]:
        reasons.append("preview " + ("added" if b["preview"] else "lifted"))
    identical = not reasons and not notes
    out = {"c": "normative" if reasons else ("identical" if identical else "editorial")}
    if reasons:
        out["r"] = reasons
    if notes:
        out["e"] = notes
    return out


# ----------------------------------------------------------------------------- use cases
def uc_key(title: str) -> str:
    t = html.unescape(title).lower()
    t = re.sub(r"\(.*?\)", "", t)
    t = t.replace("service provider", "provider").replace("services charges", "service charges")
    t = re.sub(r"\b(a|an|the)\b", "", t)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def build_use_cases(snapshot: dict) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for e in snapshot["entries"]:
        groups.setdefault(uc_key(e["title"]), []).append(e)
    out = []
    for key, entries in groups.items():
        entries.sort(key=lambda e: (VERSIONS.index(e["versions"][0].lstrip("v")), e["slug"]))
        ents = []
        for e in entries:
            note = next(iter((e.get("removed_columns") or {}).values()), "")
            ents.append({"t": html.unescape(e["title"]), "s": e["slug"], "u": e["url"],
                         "v": [x.lstrip("v") for x in e["versions"]], **({"why": note} if note else {})})
        cover = {}
        for i, e in enumerate(ents):
            for v in e["v"]:
                cover.setdefault(v, i)
        out.append({"t": ents[-1]["t"], "e": ents, "cov": cover})
    out.sort(key=lambda g: g["t"].lower())
    return out


# ----------------------------------------------------------------------------- cross-checks
def history_check(cols_by_v: dict[str, list[dict]]) -> list[str]:
    """Compare presence per version and dataset with column-history/data/columns.js."""
    if not HISTORY.exists():
        return ["column-history/data/columns.js not found; presence cross-check skipped"]
    raw = HISTORY.read_text(encoding="utf-8")
    hist = json.loads(raw.split("=", 1)[1].rstrip().rstrip(";"))
    issues = []
    name = {v[1]: k for k, v in DATASETS.items()}
    for page in hist["versions"]:
        v = page["v"]
        if v not in cols_by_v:
            continue
        theirs = {(name.get(c["ds"], c["ds"]), c["id"]) for c in page["cols"]}
        ours = {(c["ds"], c["id"]) for c in cols_by_v[v]}
        for x in sorted(theirs - ours):
            issues.append(f"{v}: column history has {x[0]}/{x[1]}, the spec tag does not")
        for x in sorted(ours - theirs):
            issues.append(f"{v}: the spec tag has {x[0]}/{x[1]}, column history does not")
    return issues


# ----------------------------------------------------------------------------- build
def build(spec: Spec) -> tuple[str, dict]:
    cols_by_v = {v: load_columns(spec, "v" + v) for v in VERSIONS}
    feats_by_v = {v: load_features(spec, "v" + v) for v in VERSIONS}
    changelog = spec.show("v" + VERSIONS[-1], "CHANGELOG.md") or ""
    known = {v: {c["id"] for c in cols_by_v[v]} for v in VERSIONS}
    log = parse_changelog(changelog, known)
    released = {}
    for m in re.finditer(r"^## v(\d+\.\d+)\s*\n+<sup>Announced ([^<]+)</sup>", changelog, re.M):
        released[m.group(1)] = m.group(2).strip()
    datasets_seen: dict[str, dict] = {}
    preview_ds = {}
    for v in VERSIONS:
        for f in spec.includes("v" + v):
            m = re.match(r"specification/datasets/(\w+)/dataset\.md$", f)
            if m and re.search(r"^>\s*\*\*Preview:?\*\*", spec.show("v" + v, f) or "", re.M):
                preview_ds.setdefault(m.group(1), []).append(v)
        for c in cols_by_v[v]:
            datasets_seen.setdefault(c["ds"], {"since": v})

    # Columns: one record per (dataset, column ID).
    keys = []
    for v in VERSIONS:
        for c in cols_by_v[v]:
            k = (c["ds"], c["id"])
            if k not in keys:
                keys.append(k)
    index = {v: {(c["ds"], c["id"]): c for c in cols_by_v[v]} for v in VERSIONS}
    columns = []
    for ds, cid in keys:
        rec = {"id": cid, "ds": DATASETS[ds][0], "v": {}, "steps": {}}
        last = None
        for i, v in enumerate(VERSIONS):
            c = index[v].get((ds, cid))
            if c:
                last = c
                rec["v"][v] = {k: x for k, x in (
                    ("n", c["name"]), ("fl", c["cons"].get("feature level", "")),
                    ("d", 1 if c["deprecated"] else 0),
                    ("pv", 1 if v in preview_ds.get(ds, []) else 0)) if x}
            if i == 0:
                continue
            p = index[VERSIONS[i - 1]].get((ds, cid))
            if p and c:
                rec["steps"][v] = compare_columns(p, c, v, log)
            elif c and not p:
                rec["steps"][v] = {"c": "new"}
            elif p and not c:
                st = {"c": "removed"}
                if p["deprecated"] and p["depnote"]:
                    st["r"] = [f"deprecated earlier: {p['depnote']}"]
                rec["steps"][v] = st
        rec["name"] = last["name"]
        rec["desc"] = short(last["desc"], 260)
        rec["intro"] = last["introduced"]
        columns.append(rec)
    order = list(DATASETS)
    columns.sort(key=lambda r: ([d[0] for d in DATASETS.values()].index(r["ds"]), r["id"].lower()))

    # Features.
    fkeys: list[str] = []
    for v in VERSIONS:
        for f in feats_by_v[v]:
            if f["slug"] not in fkeys:
                fkeys.append(f["slug"])
    findex = {v: {f["slug"]: f for f in feats_by_v[v]} for v in VERSIONS}
    # Rename detection: a feature that disappears while a similar one appears in the same release.
    renamed_to: dict[str, str] = {}
    for i, v in enumerate(VERSIONS[1:], 1):
        gone = [s for s in findex[VERSIONS[i - 1]] if s not in findex[v]]
        came = [s for s in findex[v] if s not in findex[VERSIONS[i - 1]]]
        for g in gone:
            a = findex[VERSIONS[i - 1]][g]
            best = max(came, key=lambda s: difflib.SequenceMatcher(
                a=norm_ws(a["desc"]), b=norm_ws(findex[v][s]["desc"])).ratio(), default=None)
            if best and (a["name"].lower() in findex[v][best]["name"].lower() or difflib.SequenceMatcher(
                    a=norm_ws(a["desc"]), b=norm_ws(findex[v][best]["desc"])).ratio() >= 0.7):
                renamed_to[g] = best
    features = []
    for slug in fkeys:
        if slug in renamed_to:
            continue
        chain = [slug] + [s for s, t in renamed_to.items() if t == slug]
        rec = {"slug": slug, "v": {}, "steps": {}}
        for i, v in enumerate(VERSIONS):
            f = next((findex[v][s] for s in chain if s in findex[v]), None)
            if f:
                rec["v"][v] = {k: x for k, x in (("n", f["name"]), ("pv", 1 if f["preview"] else 0),
                                                 ("dep", f["dep"]), ("sup", f["sup"])) if x}
            if i == 0:
                continue
            p = next((findex[VERSIONS[i - 1]][s] for s in chain if s in findex[VERSIONS[i - 1]]), None)
            if p and f:
                st = compare_features(p, f)
                if p["slug"] != f["slug"]:
                    st["ren"] = p["name"]
                rec["steps"][v] = st
            elif f and not p and VERSIONS.index(v) > VERSIONS.index("1.2"):
                rec["steps"][v] = {"c": "new"}
            elif p and not f:
                rec["steps"][v] = {"c": "removed"}
        rec["name"] = next(rec["v"][v]["n"] for v in reversed(VERSIONS) if v in rec["v"])
        rec["since"] = next(v for v in VERSIONS if v in rec["v"])
        features.append(rec)
    features.sort(key=lambda r: r["name"].lower())

    # Use cases.
    snap = json.loads(USE_CASES.read_text(encoding="utf-8"))
    use_cases = build_use_cases(snap)

    uncertain = [(r, v, s) for r in columns for v, s in r["steps"].items() if s.get("u")]
    data = {
        "source": {"repo": "https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS_Spec",
                   "tags": {v: spec.sha("v" + v) for v in VERSIONS},
                   "useCases": {"retrieved": snap["retrieved"], "from": snap["source"], "count": len(snap["entries"])}},
        "versions": VERSIONS,
        "released": released,
        "datasets": [{"id": DATASETS[d][0], "name": DATASETS[d][1], "since": datasets_seen[d]["since"],
                      **({"preview": preview_ds[d]} if d in preview_ds else {})}
                     for d in order if d in datasets_seen],
        "columns": columns,
        "features": features,
        "useCases": use_cases,
        "uncertain": len(uncertain),
    }
    body = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    text = ("// Generated by upgrade-planner/build-data.py from the FOCUS_Spec release tags v1.0-v1.5\n"
            "// and data/use-cases.json. Do not edit by hand: rebuild instead.\n"
            f"window.FOCUS_UPGRADE = {body};\n")
    return text, {"cols_by_v": cols_by_v, "uncertain": uncertain, "data": data}


def main() -> int:
    argv = sys.argv[1:]
    spec_path = find_spec(argv)
    if spec_path is None:
        msg = ("FOCUS_Spec clone not found (pass --spec PATH or set FOCUS_SPEC_REPO); "
               "upgrade-planner/data/planner.js was not rebuilt.")
        if "--check" in argv:
            print("note: " + msg + " Skipping the staleness check.")
            return 0
        print("error: " + msg, file=sys.stderr)
        return 2
    text, info = build(Spec(spec_path))
    if "--check" in argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("upgrade-planner/data/planner.js is stale. Run: python3 upgrade-planner/build-data.py", file=sys.stderr)
            return 1
        print("upgrade-planner/data/planner.js is up to date.")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    d = info["data"]
    per_v = ", ".join(f"{v}: {len(info['cols_by_v'][v])}" for v in VERSIONS)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(d['columns'])} columns ({per_v}), "
          f"{len(d['features'])} features, {len(d['useCases'])} use cases, {d['uncertain']} uncertain steps.")
    for issue in history_check(info["cols_by_v"]):
        print("cross-check: " + issue)
    if "--review" in argv:
        for r, v, s in info["uncertain"]:
            print(f"uncertain {r['ds']}/{r['id']} {VERSIONS[VERSIONS.index(v) - 1]}->{v}: {s['u']}")
            for x in s.get("r", []):
                print("    - " + x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
