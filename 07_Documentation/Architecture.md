# Architecture and KPI design

![Pipeline architecture](../assets/architecture.png)

The model includes four dimensions, nine fact tables and one stocking-norm reference table. The pipeline graphic reflects the complete local project, not just the published subset.

The fact constellation uses shared commodity, geography, period and source dimensions; each fact connects only to applicable dimensions. Individual facts retain their own grain. The 14 SQL views serve Excel and separate Tableau extracts, preventing fact-to-fact duplication.

| Measure | Method | Guardrail |
|---|---|---|
| Weighted utilization | sum(stock) / sum(capacity) × 100 | undefined at zero capacity |
| Procurement | sum(reported quantities) | preserve unreported as NULL |
| Offtake ratio | sum(offtake) / sum(allocation) × 100 | not final delivery |
| Net allocation gap | allocation minus offtake | negative values retained; investigate reporting context |
| Stock adequacy | stock / matching quarterly norm × 100 | national adequacy is not regional adequacy |
| Economic cost | published cost per quintal | not total spending |

Dashboard navigation uses tabs. Native interactive legends and dedicated sidebar are not implemented. Custom tooltip definitions were configured on 22 worksheets; two sample interactions were tested.
