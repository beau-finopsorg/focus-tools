# Upgrade planner

Interactive tool: [focus-upgrade-planner.html](focus-upgrade-planner.html). It answers one question: if you
built on FOCUS version X, or are moving from X to Y, what can you rely on and what do you have to revisit?
Pick two versions and a dataset to see, for every column, whether its rules stayed the same, changed only in
wording, or changed in substance, with the reasons; which columns are new, deprecated, or removed; how the
supported features changed; and which use case queries still work, were rewritten, were added, or were
retired.

State lives in the URL hash: `#from=v1-0&to=v1-5&ds=cost-and-usage&tab=columns&f=normative&q=cost`
(`ds=all` for every dataset; `f` is `all`, `stable`, `normative`, `new`, `gone`, or `unconfirmed`; `k` is `all`, `unchanged`, or `changed` for the data contract).

## Data

`data/planner.js` is generated from the FOCUS specification source, the
[FOCUS_Spec](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS_Spec) repository at tags `v1.0`
through `v1.5`, plus `data/use-cases.json`. Rebuild it with a local clone:

    python3 upgrade-planner/build-data.py --spec ../FOCUS_Spec      # or set FOCUS_SPEC_REPO
    python3 upgrade-planner/build-data.py --check                   # exit 1 if planner.js is stale
    python3 upgrade-planner/build-data.py --review                  # also list the unconfirmed cases

The clone is read with `git show TAG:path`; nothing is checked out. Without a clone, `--check` prints a note
and exits 0, so CI runners without one pass. The build also compares column presence per version and
dataset with `column-history/data/columns.js` and prints any disagreement. Standard library only.

The repository layout changes across releases (`specification/columns/*.md` through 1.2,
`specification/datasets/<dataset>/columns/*.md` from 1.3), so the script does not guess paths: it follows
the `!INCLUDE` tree from `specification/spec.mdpp` at each tag and reads only files the release includes.
That is why ProviderName and PublisherName drop out in 1.4 although their files remain in the tree. From
1.4 the presence rules ("CostAndUsage MUST include RegionId when ...") live in each dataset's `dataset.md`;
the script attaches them to their columns.

`data/use-cases.json` is a snapshot of the FOCUS use case library (154 entries, retrieved 2026-12-17 through
the FOCUS MCP `list_use_cases` tool). Entries with the same title (after folding "service provider" into
"provider" and dropping parentheticals) are one use case. Where one entry covers 1.0 to 1.2 and another 1.3
on, the use case was rewritten for 1.3, and the older entry's `removed_columns` note gives the reason.
Refresh the snapshot by replacing the file and rebuilding.

## How changes are classified

Each column is compared between consecutive releases on four things: its constraints table (column type,
feature level, nulls, data type, value format, number range), its value tables (allowed values,
FOCUS-defined properties), its requirements (each MUST, SHOULD, or MAY clause, from bullets or from the
prose of 1.0 and 1.1), and its presence rule. Text is normalized first: markdown and link targets removed,
the column's own name replaced by a placeholder, referenced columns mapped to their current names
(ProviderName to ServiceProviderName, InvoiceIssuer to InvoiceIssuerName), RFC 2119 synonyms folded
(RECOMMENDED to SHOULD), and two glossary renames folded ("commitment-based discount" to "commitment
discount" in 1.1; the generic "provider" to "service provider" in 1.3, but not host provider or invoice
issuer). Requirements that only restate an unchanged constraint ("MUST NOT be null" with Allows nulls
False) are ignored.

- **Identical**: nothing differs after whitespace and link normalization.
- **Editorial**: text differs, constraints are identical, and every requirement pairs with one that asks the
  same thing (the words that differ are only articles, "column", "requirements", and similar). A presence
  rule that moved to the dataset (1.4) or became an operating model condition (1.5) is editorial unless
  the changelog says its condition changed. Counted as stable, but flagged.
- **Normative**: a constraint or value table changed, or a requirement was added, removed, or reworded in a
  way that changes its words of substance. Each has machine-readable reasons, such as
  `feature level Recommended -> Conditional` or `requirement added: "..."`.
- **New, Removed, Deprecated**: from the includes and from the spec's own deprecation markers.

Each release's CHANGELOG.md is used as a cross-check. A column the changelog lists as changed is normative
even if no difference was detected. FOCUS 1.2 rewrote every column into requirement lists, and its
changelog says:

> Normative requirements guidelines have been applied to all columns. While the formatting has changed
> significantly, the vast majority of such changes are not material unless specifically called out in the
> below list.

So a 1.1 to 1.2 step for a column that list does not name is editorial, with the detected differences kept
as notes. Likewise, the 1.5 restatement of presence rules as operating model conditions is editorial
unless the 1.5 changelog names the column.

A step the comparison cannot settle (a short wording change, a presence condition reworded with the same
keyword, reworded allowed value descriptions, a changelog listing with only editorial differences found) is
marked **unconfirmed** and kept normative until a person reviews it. Reviewed decisions live in
`OVERRIDES` in `build-data.py`, one line of reasoning each, judged on the same evidence: the changelog and
the diff. For example, "equal" to "match" is editorial; "globally unique" to "unique" is normative because
it weakens the guarantee; a presence rule that now depends on the host provider, invoice issuer, or data
generator instead of the provider is normative. `--review` lists anything still unconfirmed.

A range such as 1.0 to 1.5 takes the most significant step inside it, so a rule that changed and later
changed back still counts as changed.

## Data contract

A second, fully mechanical lens compares only the constraints: column type, data type, feature level,
allows nulls, value format, and the list of allowed values (and other listed values, such as FOCUS-defined
SKU price properties). A range is "contract unchanged" or "contract changed", with what changed. The data
contract answers "will my pipeline or schema break?"; the rules answer "do my reports' assumptions still
hold?". The Columns view filters on either.

## Features

Supported features (from 1.2) are compared on their column lists and example query count; a feature that
disappears while a similar one appears is a rename (Provider Services to Service Provider Services).
Features are informative, so the page calls a substantive change "changed scope". Feature links use
`https://focus.finops.org/docs/specification/vX-Y/features/<slug of that version's feature name>/`; all 86
version and feature pairs resolved (HTTP 200) when checked on 2026-12-17.

## Limits

The classification is automated and reads text, not intent. It can call a reworded requirement normative
when a person would call it editorial, and the reverse when a change sits in words it treats as glue. The
unconfirmed list is the review queue. If this page and the published specification disagree, the
specification is right.

These are unofficial community tools.
