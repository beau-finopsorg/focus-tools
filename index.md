---
title: "Tools | FOCUS community (unofficial)"
url: "https://beau-finopsorg.github.io/focus-tools/"
description: "Unofficial, open-source tools for the FinOps Open Cost and Usage Specification: interactive schema maps for versions 1.0 through 1.5, printable PDFs, a version diff, reference architectures, a dataset architecture diagram, and a column graph."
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
- **Column history:** trace any column from its introduction to today. Each version shows what changed, with a word-level diff of the definition.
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

## Reference architectures

Compose a FOCUS data stack from proven patterns, then check whether the pieces hold together as a design.

- [Explore the architectures](https://beau-finopsorg.github.io/focus-tools/reference-architectures/focus-reference-architectures.html)

## Column graph

An interactive graph of the rules that connect columns, each one quoted from the specification. Click a column to see every rule that touches it. Covers 1.0 through 1.5, including the SKU Price preview dataset.

- [Open the column graph](https://beau-finopsorg.github.io/focus-tools/column-graph/focus-column-graph.html)

## Dataset architecture

Four datasets became five: how the datasets changed from 1.4 to 1.5, with the columns each one defines, including the new SKU Price preview.

- [Open the dataset architecture](https://beau-finopsorg.github.io/focus-tools/dataset-architecture/focus-dataset-architecture.html)

## Hands-on labs

Two unofficial labs that run live SQL in your browser on the same synthetic FOCUS 1.5 month. The export lab takes you from a provider's export to a working query across two providers. The anomaly lab picks up there: five questions, four planted anomalies, and the noise that only looks alarming. The data is fictional and follows the 1.5 Cost and Usage columns. Both need JavaScript and load the SQL engine from a CDN.

- [Start with the export lab](https://beau-finopsorg.github.io/focus-tools/export-lab/focus-export-lab.html)
- [Open the anomaly lab](https://beau-finopsorg.github.io/focus-tools/anomaly-lab/focus-anomaly-lab.html)

## Open source

Found a mistake, or want a tool that isn't here? Open an issue or a pull request on [GitHub](https://github.com/beau-finopsorg/focus-tools). For the specification itself, use the FOCUS feedback page at [focus.finops.org](https://focus.finops.org).

Unofficial community project by Beau Nelford, acting in a personal and community capacity. Not an official FOCUS, FinOps Foundation, or Linux Foundation publication. The published specification at https://focus.finops.org is authoritative.
