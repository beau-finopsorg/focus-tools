# FOCUS tools

[![Unofficial community project](https://img.shields.io/badge/unofficial-community%20project-c5f24a?labelColor=0a0a0b)](DISCLAIMER.md)
[![Website](https://img.shields.io/website?url=https%3A%2F%2Fbeau-finopsorg.github.io%2Ffocus-tools%2F&label=site)](https://beau-finopsorg.github.io/focus-tools/)
[![Links](https://github.com/beau-finopsorg/focus-tools/actions/workflows/links.yml/badge.svg)](https://github.com/beau-finopsorg/focus-tools/actions/workflows/links.yml)
[![Schema maps: FOCUS 1.0–1.5](https://img.shields.io/badge/schema%20maps-FOCUS%201.0%E2%80%931.5-3b6a00)](schema-maps/FOCUS_Schema_Maps.html)
[![Code: MIT](https://img.shields.io/badge/code-MIT-555)](LICENSE)
[![Docs: CC BY 4.0](https://img.shields.io/badge/docs-CC%20BY%204.0-555)](LICENSE-DOCS)
[![Last commit](https://img.shields.io/github/last-commit/beau-finopsorg/focus-tools)](https://github.com/beau-finopsorg/focus-tools/commits/main)
[![Open issues](https://img.shields.io/github/issues/beau-finopsorg/focus-tools)](https://github.com/beau-finopsorg/focus-tools/issues)

Community reference tools for working with the FinOps Open Cost and Usage Specification (FOCUS). The specification is published at https://focus.finops.org.

## Unofficial

These tools are a personal and community project by Beau Nelford, FOCUS Technical Community Architect, acting in a personal and community capacity. They are not official FOCUS, FinOps Foundation, or Linux Foundation publications, and they do not state a project position. See [DISCLAIMER.md](DISCLAIMER.md).

## Website

The tools are published at https://beau-finopsorg.github.io/focus-tools/. That site is the interactive schema maps (FOCUS 1.0 through 1.5), the version PDFs, the spec compare, column history, and change map tools, the reference architectures, the column graph, and nine hands-on labs (export, pipeline, anomaly, allocation, unit economics, commitment, forecasting, reconciliation, semantic layer), with the unofficial banner on the landing page.

Version 1.5 was ratified on December 3, 2026.

The site is GitHub Pages from the `main` branch, root (`/`) folder. There is no build step: `index.html` is the landing page, and changes pushed to `main` go live as they are.

## What is here

- [Schema maps](schema-maps/FOCUS_Schema_Maps.html): interactive HTML, plus PDFs for specification versions 1.0 through 1.5.
- [Reference architectures](reference-architectures/focus-reference-architectures.html).
- [Spec compare](spec-compare/focus-spec-compare.html): word-level diff of any section between two published versions. It reads the specification live from focus.finops.org and covers 0.5 through 1.5. Version 1.5 is bundled in `spec-compare/data/` from the v1.5 release until that site serves it.
- [Column history](column-history/focus-column-history.html): every column across 1.0 to 1.5, with a timeline of what changed in each version and a word-level diff of its definition. Its data is generated from the schema maps by `column-history/build-data.py`; rerun it after changing the map (`--check` reports drift). The schema maps open it in their side panel.
- [Change map](change-map/focus-change-map.html): every column, feature, and use case between two versions, sorted by data contract and rules changes. Data is built from the FOCUS_Spec release tags by `change-map/build-data.py`; see [its README](change-map/README.md).
- [Column graph](column-graph/focus-column-graph.html): interactive graph of the rules that connect columns, quoted from the specification. Covers 1.0 through 1.5, including the SKU Price preview dataset.
- [Export lab](export-lab/focus-export-lab.html): hands-on companion to "From zero to FOCUS in 30 days". Pick a delivery method (CSV, Parquet, API, or data share), open the export as raw text, a spreadsheet, and a database, load it into sql.js with and without types, run four graded queries, and add a second provider. It uses the anomaly lab's dataset and table name, so the two labs chain. It needs JavaScript and loads sql.js from a CDN.
- [Pipeline lab](pipeline-lab/focus-pipeline-lab.html): no-SQL lab. Land four deliveries of one month, validate them against FOCUS rules, conform a FOCUS 1.2 file to 1.5, handle restated billing periods, and publish a table that ties out to the manifests. Runs offline.
- [Anomaly lab](anomaly-lab/focus-anomaly-lab.html): hands-on SQL lab on a synthetic FOCUS 1.5 dataset. Seven graded questions and four planted cost anomalies, run in the browser with sql.js. It needs JavaScript and loads sql.js from a CDN.
- [Allocation lab](allocation-lab/focus-allocation-lab.html): no-SQL lab for practitioners. Group the synthetic month by team tag, pick a cost basis, allocate shared and untagged costs, and download a showback CSV. Runs offline.
- [Unit economics lab](unit-economics-lab/focus-unit-economics-lab.html): no-SQL lab. Cost per million tokens, per request, and per customer from the synthetic month, with direct versus fully loaded cost. Runs offline.
- [Commitment lab](commitment-lab/focus-commitment-lab.html): no-SQL lab. Size a renewal of the lapsed VM reservation against usage scenarios and see the FOCUS rows it produces. Runs offline.
- [Forecasting lab](forecast-lab/focus-forecast-lab.html): no-SQL lab. Forecast the month from June 20, measure forecast accuracy, and explain the variance to budget. Runs offline.
- [Reconciliation lab](reconciliation-lab/focus-reconciliation-lab.html): no-SQL lab. Sort line items into buckets until the dashboard-to-invoice gap reaches zero. Runs offline.
- [Semantic layer lab](semantic-lab/focus-semantic-lab.html): no-SQL lab. Define KPIs over the synthetic month as an Apache Ossie (formerly OSI) semantic model, then see two dashboards and a deterministic mock agent return the same values through it. Download the YAML. Runs offline.

If a tool and the specification disagree, the specification wins.

## Pre-release material

A schema map for a specification version that is not yet released is a candidate / pre-release. It is marked that way on the page and in the file name. It may change and is not final.

## Report a tool bug

Open a [tool bug issue](https://github.com/beau-finopsorg/focus-tools/issues/new?template=tool-bug.yml). Say which tool, which version, and how to repeat it.

## Report a schema map correction

Open a [schema map correction issue](https://github.com/beau-finopsorg/focus-tools/issues/new?template=schema-map-correction.yml). Link the part of the specification that shows the right answer. For feedback on the specification itself, use https://focus.finops.org/feedback/.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licenses

- Code, scripts, and HTML/JS tools: MIT, Copyright (c) 2026 Beau Nelford.
- Written documentation: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

See [LICENSE-NOTES.md](LICENSE-NOTES.md).

## Sibling repos

- https://github.com/beau-finopsorg/focus-ecosystem: a community link index.
- https://github.com/beau-finopsorg/focus-gap-analyses: dated readings of public vendor documentation.
