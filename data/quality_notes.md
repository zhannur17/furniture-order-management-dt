# Data preparation and limitations

## Transformation log
- Original files preserved unchanged. Extracted cached Excel cell values without executing macros or recalculating formulas.
- Selected explicit table ranges, removed headers and aggregate rows from observations, normalized column names, trimmed workstation labels and reshaped wide samples into long records. No numerical imputation, rounding, outlier removal or cross-source merging.
- Source labels are preserved, including ambiguous wording such as `Planner 2`, `Blunt` and `armed`; do not treat these as confirmed standardized operation names.
- All 10 selected tables have zero blank cells. This check does not establish completeness of the original workbooks. A dash in setup method is retained as a source placeholder, not a known method.

## Issues requiring review
- Zenodo Defect_Data reports an after-framework total of 0, whereas the two component values are 72 and 67. The inconsistent total is excluded from the extracted category-level table. Counts are not probabilities.
- Zenodo simulation inputs are labeled minutes; paired lead time is labeled min/unit. Arena output units are metric-specific and are not converted. The distribution notation in the source is ambiguous and must be checked before implementation.
- Figshare period duration and demand units are not confirmed. Period IDs do not establish calendar dates. CapacityProduction is a derived feature (parts/workers); avoid target leakage in later modeling.
- Mendeley sheet 1 gives total cycle time 521.75, while sheet 3 reports 521.76 minutes. The proposed cycle is reported as 376.31 minutes. No totals were silently reconciled. Proposed values are not assumed to be observed outcomes.
- Mendeley WF Calculations concerns printer assembly and is excluded from processed furniture data. VSM and evaluator comments are retained in the original workbook rather than converted into observations.
- The sources describe different production settings and must not be pooled as one factory's operational history.
- Missing for order-level prediction: order identifiers, arrival and actual completion timestamps, product specifications, material stock and shortage events. No actual order-level ML target has been established.
- Public redistribution: verify Figshare and Mendeley licenses before committing raw or derived files to a public repository. Keep the package local until checked.
