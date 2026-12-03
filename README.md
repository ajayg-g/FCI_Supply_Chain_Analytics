# India FCI Supply Chain & Logistics Performance Intelligence

**End-to-end Data Analytics · Business Intelligence · Supply Chain Analytics**

`Python` · `MySQL` · `SQL` · `Excel` · `Tableau Public` · `Git`

An independent portfolio project analyzing India's central-pool foodgrain supply chain using reported government statistics. The pipeline covers procurement, warehouse capacity and utilization, logistics movement, inventory and buffer adequacy, wheat allocation and offtake, economic unit costs, and data governance. It is not commissioned, operated or endorsed by FCI.

[Architecture](#system-architecture) · [Outputs](#dashboard--report-gallery) · [Validation](#validation-and-testing) · [Repository](#repository-guide) · [Reproduction](#reproduction-and-data-access)

## Project at a glance

| Data engineering | Business intelligence | Reporting and validation |
|---|---|---|
| 10 source tables / 796 source rows | 14 SQL analytical views | 14 Excel worksheets / 9 executive KPIs |
| 26 derived quarterly observations | 427 analytical view rows | 6 Tableau dashboards / 26 worksheets |
| 14 MySQL tables / 41 foreign keys | 39 SQL checks passed | 14 Hyper extracts / 3,019 Excel cells reconciled |

## Business problem

Foodgrain supply chain reporting spans separate sources, reporting periods, commodities and analytical grains. The project converts the selected published tables into a consistent analytical model and reporting layer without treating missing observations as zero or comparing partial seasons as complete years.

| Business area | Analytical question |
|---|---|
| Procurement | Which regions and commodities contribute to reported sourcing? |
| Warehousing | How are capacity and utilization distributed across states? |
| Logistics | What foodgrain movement volumes were reported by commodity? |
| Inventory | How do national stocks compare with the applicable stocking norms? |
| Distribution | How do reported wheat allocation and offtake compare? |
| Economic costs | How have published per-quintal costs changed? |
| Governance | Which missing observations, estimates and exceptions require interpretation? |

## System architecture

![End-to-end architecture from government sources through Python, MySQL, SQL, Excel, Tableau and reconciliation](assets/architecture.png)

[Full-resolution diagram](assets/architecture.svg) · [Architecture and KPI definitions](07_Documentation/Architecture.md)

### Technical implementation

| Layer | Implementation |
|---|---|
| Sources | DFPD Foodgrains Bulletin (December 2025), DFPD-hosted FCI/DISFM stock statement (September 2026), RBI Table 97 |
| Python | Source verification, data quality audit, transformations, EDA, database loading and verification |
| MySQL | Four shared dimensions, nine fact tables and a stocking-norm reference table; typed measures, keys and explicit grains |
| SQL | Reusable business views, aggregation, ranking and reconciliation queries |
| Excel | Operational reports, executive KPI summary, formatted analytical worksheets |
| Tableau | Separate Hyper extracts, six dashboards, local chart keys, filters, tooltips and reference lines |
| Validation | Source/processed integrity, relational checks, SQL-to-Excel/Hyper reconciliation, sampled visual and interaction checks |

## Dashboard & report gallery

The images below show the **actual completed Tableau and Excel reports**, including the observed quantities, chart marks and management interpretations. They are static screenshots of the local project, cropped where appropriate for readability. No simulated observations or recreated dashboards are used. Sources are credited below; reuse permissions for the underlying publications have not been confirmed.

### Executive Overview

Executive KPIs, national stock trends and quarterly buffer adequacy.

![Executive Overview](assets/outputs/01_Executive_Overview.png)

### Procurement & Sourcing

Seasonal procurement, top sourcing states and unreported quantities; season filter targets the trend.

![Procurement & Sourcing](assets/outputs/02_Procurement_Sourcing.png)

### Warehousing & Logistics

State capacity, published utilization, movement by commodity and national capacity history.

![Warehousing & Logistics](assets/outputs/03_Warehousing_Logistics.png)

### Inventory & Buffer Risk

Monthly opening inventory, stock-to-norm ratios, separate stock snapshots and quarterly surplus; commodity filter targets the monthly trend.

![Inventory & Buffer Risk](assets/outputs/04_Inventory_Buffer_Risk.png)

### Distribution & Economic Costs

Comparable allocation and offtake charts, signed gaps and published economic unit costs.

![Distribution & Economic Costs](assets/outputs/05_Distribution_Economic_Costs.png)

### Data Quality & Governance

Missing quantities, explicit zeros, estimates, partial reporting and policy-threshold checks.

![Data Quality & Governance](assets/outputs/06_Data_Quality_Governance.png)

### Excel operational intelligence

Executive Summary worksheet with nine KPIs, reporting periods and management interpretation.

![Excel Executive Summary](assets/outputs/07_Excel_Executive_Summary.png)

The corrected wheat distribution chart uses a zero baseline to compare the reported allocation and offtake proportionally.

![Excel wheat distribution chart — corrected axis](assets/outputs/08_Excel_Corrected_Chart.png)

### Tableau interaction evidence

The following screenshots demonstrate the tested filter scope and two sampled custom tooltips in Tableau Desktop/Public authoring mode.

<details>
<summary>Marketing season filter — 2024–25</summary>

![Marketing season filter applied](assets/outputs/09_Season_Filter.png)

</details>

<details>
<summary>Commodity filter — wheat</summary>

![Wheat commodity filter applied](assets/outputs/10_Commodity_Filter.png)

</details>

<details>
<summary>Inventory tooltip</summary>

![Inventory tooltip for November 2024](assets/outputs/11_Inventory_Tooltip.png)

</details>

<details>
<summary>Distribution tooltip</summary>

![Punjab distribution gap tooltip](assets/outputs/12_Distribution_Tooltip.png)

</details>

## KPI methodology

| KPI | Calculation / definition |
|---|---|
| Weighted storage utilization | Total reported warehouse stock ÷ total reported warehouse capacity × 100 |
| Procurement | Sum of reported quantities; unreported values remain missing |
| Offtake ratio | Total reported wheat offtake ÷ total reported wheat allocation × 100 |
| Net allocation gap | Allocation minus offtake; negative values are retained |
| Buffer adequacy | National commodity stock ÷ matching quarterly stocking norm × 100 |
| Economic unit cost | Published cost per quintal; not total spending |

## Validation and testing

| Verification | Local project result |
|---|---|
| Source integrity and preparation | 10 source tables and 11 processed tables verified |
| Warehouse model | 14 tables reconciled; 41 foreign keys |
| SQL business intelligence | 39 checks passed across 14 views |
| Cross-platform reconciliation | 427 SQL view rows, 3,019 Excel cells, 14 Hyper extracts |
| Tableau desktop testing | Six dashboard renders, two filter tests, two sampled tooltip tests |
| Excel desktop testing | Executive Summary reviewed; column chart baseline corrected to zero |

The cross-platform audit preceded the Excel chart-only edit. Other Excel worksheets were not individually visually reviewed. The code-only release was separately tested offline against reconstructed local inputs, not independently rerun against live MySQL and Hyper. See [Validation](07_Documentation/Validation.md).

## Repository guide

| Path | Purpose |
|---|---|
| [`02_Python/`](02_Python/) | Audit, preparation, EDA, MySQL, reporting preparation and reconciliation scripts |
| [`03_SQL/`](03_SQL/) | Warehouse schema, analytical views and example queries |
| [`07_Documentation/`](07_Documentation/) | Architecture, data access, validation and scope |
| [`assets/`](assets/) | Architecture graphic and output gallery |
| [`requirements.txt`](requirements.txt) | Python dependencies |

## Reproduction and data access

The public repository is a **source-code portfolio with actual output screenshots**, not a self-contained runnable data package. Original source extracts, embedded historical values, Excel/Tableau workbooks and intermediate authoring scripts are not distributed. The included scripts expect the original historical input scope. Obtain lawful access to the required inputs and read [Data access and reproduction](07_Documentation/Data_Access.md) before executing them.

## Limitations and responsible interpretation

- Reporting periods differ between domains and the input does not cover every historical month. The 2025–26 procurement season in this project is partial.
- Stock snapshots are point-in-time values, not additive flows. National adequacy does not establish regional adequacy.
- Offtake is not final household delivery; signed allocation gaps do not prove delivery failures. Economic unit cost is not total expenditure.
- Source transcriptions were checked against published totals; original PDF bytes were not independently verified. No synthetic business observations, operational deployment or realized savings are claimed.
- Redistribution permissions for the underlying source publications and derivative outputs have not been confirmed. The gallery shows selected analytical outputs, not the underlying source files or downloadable workbooks. No endorsement by the source organizations is implied.

## Data sources

- [DFPD Foodgrains Bulletin — December 2025](https://dfpd.gov.in/WriteReadData/FoodBulletinUploadDocuments/8cc19261-0d0a-4ca7-b589-ab8708fb1b4d_Foodgrains%20Bulletin%20for%20December%2C%202025.pdf)
- [DFPD-hosted FCI stock statement — September 2026](https://dfpd.gov.in/WriteReadData/Other/f1fec406-5633-482f-8ead-7b1953b0a2cf.pdf)
- [RBI Table 97](https://rbi.org.in/scripts/PublicationsView.aspx?id=23546)

---
Independent analytics portfolio project · Built with Python, MySQL, SQL, Excel and Tableau.
