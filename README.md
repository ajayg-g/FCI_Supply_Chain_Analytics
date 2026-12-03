# India FCI Supply Chain & Logistics Performance Intelligence

Independent analytics portfolio project | Python · MySQL · SQL · Excel · Tableau

## Business objective

Analyze reported Indian central-pool foodgrain procurement, storage, movement, inventory adequacy, wheat allocation/offtake and historical economic unit costs. The analysis is an independent educational project, not a system commissioned or endorsed by FCI.

## Architecture

```mermaid
flowchart LR
    A[Official published tables - local only] --> B[Python audit and preparation]
    B --> C[MySQL fact constellation]
    C --> D[SQL analytical views]
    D --> E[Excel reporting]
    D --> F[Tableau Hyper extracts]
    E --> G[Cross-platform reconciliation]
    F --> G
```

## Implementation

- Preserves source blanks, reported zeros and partial reporting periods rather than imputing business quantities.
- Uses typed relational tables, primary and foreign keys, decimal arithmetic, window functions and reusable SQL views.
- Produces operational reporting and six dashboards covering executive performance, sourcing, warehousing, inventory risk, distribution and governance.
- Uses commodity-specific stocking norms and weighted utilization; compares snapshots without summing them across time.

## Validation summary (local execution)

| Engineering evidence | Result |
|---|---|
| Source and derived data | 10 source tables; 796 source rows; 26 derived records |
| Relational model | 14 tables; 41 foreign keys |
| SQL analytics | 14 views; 39 reconciliation checks passed |
| Cross-platform verification | 427 view rows; 3,019 Excel cells; 14 Hyper extracts |
| Tableau visual validation | 6 dashboards; 26 worksheets; two filter and two sampled tooltip tests passed |

These are implementation and test counts, not claims of realized operational savings. Local validation evidence and data are not distributed in this candidate repository.

## Repository navigation

| Path | Contents |
|---|---|
| `02_Python/` | Reviewed audit, preparation, EDA, database and reconciliation code |
| `03_SQL/` | DDL, analytical views and query examples |
| `07_Documentation/` | Architecture, input requirements and validation limitations |

## Reproduction and data access

This is a **code-only release candidate**, not a self-contained runnable dataset package. Source extracts, source transcription scripts, source-derived workbooks, screenshots and reports are intentionally withheld pending permission review. The code is specific to the original fixed historical scope and includes expected record counts and reporting dates as validation guards. See [Data access](07_Documentation/Data_Access.md) before running. The Excel and Tableau authoring artifacts and their intermediate generation scripts are not included; the published code does not recreate the complete visual workbook independently.

## Limitations

The data has mixed reporting dates and uneven historical coverage. Procurement for 2025–26 is partial in the input. Published stock snapshots are not additive across periods. Offtake does not measure final household delivery, and unit economic cost is not total expenditure. No shipment-level lead time, profitability, or service-level result is claimed. Source transcriptions were checked against published totals but original PDF bytes were not independently verified. No synthetic business observations are used. No public release of restricted payloads is authorized by this repository.
