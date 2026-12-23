# Data preparation and limitations

## Transformation log
- Correction, 2026-12-17: the supplied ZIPs contained processed tables, not all original workbooks. The official Zenodo workbook and Arena output reports were downloaded separately for the capacity audit; hashes and exact cells are recorded in ../CAPACITY-RAW-AUDIT.json. Macros were not executed. Mendeley original file downloads returned HTTP 403; only the supplied CSVs and official metadata could be reviewed for that source.
- Selected explicit table ranges, removed headers and aggregate rows from observations, normalized column names, trimmed workstation labels and reshaped wide samples into long records. No numerical imputation, rounding, outlier removal or cross-source merging.
- Source labels are preserved, including ambiguous wording such as `Planner 2`, `Blunt` and `armed`; do not treat these as confirmed standardized operation names.
- All 10 selected tables have zero blank cells. This check does not establish completeness of the original workbooks. A dash in setup method is retained as a source placeholder, not a known method.

## Issues requiring review
- Zenodo Defect_Data reports an after-framework total of 0, whereas the two component values are 72 and 67. The inconsistent total is excluded from the extracted category-level table. Counts are not probabilities.
- Zenodo simulation inputs are labeled minutes; paired lead time is labeled min/unit. Arena output units are metric-specific and are not converted. The distribution notation in the source is ambiguous and must be checked before implementation.
- Figshare: the linked PLOS article establishes monthly planning for a rustic chair, with capacity per worker per month. Preserve the source column names, but do not interpret them as parts per hour. The workers column is aggregate; whether every exported row is an observation or an optimization result requires worksheet provenance. It does not establish station counts or drying capacity. CapacityProduction is derived from parts/workers; avoid target leakage. See ../CAPACITY-SOURCE-AUDIT-RU.md.
- Mendeley sheet 1 gives total cycle time 521.75, while sheet 3 reports 521.76 minutes. The proposed cycle is reported as 376.31 minutes. No totals were silently reconciled. Proposed values are not assumed to be observed outcomes.
- Mendeley WF Calculations concerns printer assembly and is excluded from processed furniture data. VSM and evaluator comments are retained in the original workbook rather than converted into observations.
- The sources describe different production settings and must not be pooled as one factory's operational history.
- Missing for order-level prediction: order identifiers, arrival and actual completion timestamps, product specifications, material stock and shortage events. No actual order-level ML target has been established.
- Public redistribution: verify Figshare and Mendeley licenses before committing raw or derived files to a public repository. Keep the package local until checked.

## Capacity audit, 2026-12-17
- Raw Zenodo lists four distinct cutting devices, two assembly tools, three painting tools; Arena reports nine separate machine resources, each NumberScheduled=1. This does not establish interchangeable parallel resources for an aggregated stage.
- The paper specifies 8-hour shifts; Figure_Data specifies 10 hours minus 50 minutes break (550 available minutes). This conflict remains unresolved. The application's 8-hour calendar is an explicit user constraint, not an empirically reconciled source calendar.
- No support was found for 8 drying zones or 20 pieces per rack in the audited sources. Drying duration is not drying capacity.
- Live calendar forecasts now require documented, explicitly supplied inventory; missing values remain null and no date is returned. Other technology, material-stock and coating settings remain prototype assumptions and must be calibrated separately.
