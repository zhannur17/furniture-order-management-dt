# Furniture manufacturing — Data Collection v0.1

**Milestone:** 5 December 2026. Status: initial collection and structured extraction completed; domain validation pending.

Three published research sources are retained separately. This package supports exploration of processing times, setup, defects, capacity, demand and equipment efficiency. It is not a unified order history or an ML training dataset.

## Files
- `raw/`: unchanged downloaded source files, grouped by publication. The macro-enabled workbook is retained as reference only; do not enable macros.
- `processed/`: 10 UTF-8 CSV tables with normalized English column names and source values.
- `manifest.csv`: source sheet and cell ranges, record counts and missing-cell checks.
- `data_dictionary.csv`: feature names, types, descriptions and units.
- `sources.md`: references and intended use.
- `quality_notes.md`: cleaning decisions and limitations.

## Coverage
| Source | Data | Intended use |
|---|---|---|
| Zenodo | 418 simulation input observations, 231 paired operation-time records, 30 setup steps, 2 defect categories, 14 simulation output metrics | Processing and setup parameters; validation planning |
| Figshare | 40 capacity periods and 40 demand periods | Capacity and demand scenarios |
| Mendeley | 8 current and 8 proposed operation records, 6 OEE indicators | Alternative process reference |

The tables contain 797 rows in total, but these are heterogeneous records, not 797 independent customer orders. No new synthetic observations were added.

## Next steps (after the milestone)
Verify units and provenance against the publications, obtain order-level timestamps and material inventory data, agree on the modeling assumptions with the supervisor, then implement the simulator and backend. No simulator validation or prediction accuracy is claimed in this package.
