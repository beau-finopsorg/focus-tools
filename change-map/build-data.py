#!/usr/bin/env python3
"""Build change-map/data/changes.js from the FOCUS specification source.

The specification repository (FinOps-Open-Cost-and-Usage-Spec/FOCUS_Spec) is the source of truth.
For each release tag from v1.0 to v1.5 this script follows the !INCLUDE tree from
specification/spec.mdpp, reads every column, dataset presence rule, and supported feature that
the release includes, and classifies each change between consecutive releases as identical,
reworded ("editorial"), rules changed ("normative"), new, removed, or deprecated. It reads CHANGELOG.md
(listed columns and the official change impact classes) and ERRATA.md (corrections, not changes),
applies the reviewed decisions in OVERRIDES, and stores the direct difference for every version pair.
The use case snapshot in data/use-cases.json is grouped into one history per use case. The method
and its limits are described in README.md.

Usage:
    python3 change-map/build-data.py                  # rewrite data/changes.js
    python3 change-map/build-data.py --check          # exit 1 if data/changes.js is stale
    python3 change-map/build-data.py --spec PATH      # FOCUS_Spec clone (or FOCUS_SPEC_REPO)
    python3 change-map/build-data.py --review         # also print the uncertain cases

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
HERE = ROOT / "change-map"
OUT = HERE / "data" / "changes.js"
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
REASON_12 = ("1.2 rewrote every column as a requirement list. Its changelog says \"the vast majority\" of those "
             "changes are not material unless it lists them. This column is not listed, so its differences count "
             "as reworded.")
REASON_12_ADD = ("1.2 rewrote every column as a requirement list, and its changelog does not list this column, but "
                 "1.2 adds a requirement. A reviewer should confirm it only restates 1.1.")
REVIEWED = "2026-12-17"  # date of the review that settled the decisions below


# Reviewed decisions: {"<ds>/<ColumnId>@<to version>": decision}. "editorial" shows as Reworded, "normative" as
# Rules changed, and "review" as Needs review (counted as a rules change). Each is published on the page.
def _o(c: str, why: str, date: str = REVIEWED) -> dict:
    return {"c": c, "why": why, "date": date}


OVERRIDES: dict[str, dict] = {
    "cost-and-usage/BillingAccountId@1.2": _o("editorial", "1.1 already said \"globally unique identifier within a provider\"; 1.2 says \"unique identifier within a provider\". The scope did not change, as with CommitmentDiscountId and CapacityReservationId in 1.2."),
    "cost-and-usage/SubAccountId@1.2": _o("review", "1.2 adds \"MUST NOT be null when a charge is related to a sub account\"; 1.1 said only when it must be null."),
    "cost-and-usage/BillingCurrency@1.2": _o("editorial", "1.1 already required ISO 4217 three-letter codes through Currency Code Format; 1.2 states \"national currency\" directly."),
    "cost-and-usage/BillingPeriodEnd@1.2": _o("editorial", "1.1 already said it \"MUST be an exclusive value\"."),
    "cost-and-usage/BillingPeriodStart@1.2": _o("editorial", "1.1 already said it \"MUST be an inclusive value\"."),
    "cost-and-usage/CapacityReservationStatus@1.2": _o("normative", "1.1 required the \"Used\" label only if the provider supported it; 1.2 requires it for every charge that is the used portion."),
    "cost-and-usage/ChargeClass@1.2": _o("editorial", "The 1.1 rule (\"Correction\" for a correction to a previously invoiced billing period) was split into a MUST NOT be null rule and a value rule."),
    "cost-and-usage/CommitmentDiscountId@1.2": _o("editorial", "The 1.1 null rules and \"global uniqueness within the provider\" were restated as requirement bullets."),
    "cost-and-usage/CommitmentDiscountName@1.2": _o("editorial", "\"Null if the charge is not related to a commitment discount\" was restated as \"null when CommitmentDiscountId is null\", the same condition."),
    "cost-and-usage/ContractedCost@1.2": _o("editorial", "The 1.1 formula and its exception for corrections were restated as \"MUST match\" plus a MAY for corrections."),
    "cost-and-usage/ContractedUnitPrice@1.2": _o("editorial", "The 1.1 formula and its exception for corrections were restated as \"MUST match\" plus a MAY for corrections."),
    "cost-and-usage/ListCost@1.2": _o("editorial", "The 1.1 formula and its exception for corrections were restated as \"MUST match\" plus a MAY for corrections."),
    "cost-and-usage/ListUnitPrice@1.2": _o("editorial", "The 1.1 formula and its exception for corrections were restated as \"MUST match\" plus a MAY for corrections."),
    "cost-and-usage/PricingQuantity@1.2": _o("editorial", "The 1.1 formula and its exception for corrections were restated as \"MUST match\" plus a MAY for corrections. The dropped \"MAY be negative\" for corrections loses nothing; 1.2 sets no non-negative rule."),
    "cost-and-usage/ProviderName@1.2": _o("editorial", "Type String and \"MUST NOT contain null values\" were already in 1.1; 1.2 restates them as bullets."),
    "cost-and-usage/ResourceName@1.2": _o("review", "1.2 adds \"MUST be null when ResourceId is null or when the resource does not have an assigned display name\"; 1.1 only allowed null."),
    "cost-and-usage/ResourceType@1.2": _o("editorial", "The null rule and the presence condition were restated without changing their conditions."),
    "cost-and-usage/ContractedUnitPrice@1.1": _o("editorial", "Presence wording only: \"billing data\" and \"concept\" became \"FOCUS dataset\" and \"concepts\"."),
    "cost-and-usage/ChargeClass@1.1": _o("editorial", "Not in the 1.1 changelog; \"charges invoiced in a previous billing period\" was restated as \"a previously invoiced billing period\"."),
    "cost-and-usage/CommitmentDiscountStatus@1.1": _o("editorial", "Drops a 1.0 sentence that wrongly named CommitmentDiscountCategory; the values are unchanged."),
    "cost-and-usage/AvailabilityZone@1.3": _o("normative", "Presence now depends on the host provider, not the provider."),
    "cost-and-usage/RegionId@1.3": _o("normative", "Presence now depends on the host provider, not the provider."),
    "cost-and-usage/RegionName@1.3": _o("normative", "Presence now depends on the host provider, not the provider."),
    "cost-and-usage/BillingAccountType@1.3": _o("normative", "Presence now depends on the invoice issuer, not the provider."),
    "cost-and-usage/Tags@1.3": _o("normative", "Tag duties moved from the provider to the data generator."),
    "cost-and-usage/InvoiceIssuerName@1.3": _o("editorial", "Listed in the 1.3 changelog, but the entry is a display name change only and says \"The column ID and definition remains the same.\" So it stays Reworded, against the rule that a listed column counts as Rules changed."),
    "cost-and-usage/AllocatedResourceId@1.4": _o("normative", "Presence now depends on the data generator, not the service provider."),
    "cost-and-usage/AllocatedResourceName@1.4": _o("normative", "Presence now depends on the data generator, not the service provider."),
    "cost-and-usage/AllocatedTags@1.4": _o("normative", "Data generator tag requirements were removed and rewritten."),
    "cost-and-usage/ChargeClass@1.4": _o("normative", "Corrections are now keyed to a previously closed billing period, not a previously invoiced one."),
    "cost-and-usage/ContractedCost@1.4": _o("editorial", "\"Match\" and \"be equal to\" are the same requirement."),
    "cost-and-usage/ListCost@1.4": _o("editorial", "\"Match\" and \"be equal to\" are the same requirement."),
    "cost-and-usage/HostProviderName@1.4": _o("editorial", "\"Equal\" became \"match\"."),
    "cost-and-usage/SkuId@1.4": _o("editorial", "\"Equal\" became \"match\"."),
    "cost-and-usage/SkuPriceId@1.4": _o("normative", "\"Support the lookup\" became \"be a valid reference to\" ListUnitPrice and ContractedUnitPrice."),
    "cost-and-usage/ConsumedQuantity@1.4": _o("editorial", "Dropped the duplicate \"MUST be a valid decimal value\" text; the constraint table is unchanged, and the 1.4 changelog does not list the column."),
    "cost-and-usage/PricingQuantity@1.4": _o("editorial", "Dropped the duplicate \"MUST be a valid decimal value\" text; the constraint table is unchanged, and the 1.4 changelog does not list the column."),
    "cost-and-usage/CommitmentDiscountQuantity@1.4": _o("editorial", "Dropped the duplicate \"MUST be a valid decimal value\" text; the constraint table is unchanged, and the 1.4 changelog does not list the column."),
    "cost-and-usage/ListUnitPrice@1.4": _o("editorial", "The ListCost formula was removed from the price column; it is still a requirement on ListCost."),
    "cost-and-usage/ContractedUnitPrice@1.4": _o("editorial", "The ContractedCost formula was removed from the price column; it is still a requirement on ContractedCost."),
    "cost-and-usage/CommitmentDiscountStatus@1.4": _o("editorial", "The allowed value descriptions were recast as MUST statements; the values and their meanings are the same."),
    "cost-and-usage/ChargeCategory@1.4": _o("review", "The allowed value descriptions were recast as MUST statements, and the Credit description was edited. Whether the edit narrows Credit needs a closer reading."),
    "cost-and-usage/ServiceCategory@1.5": _o("normative", "The 1.5 changelog lists it. The values are unchanged, but their meanings broaden: Compute includes physical infrastructure, and Migration covers moves between any environments."),
}

# Value domain changes the data contract lens counts although no constraint cell changed. Narrow on purpose:
# each entry is named in that release's changelog, and together they affect four column steps: PricingCurrency
# in Cost and Usage (1.4 and 1.5), PricingCurrency in Contract Commitment (1.5), and ContractApplied (1.4). An "attr" rule applies to every column whose value format
# is that attribute in both releases, except columns whose own requirements already restrict them to national
# currency (BillingCurrency, PaymentCurrency). A "col" rule applies to that column ID in every dataset.
DOMAIN_RULES = [
    {"v": "1.4", "attr": "Currency Format", "exempt": r"\bnational currency\b",
     "why": "Value domain: CurrencyFormat dropped the virtual currency allowance, so values must be ISO 4217 codes (1.4 changelog, changed attributes)"},
    {"v": "1.4", "col": "ContractApplied",
     "why": "Value domain: the JSON structure moved to the JSON Object Schema format, so parsers need updating (1.4 changelog)"},
    {"v": "1.5", "col": "PricingCurrency",
     "why": "Value domain: must be a national or consumption currency; consumption currency replaced virtual currency in CurrencyFormat (1.5 changelog)"},
]
# Use case titles that name the same scenario. 1.5 replaced "virtual currency" with "consumption currency".
UC_FOLD = [(r"\bvirtual currency\b", "consumption currency"),
           (r"^calculate consumption of consumption currency within", "calculate consumption currency usage within")]
UC_FOLD_WHY = "Virtual currency was replaced by consumption currency in 1.5."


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
                 (r"\bmay contain null values\b", "may be null"), (r"\bmust not contain null values\b", "must not be null"), (r"\bis recommended to\b", "should"),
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


# Attributes the changelog lists as renamed, with no change to the values they allow for these columns.
ATTR_RENAMES = [(r"\bCurrency Code Format\b", "Currency Format")]  # 1.2 changelog: CurrencyCodeFormat renamed


def constraint_value(v: str) -> str:
    """Compact form: 'Key-Value Format' and 'KeyValueFormat' compare equal, as do 'Dimension and Metric' and
    'Dimension / Metric', and an attribute under its old and new name."""
    v = strip_md(v).replace("\\", "")
    for pat, rep in ATTR_RENAMES:
        v = re.sub(pat, rep, v)
    v = re.sub(r"\s+and\s+", " / ", v)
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


def quote(s: str, n: int = 200) -> str:
    return '"' + short(strip_md(s), n) + '"'


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def moved_values(gone: set[str], b: dict, attrs: dict[str, str]) -> tuple[str, list[str]] | None:
    """When a column's allowed value table disappears because a requirement now points at an attribute's
    list ('one of the ... names defined by UnitFormat'), return (attribute, values not in that list)."""
    for atom in b["atoms"]:
        m = re.search(r"defined by \[?(\w+)\]?", atom)
        if m and m.group(1) in attrs:
            text = attrs[m.group(1)]
            return m.group(1), sorted(v for v in gone if not re.search(r"\|\s*" + re.escape(v) + r"\s*\|", text))
    return None


def diff_columns(a: dict, b: dict, attrs: dict[str, str] | None = None, step: str | None = None) -> dict:
    """Differences between two versions of one column, normalized. `step` is the later release of a single
    step (it enables the 1.5 operating model restatement check); None for a direct From-To comparison."""
    d = {"cons": [], "allowed": [], "req": [], "pres": [], "notes": [], "unsure": [], "contract": [], "reworded": 0}
    # Constraints.
    for k in sorted((set(a["cons"]) | set(b["cons"])) - IGNORED_CONSTRAINTS):
        va, vb = a["cons"].get(k), b["cons"].get(k)
        if va is None:
            line = f"{cap(k)} added: {vb}"
        elif vb is None:
            line = f"{cap(k)} removed (was {va})"
        elif constraint_value(va) != constraint_value(vb):
            line = f"{cap(k)}: {va} → {vb}"
        else:
            continue
        d["cons"].append((k, line))
        if k in CONTRACT_KEYS:
            d["contract"].append((k, line))
    # Allowed values.
    ka, kb = set(a["allowed"]), set(b["allowed"])
    if kb - ka:
        line = "Allowed values added: " + ", ".join(sorted(kb - ka))
        d["allowed"].append(line)
        d["contract"].append(("allowed", line))
    if ka - kb:
        mv = moved_values(ka - kb, b, attrs or {}) if not kb else None
        if mv:
            attr, gone = mv
            line = (f"Allowed values moved to {attr}; " +
                    ("no longer allowed: " + ", ".join(gone) if gone else "none were dropped"))
            d["allowed"].append(line)
            if gone:
                d["contract"].append(("allowed", f"Allowed values removed: {', '.join(gone)} (the list moved to {attr})"))
        else:
            line = "Allowed values removed: " + ", ".join(sorted(ka - kb))
            d["allowed"].append(line)
            d["contract"].append(("allowed", line))
    reworded_desc = False
    for k in sorted(ka & kb):
        da, db = norm_ws(a["allowed"][k]), norm_ws(b["allowed"][k])
        if da != db:
            ratio, ch = word_change(" ".join(words(da)), " ".join(words(db)))
            d["notes"].append(f"Allowed value description {'reworded' if ch - GLUE else 'edited'}: {k}")
            reworded_desc = reworded_desc or bool(ch - GLUE)
    if reworded_desc and not (kb - ka or ka - kb):
        d["unsure"].append("Allowed value descriptions were reworded; the values are unchanged")
    # Requirements (presence handled separately). Match on the compact form so 'String Handling' and
    # 'StringHandling' are the same reference.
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
            if step is None and Counter(w for w in x.split() if w not in GLUE | {"it"}) == Counter(w for w in best.split() if w not in GLUE | {"it"}):
                sig = set()  # direct comparisons: the same words in another order
            if not sig:
                d["reworded"] += 1
                continue
            d["req"].append(("changed", f"Requirement changed: {quote(raw_a[x])} → {quote(raw_b[best])}"))
            if len(sig) <= 2 and best_r >= 0.75:
                d["unsure"].append(f"A small wording change may not change the requirement ({', '.join(sorted(sig))})")
    for x in ua:
        d["req"].append(("removed", f"Requirement removed: {quote(raw_a[x])}"))
    for y in ub:
        d["req"].append(("added", f"Requirement added: {quote(raw_b[y])}"))
    if d["reworded"]:
        n = d["reworded"]
        d["notes"].append(f"{n} requirement{'s' if n > 1 else ''} reworded; {'each asks' if n > 1 else 'it asks'} the same thing")
    # Presence.
    pa = sorted(presence_key(x) for x in a["presence"])
    pb = sorted(presence_key(x) for x in b["presence"])
    if pa != pb:
        kwa, kwb = sorted(k for k, _ in pa), sorted(k for k, _ in pb)
        ta = "; ".join(short(strip_md(x), 160) for x in a["presence"])
        tb = "; ".join(short(strip_md(x), 160) for x in b["presence"])
        if step == "1.5" and kwa == kwb and all("operating model" in c for _, c in pb if c):
            d["notes"].append("Presence condition restated as an operating model condition: " + (b["omc"] or "none"))
        elif kwa == kwb and all(ca == "" for _, ca in pa) and all(cb == "" for _, cb in pb):
            d["notes"].append("Presence rule moved or reworded")
        else:
            d["pres"].append("Presence rule changed: " + (f'"{ta}"' if ta else "none stated") + " → " +
                             (f'"{tb}"' if tb else "none stated"))
            if kwa == kwb:
                d["unsure"].append("The presence condition was reworded; the keywords are unchanged")
    # Text and names.
    if norm_ws(a["text"]) != norm_ws(b["text"]) or norm_ws(a["desc"]) != norm_ws(b["desc"]):
        d["notes"].append("Definition text reworded")
    if a["name"] != b["name"]:
        d["notes"].append(f"Display name changed: {a['name']} → {b['name']}")
    d["identical"] = (not d["cons"] and not d["allowed"] and not d["req"] and not d["pres"] and not d["notes"] and
                      [norm_ws(x) for x in a["atoms"] + a["presence"]] == [norm_ws(x) for x in b["atoms"] + b["presence"]])
    return d


def added_requirement(line: str) -> bool:
    """An added requirement that is more than a restated type or attribute conformance."""
    return line.startswith("Requirement added") and not re.search(r"\bconform to\b|\bof type\b", line)


def compare_columns(a: dict, b: dict, step: str, ctx: dict) -> dict:
    """Classify one column between consecutive releases a -> b."""
    d = diff_columns(a, b, ctx["attrs"].get(step), step)
    key = f"{DATASETS[b['ds']][0]}/{b['id']}@{step}"
    notes, unsure, errata = list(d["notes"]), list(d["unsure"]), []
    cons, contract = list(d["cons"]), list(d["contract"])
    # Errata: a constraint the errata list as wrong in the earlier release is a correction, not a change.
    other = []
    for er in ctx["errata"].get((step, b["ds"], b["id"]), []):
        hit = [line for k, line in cons if er["field"] and k == er["field"]]
        if not hit:
            other.append(er)
            continue
        cons = [(k, line) for k, line in cons if k != er["field"]]
        contract = [(k, line) for k, line in contract if k != er["field"]]
        errata.append(f"Errata correction, not a change: {hit[0]} ({er['ver']} errata {er['n']})")
    if other:
        # Errata that fix text rather than a constraint cannot be matched to one difference; name them.
        errata.append(f"Errata corrections, not changes: {other[0]['ver']} errata " + ", ".join(e["n"] for e in other) +
                      " fixed this column's " + other[0]["ver"] + " text. The differences above may include them.")
    reasons = [line for _, line in cons] + d["allowed"] + [line for _, line in d["req"]] + d["pres"]
    # Value domain rules (see DOMAIN_RULES).
    domain = []
    for rule in DOMAIN_RULES:
        if rule["v"] != step:
            continue
        if rule.get("col") == b["id"] or (rule.get("attr") and rule["attr"] == strip_md(a["cons"].get("value format", ""))
                                          and rule["attr"] == strip_md(b["cons"].get("value format", ""))
                                          and not any(re.search(rule["exempt"], x, re.I) for x in a["atoms"])):
            domain.append(rule["why"])
    logged = ctx["log"].get((step, b["ds"], b["id"]), []) or ctx["log"].get((step, None, b["id"]), [])
    cls = "normative" if reasons else ("identical" if d["identical"] and not errata else "editorial")
    if step == "1.2" and cls == "normative" and not logged:
        # The 1.2 changelog: differences in columns it does not list are not material, so they count as
        # reworded, unless 1.2 adds a requirement, which a reviewer confirms.
        if any(added_requirement(r) for r in reasons):
            unsure = [REASON_12_ADD]
        else:
            notes = [REASON_12] + ["Found, not counted: " + r for r in reasons] + notes
            reasons, unsure = [], []
            cls = "editorial"
    elif step == "1.2" and cls == "normative":
        unsure = []
    if cls != "normative" and logged:
        cls = "normative"
        reasons.append("Listed as changed in the " + step + " changelog")
        if not any(n.startswith("Presence condition restated") for n in notes):
            unsure.append("The changelog lists this column, but only reworded text was found"
                          if notes else "The changelog lists this column, but no difference was found")
    elif cls == "normative" and logged:
        # The changelog confirms a change; wording doubts about the differences found no longer matter.
        unsure = []
    if not a["deprecated"] and b["deprecated"]:
        cls = "deprecated"
        rep = re.search(r"Replaced by (\w+)", b["depnote"])
        reasons.insert(0, f"Deprecated in {step}; " + (f"replaced by {rep.group(1)}" if rep else
                                                     "the specification names no replacement"))
    out = {"c": cls}
    if key in OVERRIDES:
        o = OVERRIDES[key]
        out["c"] = "normative" if o["c"] == "review" else o["c"]
        if out["c"] in ("editorial", "identical") and reasons:
            notes = ["Found, not counted: " + r for r in reasons if not r.startswith("Listed as changed")] + notes
            reasons = []
        unsure = [o["why"]] if o["c"] == "review" else []
        out["m"] = o["why"]
    contract_lines = [line for _, line in contract] + domain
    if contract_lines:
        out["k"] = contract_lines
    if reasons:
        out["r"] = reasons
    if notes:
        out["e"] = notes
    if errata:
        out["x"] = errata
    if unsure and out["c"] == "normative":
        out["u"] = "; ".join(dict.fromkeys(unsure))
    if logged:
        out["log"] = [unv(short(x, 400)) for x in logged]
    oc = ctx["official"].get((step, b["id"]))
    if oc:
        out["oc"] = oc
    # Constraint keys this step counts, so a direct From-To comparison can leave out errata corrections.
    out["_ck"] = sorted({k for k, _ in cons})
    out["_pres"] = bool(d["pres"])
    return out


def unv(s: str) -> str:
    """Versions are written without a leading v ('1.3', not 'v1.3')."""
    return re.sub(r"\bv(\d+\.\d+)\b", r"\1", s)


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
        if m.start() == 0 or linked or re.match(r"\s*(?:presence|identity|requirements|format|:)", after):
            out += [(cid, d.group(1) if d else None) for cid, d in items]
    return out


OFFICIAL = ["Compatible", "Migration Compatible", "Incompatible"]


def parse_official(text: str, known: dict[str, set[str]]) -> dict[tuple, list[str]]:
    """(version, column ID) -> the change impact classes under which the changelog lists the column.

    From 1.3 each release's changelog groups changes under "Changes to Supported Features by Change Impact
    Classification" with Compatible, Migration Compatible, and Incompatible subsections. A column counts as
    listed when a bullet is about it (the same rule as run_mentions)."""
    out: dict[tuple, list[str]] = {}
    ver, cls = None, None
    for line in text.splitlines():
        m = re.match(r"^## v(\d+\.\d+)", line)
        if m:
            ver, cls = m.group(1), None
            continue
        if line.startswith("### "):
            cls = "" if "impact classification" in line.lower() else None
            continue
        if cls is not None and line.startswith("#### "):
            h = line[5:].strip().lower()
            cls = next((c for c in reversed(OFFICIAL) if h.startswith(c.lower())), "")
            continue
        if not cls or ver not in VERSIONS or not re.match(r"^\s*[*-]\s", line):
            continue
        for cid, _ in run_mentions(strip_bullet(line)):
            if cid in known.get(ver, set()) and cls not in out.get((ver, cid), []):
                out.setdefault((ver, cid), []).append(cls)
    for k in out:
        out[k].sort(key=OFFICIAL.index)
    return out


def parse_errata(text: str, paths: dict[str, dict[str, tuple[str, str]]]) -> dict[tuple, list[dict]]:
    """(step, ds folder, column ID) -> errata for the release before that step.

    ERRATA.md lists, per release, corrections to the specification text (sections A to C) and to the
    requirements model (section D). Only rows that point at a column file count; their fix lands in the
    next release. `field` names the constraint a row corrects when its title says so ("Allows nulls")."""
    out: dict[tuple, list[dict]] = {}
    ver = None
    for line in text.splitlines():
        m = re.match(r"^## Version (\d+\.\d+)", line)
        if m:
            ver = m.group(1)
            continue
        if not ver or ver not in VERSIONS[:-1] or not line.startswith("| **#"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        title = re.match(r"\*\*(#\d+):\s*(.+?)\*\*", cells[0])
        files = set(re.findall(r"/(specification/[\w/]+/columns/\w+\.md)", cells[1]))
        if not title or not files:
            continue
        field = next((k for k in CONTRACT_KEYS if k in title.group(2).lower()), None)
        nxt = VERSIONS[VERSIONS.index(ver) + 1]
        for f in files:
            hit = paths.get(ver, {}).get(f)
            if hit:
                out.setdefault((nxt, hit[0], hit[1]), []).append(
                    {"n": title.group(1), "title": strip_md(title.group(2)).replace("\"", ""), "ver": ver, "field": field})
    return out


def load_attributes(spec: Spec, tag: str) -> dict[str, str]:
    """Attribute ID -> source text, for the attributes the release includes."""
    out = {}
    for f in spec.includes(tag):
        if re.match(r"specification/attributes/\w+\.md$", f):
            text = spec.show(tag, f) or ""
            m = re.search(r"^## Attribute ID\s*\n+\s*(\w+)", text, re.M)
            if m:
                out[m.group(1)] = text
    return out


# ----------------------------------------------------------------------------- features
def parse_feature(text: str, slug: str, overview: str) -> dict:
    title = (re.search(r"^# (.+)$", text, re.M) or [None, slug])[1].strip()
    head, secs = sections(text)
    dep, sup, sql, desc = [], [], [], ""
    for h, body in secs:
        hl = h.lower()
        # Dataset headings (links to #datamodel.* or #datasets.*) group columns; they are not columns.
        items = [strip_md(m.group(1)) for m in re.finditer(r"^\s*[*-]\s+(.+)$", body, re.M)
                 if not re.search(r"\]\(#(?:datamodel|datasets)\.\w+\)", m.group(1))]
        if "column" in hl and "support" in hl:
            sup += items
        elif "column" in hl:
            dep += items
        elif hl == "description":
            desc = body
        if "sql" in hl or "quer" in hl:
            sql += re.findall(r"```sql\s*\n(.*?)```", body, re.S)
    first = lambda xs: sorted({x.split()[0] for x in xs if x.strip()})
    norm = lambda xs: sorted({FEATURE_RENAMES.get(x, x) for x in first(xs)})
    preview = bool(re.search(r"\(preview\)", title, re.I)) or bool(
        re.search(r"\[" + re.escape(title) + r"\]\([^)]*\)\s*\(preview\)", overview))
    return {"slug": slug, "name": re.sub(r"\s*\(preview\)\s*$", "", title, flags=re.I),
            "desc": desc, "dep": norm(dep), "sup": norm(sup), "depRaw": first(dep), "supRaw": first(sup),
            "sql": [" ".join(q.split()) for q in sql], "preview": preview}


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
    """Compare on the column lists, normalized for column replacements, and the example query count."""
    reasons, notes = [], []
    for k, label in (("dep", "Directly dependent columns"), ("sup", "Supporting columns")):
        la, lb = {x.lower(): x for x in a[k]}, {x.lower(): x for x in b[k]}
        add = sorted(lb[x] for x in set(lb) - set(la))
        rem = sorted(la[x] for x in set(la) - set(lb))
        if add:
            reasons.append(f"{label} added: " + ", ".join(add))
        if rem:
            reasons.append(f"{label} removed: " + ", ".join(rem))
        swaps = [f"{x} → {FEATURE_RENAMES[x]}" for x in a[k + "Raw"] if x in FEATURE_RENAMES and x not in b[k + "Raw"]
                 and FEATURE_RENAMES[x] in b[k + "Raw"]]
        if swaps:
            notes.append(f"{label} follow a column replacement: " + ", ".join(swaps))
    if len(b["sql"]) != len(a["sql"]):
        reasons.append(f"Example queries: {len(a['sql'])} → {len(b['sql'])}")
    elif a["sql"] != b["sql"]:
        notes.append("Example query edited")
    if norm_ws(a["desc"]) != norm_ws(b["desc"]):
        notes.append("Description reworded")
    if a["name"] != b["name"]:
        notes.append(f"Renamed from {a['name']}")
    if a["preview"] != b["preview"]:
        reasons.append("Marked as preview" if b["preview"] else "Preview label removed")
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
    for pat, rep in UC_FOLD:
        t = re.sub(pat, rep, t)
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
        for i, e in enumerate(entries):
            note = next(iter((e.get("removed_columns") or {}).values()), "")
            nxt = entries[i + 1] if i + 1 < len(entries) else None
            if not note and nxt and re.search(r"virtual currency", e["title"], re.I) and not re.search(
                    r"virtual currency", nxt["title"], re.I):
                note = UC_FOLD_WHY
            ents.append({"t": html.unescape(e["title"]), "s": e["slug"], "u": e["url"],
                         "v": [x.lstrip("v") for x in e["versions"]], **({"why": unv(note)} if note else {})})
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
def net_lines(a: dict, b: dict, attrs: dict, steps: list[dict]) -> tuple[list[str], list[str]]:
    """Direct From-To comparison: (rule differences, data contract differences). Constraint changes no step
    counts (errata corrections) and presence differences no step counts (restatements) are left out."""
    d = diff_columns(a, b, attrs)
    counted = {k for s in steps for k in s.get("_ck", [])}
    pres = any(s.get("_pres") for s in steps)
    cons = [(k, line) for k, line in d["cons"] if k in counted]
    lines = [line for _, line in cons] + d["allowed"] + [line for _, line in d["req"]] + (d["pres"] if pres else [])
    contract = [line for k, line in d["contract"] if k == "allowed" or k in counted]
    for s in steps:
        contract += [x for x in s.get("k", []) if x.startswith("Value domain") and x not in contract]
    return lines, contract


def build(spec: Spec) -> tuple[str, dict]:
    cols_by_v = {v: load_columns(spec, "v" + v) for v in VERSIONS}
    feats_by_v = {v: load_features(spec, "v" + v) for v in VERSIONS}
    attrs = {v: load_attributes(spec, "v" + v) for v in VERSIONS}
    latest = "v" + VERSIONS[-1]
    changelog = spec.show(latest, "CHANGELOG.md") or ""
    known = {v: {c["id"] for c in cols_by_v[v]} for v in VERSIONS}
    paths = {v: {c["path"]: (c["ds"], c["id"]) for c in cols_by_v[v]} for v in VERSIONS}
    ctx = {"log": parse_changelog(changelog, known), "official": parse_official(changelog, known),
           "errata": parse_errata(spec.show(latest, "ERRATA.md") or "", paths), "attrs": attrs}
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
    strings: list[str] = []
    sidx: dict[str, int] = {}

    def sid(x: str) -> int:
        if x not in sidx:
            sidx[x] = len(strings)
            strings.append(x)
        return sidx[x]

    columns, decisions, used = [], [], set()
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
                rec["steps"][v] = compare_columns(p, c, v, ctx)
                okey = f"{DATASETS[ds][0]}/{cid}@{v}"
                if okey in OVERRIDES:
                    used.add(okey)
                    o = OVERRIDES[okey]
                    decisions.append({"ds": DATASETS[ds][0], "id": cid, "v": v, "c": o["c"], "why": o["why"],
                                      "date": o["date"], "log": bool(rec["steps"][v].get("log"))})
            elif c and not p:
                rec["steps"][v] = {"c": "new"}
            elif p and not c:
                st = {"c": "removed"}
                if p["deprecated"]:
                    rep = re.search(r"Replaced by (\w+)", p["depnote"])
                    st["rep"] = rep.group(1) if rep else ""
                rec["steps"][v] = st
        if "1.2" in rec["steps"] and rec["steps"]["1.2"].get("c") == "deprecated":
            pass
        # Net differences for every From-To pair the column spans, as indexes into the string table.
        net = {}
        present = [v for v in VERSIONS if v in rec["v"]]
        for i, va in enumerate(present):
            for vb in present[i + 1:]:
                if VERSIONS.index(vb) - VERSIONS.index(va) < 2 and False:
                    continue
                steps = [rec["steps"][v] for v in VERSIONS[VERSIONS.index(va) + 1:VERSIONS.index(vb) + 1]
                         if v in rec["steps"]]
                lines, contract = net_lines(index[va][(ds, cid)], index[vb][(ds, cid)], attrs[vb], steps)
                if lines or contract:
                    net[va + ">" + vb] = [[sid(x) for x in lines]] + ([[sid(x) for x in contract]] if contract else [])
        if net:
            rec["net"] = net
        for st in rec["steps"].values():
            st.pop("_ck", None)
            st.pop("_pres", None)
        rec["name"] = last["name"]
        rec["desc"] = short(last["desc"], 260)
        rec["intro"] = last["introduced"]
        columns.append(rec)
    stale = sorted(set(OVERRIDES) - used)
    order = list(DATASETS)
    columns.sort(key=lambda r: ([d[0] for d in DATASETS.values()].index(r["ds"]), r["id"].lower()))
    decisions.sort(key=lambda x: (VERSIONS.index(x["v"]), x["id"], x["ds"]))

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
                # The columns as that release lists them, not as later releases renamed them.
                rec["v"][v] = {k: x for k, x in (("n", f["name"]), ("pv", 1 if f["preview"] else 0),
                                                 ("dep", f["depRaw"]), ("sup", f["supRaw"])) if x}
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
        "strings": strings,
        "decisions": decisions,
        "features": features,
        "useCases": use_cases,
        "uncertain": len(uncertain),
    }
    body = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    text = (f"// Generated by change-map/build-data.py from the FOCUS_Spec release tags v{VERSIONS[0]}-v{VERSIONS[-1]}\n"
            "// and data/use-cases.json. Do not edit by hand: rebuild instead.\n"
            f"window.FOCUS_CHANGES = {body};\n")
    return text, {"cols_by_v": cols_by_v, "uncertain": uncertain, "data": data, "stale": stale, "ctx": ctx}


def main() -> int:
    argv = sys.argv[1:]
    spec_path = find_spec(argv)
    if spec_path is None:
        msg = ("FOCUS_Spec clone not found (pass --spec PATH or set FOCUS_SPEC_REPO); "
               "change-map/data/changes.js was not rebuilt.")
        if "--check" in argv:
            print("note: " + msg + " Skipping the staleness check.")
            return 0
        print("error: " + msg, file=sys.stderr)
        return 2
    text, info = build(Spec(spec_path))
    if "--check" in argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("change-map/data/changes.js is stale. Run: python3 change-map/build-data.py", file=sys.stderr)
            return 1
        print("change-map/data/changes.js is up to date.")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    d = info["data"]
    per_v = ", ".join(f"{v}: {len(info['cols_by_v'][v])}" for v in VERSIONS)
    nfeat = sum(1 for f in d["features"] if VERSIONS[-1] in f["v"])
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(d['columns'])} columns ({per_v}), {len(d['features'])} features "
          f"({nfeat} in {VERSIONS[-1]}), {len(d['useCases'])} use cases, {d['uncertain']} steps need review, "
          f"{len(d['decisions'])} reviewed decisions.")
    for issue in history_check(info["cols_by_v"]):
        print("cross-check: " + issue)
    for k in info["stale"]:
        print(f"warning: OVERRIDES entry {k} matches no release step")
    if "--review" in argv:
        for r, v, s in info["uncertain"]:
            print(f"needs review {r['ds']}/{r['id']} {VERSIONS[VERSIONS.index(v) - 1]}->{v}: {s['u']}")
            for x in s.get("r", []):
                print("    - " + x)
        for x in d["decisions"]:
            if x["log"] and x["c"] == "editorial":
                print(f"departs from the changelog rule: {x['ds']}/{x['id']}@{x['v']}: {x['why']}")
        print("errata applied: " + "; ".join(f"{k[2]}@{k[0]} ({e['ver']} {e['n']})" for k, es in
                                              sorted(info["ctx"]["errata"].items()) for e in es))
        dom = [(r["ds"], r["id"], v, x) for r in d["columns"] for v, s in r["steps"].items()
               for x in s.get("k", []) if x.startswith("Value domain")]
        for ds, cid, v, x in dom:
            print(f"value domain rule: {ds}/{cid}@{v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
