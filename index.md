---
title: "Tools | FOCUS community (unofficial)"
url: "https://beau-finopsorg.github.io/focus-tools/"
description: "Unofficial, open-source tools for the FinOps Open Cost and Usage Specification: interactive schema maps for versions 1.0 through 1.5, printable PDFs, a version diff, a change map, reference architectures, a column graph, and nine hands-on labs."
---

# Every column. Every version. At a glance.

_Unofficial community tools for FOCUS._

Free, open-source references for the FinOps Open Cost and Usage Specification, from 1.0 through **1.5**.

- **6** versions mapped, 1.0 to 1.5
- **126** unique columns in 1.5
- **5** datasets in 1.5
- **59** mandatory columns in 1.5

**FOCUS 1.5 was ratified on December 3, 2026.** Its schema map, PDF and spec compare are here now.

## Schema maps

The whole specification on one sheet: every dataset, category, and column for each version. Hover a column for its definition, or follow it to the published specification. The FOCUS 1.5 map covers all five datasets: Cost and Usage, Contract Commitment, Invoice Detail, Billing Period, and SKU Price (preview).

- [Interactive schema maps](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_Schema_Maps.html)
- **Column history:** trace any column from its introduction to today. Each version shows what changed, with a word-level diff of the definition. Also a standalone tool: [Column history](https://beau-finopsorg.github.io/focus-tools/column-history/focus-column-history.html).
- **Highlight what matters:** light up the columns that are new, changed, deprecated, or mandatory in any version.
- **Dataset joins:** see which columns connect Cost and Usage to the other datasets (ContractCommitmentId to Contract Commitment, InvoiceId to Invoice Detail, BillingPeriodStart to Billing Period, SkuPriceId to SKU Price).

Print-ready PDFs, one page per version, printed from the interactive map so the two always match. Every column links to its definition.

- [FOCUS 1.0 (PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_1.0_Schema_Map.pdf)
- [FOCUS 1.1 (PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_1.1_Schema_Map.pdf)
- [FOCUS 1.2 (PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_1.2_Schema_Map.pdf)
- [FOCUS 1.3 (PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_1.3_Schema_Map.pdf)
- [FOCUS 1.4 (PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_1.4_Schema_Map.pdf)
- [FOCUS 1.5 (PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_1.5_Schema_Map.pdf)
- [All versions (6-page PDF)](https://beau-finopsorg.github.io/focus-tools/schema-maps/FOCUS_Schema_Maps.pdf)

## Spec compare

A word-level diff of any section of the published specification between two versions. It reads focus.finops.org live, so it shows the pages as they are today. Covers 0.5 through 1.5. Version 1.5 is bundled from the official release until focus.finops.org serves it.

- [Compare two versions](https://beau-finopsorg.github.io/focus-tools/spec-compare/focus-spec-compare.html)

## Change map

Pick any two versions. Every column, feature, and use case is sorted by whether its data contract or rules changed, with the changelog's own words and links to the official migration guidance. A community reading of the specification and its changelogs, which are authoritative.

- [Open the change map](https://beau-finopsorg.github.io/focus-tools/change-map/focus-change-map.html)

## Reference architectures

Four proven ways to get from provider bills to trusted numbers: a starter stack, a team warehouse, governed metrics for BI and AI, or a bought platform.

- [Explore the architectures](https://beau-finopsorg.github.io/focus-tools/reference-architectures/focus-reference-architectures.html)

## Column graph

An interactive graph of the rules that connect columns, each one quoted from the specification. Click a column to see every rule that touches it. Covers 1.0 through 1.5, including the SKU Price preview dataset.

- [Open the column graph](https://beau-finopsorg.github.io/focus-tools/column-graph/focus-column-graph.html)

## Hands-on labs

Nine unofficial labs on the same synthetic FOCUS 1.5 month. The export and anomaly labs use live SQL in your browser and load the SQL engine from a CDN. The pipeline, allocation, unit economics, commitment, forecasting, reconciliation, and semantic layer labs are for practitioners who would rather not write SQL, and run offline. The data is fictional and follows the 1.5 Cost and Usage columns. All nine need JavaScript.

- [Start with the export lab](https://beau-finopsorg.github.io/focus-tools/export-lab/focus-export-lab.html)
- [Pipeline lab](https://beau-finopsorg.github.io/focus-tools/pipeline-lab/focus-pipeline-lab.html): land, validate, conform, and restate a month of FOCUS deliveries, then tie it out.
- [Open the anomaly lab](https://beau-finopsorg.github.io/focus-tools/anomaly-lab/focus-anomaly-lab.html)
- [Allocation lab](https://beau-finopsorg.github.io/focus-tools/allocation-lab/focus-allocation-lab.html): split the month across teams and export a showback.
- [Unit economics lab](https://beau-finopsorg.github.io/focus-tools/unit-economics-lab/focus-unit-economics-lab.html): cost per million tokens, per request, and per customer.
- [Commitment lab](https://beau-finopsorg.github.io/focus-tools/commitment-lab/focus-commitment-lab.html): size a commitment renewal against usage scenarios.
- [Forecasting lab](https://beau-finopsorg.github.io/focus-tools/forecast-lab/focus-forecast-lab.html): forecast the month, measure forecast accuracy, and explain the variance to budget.
- [Reconciliation lab](https://beau-finopsorg.github.io/focus-tools/reconciliation-lab/focus-reconciliation-lab.html): explain why the dashboard does not match the invoice.
- [Semantic layer lab](https://beau-finopsorg.github.io/focus-tools/semantic-lab/focus-semantic-lab.html): define KPIs once as an Apache Ossie (formerly OSI) semantic model so dashboards and AI agents agree.

## Open source

Found a mistake, or want a tool that isn't here? Open an issue or a pull request on [GitHub](https://github.com/beau-finopsorg/focus-tools). For the specification itself, use the FOCUS feedback page at [focus.finops.org](https://focus.finops.org).

Unofficial community project by Beau Nelford, acting in a personal and community capacity. Not an official FOCUS, FinOps Foundation, or Linux Foundation publication. The published specification at https://focus.finops.org is authoritative.
