# FOCUSed Change Map

Interactive tool: [focus-change-map.html](focus-change-map.html). Compare any two FOCUS versions column by
column. See which rules held, which changed and why, and which columns, features, and use cases were added or
removed. The specification and its changelog are authoritative; this page is a community reading of them.
Conformance is decided by the [FinOps Certified FOCUS program](https://focus.finops.org/certified-focus-program/),
not by this tool.

State lives in the URL hash: `#from=v1-0&to=v1-5&ds=cost-and-usage&tab=columns&f=rules&q=cost`
(`ds=all` for every dataset; `f` is `all`, `contract`, `rules`, `new`, `same`, or `review`). Pasted links and
back/forward work. A comma-separated search (`BilledCost, ChargeCategory`) shows only those columns.

## Data

`data/changes.js` (`window.FOCUS_CHANGES`) is generated from the
[FOCUS_Spec](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS_Spec) repository at tags `v1.0` through
`v1.5`, its `CHANGELOG.md` and `ERRATA.md` at the latest tag, and `data/use-cases.json`. Rebuild it with a
local clone:

    python3 change-map/build-data.py --spec ../FOCUS_Spec      # or set FOCUS_SPEC_REPO
    python3 change-map/build-data.py --check                   # exit 1 if changes.js is stale
    python3 change-map/build-data.py --review                  # also list steps that need review

The clone is read with `git show TAG:path`; nothing is checked out. Without a clone, `--check` prints a note
and exits 0, so CI runners without one pass. The build compares column presence per version and dataset with
`column-history/data/columns.js` and prints any disagreement. Standard library only.

The build follows the `!INCLUDE` tree from `specification/spec.mdpp` at each tag and reads only files the
release includes, which is why ProviderName and PublisherName drop out in 1.4 although their files remain.
From 1.4 the presence rules ("CostAndUsage MUST include RegionId when ...") live in each dataset's
`dataset.md`; the build attaches them to their columns.

`data/use-cases.json` is a snapshot of the FOCUS use case library (154 entries, retrieved 2026-12-17 through
the FOCUS MCP `list_use_cases` tool). Entries with the same title, after folding "service provider" into
"provider", "virtual currency" into "consumption currency", and dropping parentheticals, are one use case.
Where one entry covers 1.0 to 1.2 and another 1.3 on, the use case was rewritten for 1.3; the older entry's
`removed_columns` note gives the reason.

## How changes are classified

Each column is compared between consecutive releases on its constraints table, its value tables (allowed
values, FOCUS-defined properties), its requirements (each MUST, SHOULD, or MAY clause), and its presence rule.
Text is normalized first: markdown removed, the column's own name replaced by a placeholder, referenced
columns mapped to their current names, RFC 2119 synonyms folded, two glossary renames folded ("commitment-based
discount" in 1.1; the generic "provider" in 1.3), and the 1.2 attribute rename Currency Code Format to Currency
Format ignored. Requirements that only restate an unchanged constraint are ignored.

- **No requirement change**: Identical (nothing differs) or **Reworded** (text differs, constraints are the
  same, and every requirement pairs with one that asks the same thing).
- **Rules changed** (normative): a constraint or value table changed, or a requirement was added, removed, or
  changed in substance. A column the changelog lists as changed is Rules changed unless a reviewed decision
  says why not (InvoiceIssuerName in 1.3: the entry is a display name change only).
- **Needs review**: a step the comparison could not settle. It counts as a rules change until a reviewer
  checks it against the changelog and diff.
- **New, Deprecated, Removed, Added, then removed**: from the includes and the spec's deprecation markers.
  A removed column names its replacement when the spec does (ProviderName: ServiceProviderName); PublisherName
  has none.

FOCUS 1.2 rewrote every column as a requirement list. Its changelog says "the vast majority of such changes
are not material unless specifically called out in the below list." The change map treats unlisted changes
as reworded, and marks for review any that add a requirement. The 1.5 restatement of presence rules as
operating model conditions is reworded unless the 1.5 changelog names the column.

**Errata.** Rows in `ERRATA.md` that point at a column file are corrections to that release, fixed in the next.
A correction to a constraint (PricingCurrency and PricingCurrencyEffectiveCost "Allows nulls" in 1.3) is not
counted as a change; other errata on a column (ContractApplied in 1.3) are named on its row.

**Official classification.** From 1.3, each changelog groups changes under Compatible, Migration Compatible,
and Incompatible, by their impact on supported features. Where a bullet names a column, the page shows
"Official changelog: <class>" beside its own verdict.

**Reviewed decisions** live in `OVERRIDES` in `build-data.py`, one reason and a date each, and are published
on the page as a table. `--review` lists the steps that still need review and any decision that departs from
the changelog rule.

A range takes the most significant step inside it, so a rule that changed and later changed back still
counts. The What changed column leads with data contract changes, then the reviewed reasons for each release
that changed the rules (Reworded releases are counted and kept in History). A "Full text comparison" disclosure
holds a raw From-To comparison (constraint and presence differences that no step counts, such as errata
corrections, are left out); a rule that was restated or moved shows there as removed and added.

## Data contract

A mechanical lens: column type, data type, feature level, allows nulls, value format, and allowed values,
plus value domain changes that the changelog names although no constraint cell changed (`DOMAIN_RULES`).
They affect four column steps: PricingCurrency in Cost and Usage in 1.4 (CurrencyFormat dropped the
virtual currency allowance) and 1.5, PricingCurrency in Contract Commitment in 1.5 (national or consumption
currency), and ContractApplied in 1.4 (JSON Object Schema format). An allowed value list that moved to an
attribute counts only the values the attribute does not list (ContractCommitmentDurationType in 1.5: Quarter
and Quarters). A data contract change can break a pipeline or schema. A rules change can break report logic
even when the data still loads.

## Features

Supported features (from 1.2) are compared on their column lists and example query count. Dataset headings
in a feature's column list are not columns. Each release's own column names are shown (Provider in 1.2), and a
column replacement is noted rather than counted. 1.5 has 26 supported features; the specification's
Supported Features overview page is not itself a feature, which is why some sources count 27. Preview
datasets (SKU Price in 1.5) may change in the next version without a deprecation notice.

## When FOCUS 1.6 ships

1. Fetch tags in the FOCUS_Spec clone and add `"1.6"` to `VERSIONS` in `build-data.py` (and a dataset to
   `DATASETS` if the release adds one).
2. Refresh `data/use-cases.json` from the use case library and update its retrieval date.
3. Run `python3 change-map/build-data.py --review`. Settle each step that needs review in `OVERRIDES`, with a
   reason and date, and check whether the changelog names a new value domain change for `DOMAIN_RULES`.
4. Confirm the errata: read `ERRATA.md` at the new tag and check that the "Errata applied" line matches it.
5. Update the freshness stamp and the official source links (1.6 changelog, migration guidance, errata) in
   `focus-change-map.html`, and the version counts in this README.
6. Rebuild, run `--check`, and open the page for 1.5 to 1.6 and 1.0 to 1.6.

## Limits

The classification is automated and reads text, not intent. Use it to decide what to read; the published
specification is the authority. These are unofficial community tools.
