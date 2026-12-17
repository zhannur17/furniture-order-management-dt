# DIP-24 · Audit of the original manufacturing extracts

Run the following command from the repository root with Python 3.12. It reads only the processed CSVs, manifest and data dictionary. No downloads, workbook execution, training or database access are involved.

```bash
python -m experiments.sources
```

The JSON report goes to standard output. A failed check returns a nonzero exit status. Each table records its source sheet and cell range, UTF-8 SHA-256 after BOM removal and LF normalization, dimensions, units, quality checks and descriptive statistics. The checks compare the inventory and columns to the [manifest](../data/manifest.csv) and [dictionary](../data/data_dictionary.csv). Numeric summaries use the sample standard deviation. The output retains separate statistics for each workstation, operation and metric to avoid averaging incompatible quantities.

## Findings

All ten extracts match their declared dimensions. The **797 rows** comprise 695 Zenodo records, 80 Figshare records and 22 Mendeley records. None contains a complete customer order with both acceptance and packing timestamps. The sample size for evaluating end-to-end date accuracy against observed order outcomes is therefore **zero**.

| Extract | Rows | Measurement and appropriate use |
|---|---:|---|
| Zenodo `simulation_inputs` | 418 | Eleven series of 38 minute observations each. Separate cedar arrivals, nine equipment series and planer preparation before estimating service variability. |
| Zenodo `lead_time_pairs` | 231 | Seven operations with 33 before/after pairs each, in minutes per unit. The operation regressor uses these paired measurements. A sample ID cannot join the seven steps into a customer order. |
| Zenodo `setup_tasks` | 30 | Steps in a tooling procedure sum to 64.11 minutes before improvement and 27.44 after. The table gives no frequency per chair. |
| Zenodo `defect_counts` | 2 | The two categories sum to 269 and 139 units per year before and after. A denominator is required to estimate probabilities. |
| Zenodo `simulation_results` | 14 | Arena outputs include queues, work in progress, system time and utilization. These are reference model outputs with metric-specific units. |
| Figshare `capacityproduction` | 40 | Monthly production per worker averages 12.006624 source units, with sample SD 2.033436. Each reported ratio agrees with production divided by the aggregate worker count. |
| Figshare `demand` | 40 | Demand ranges from 290 to 441 units per month, with mean 353 and sample SD 29.365076. This supports a separate monthly demand scenario. |
| Mendeley `current_cycle` | 8 | The listed minimum operation times sum to 521.75 minutes for the locker process. |
| Mendeley `proposed_cycle` | 8 | The proposed minimum times sum to 376.31 minutes. This is a process-change scenario. The unit for the takt value of 512 remains unresolved. |
| Mendeley `oee_summary` | 6 | The indicators include 144 total hours, 136.44 available hours and reported OEE of 76%. Hours and percentages retain their individual units. |

No blank cells, duplicate full rows, duplicate declared keys or invalid rows were found under the stated checks. Six setup steps each have a dash in both method columns. These **12 placeholders** denote unknown methods. They remain in the source and are counted separately from blanks. Setup steps are ordered and have no unique identifier. Repeated actions such as loosening nuts are legitimate. Other tables use station or operation plus sample ID, period, cause, metric or operation ID as appropriate. Duplicate and error locations in JSON count the header as line 1.

Checks include numeric parsing, finite values, positive identifiers, nonnegative durations, percentage and utilization bounds, annual defect differences, monthly production ratios, full sample-ID ranges within each timing series, matching 40-period coverage and aligned locker operation IDs and descriptions. The report preserves supplied values. Passing these checks establishes consistency within the selected extracts. It cannot establish the completeness of the original workbooks or the validity of their measurement methods.

The [quality notes](../data/quality_notes.md) record two discrepancies outside the selected rows. A Zenodo after-improvement total of zero conflicts with the two reported category values of 72 and 67. A second Mendeley sheet reports 521.76 minutes for the current process, a 0.01-minute difference from the sum above. No data correction is applied. The Mendeley original was unavailable during the later capacity audit.

## Use in the experiment

The [order generator](INPUTS.md) sets synthetic arrivals by offered load relative to nominal assembly capacity. The Figshare monthly data provide a scale comparison only. Monthly totals cannot identify individual order arrivals, order sizes, shift-level demand or the product-option mix. The capacity ratio is already derived from workers and production, so using all three variables to predict one another would leak the target. The Figshare headcount ranges from 28 to 35 across monthly periods. Neither those aggregate figures nor the Mendeley locker data establish station-level worker allocations, machine counts, parallel lanes or drying places for the research workshop.

The [emulator](../emulator/README.md) uses separate tables from the same Zenodo study as the operation regressor. Its nominal cycle times, daily changeover minutes, quality and station staffing come from the separately documented `Figure_Data` extract outside these ten CSVs. Machine service observations determine equipment factors. The label `Planner 2` denotes a preparation series in the reviewed model. It does not add another planer. Defect routing, delay lengths, demand mix, failure rates and the shift calendar remain experimental assumptions. The independent scheduler and its random streams allow controlled paired comparisons. Shared source information still limits external validity.

Mean drying lead times in the 33 paired rows are 240.263030 and 236.654545 minutes per unit. They give no batch size, tunnel inventory or package-dry criterion. The separate reference technology draws on PIDS/FPRDI and UNIDO under the coating conditions described in the emulator documentation. The 797-row count excludes those references and all generated orders.

## Provenance and reuse

The [source register](../data/sources.md) and [attribution record](../data/processed/ATTRIBUTION.md) identify all three datasets as [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The project selected worksheet ranges, converted them to CSV, standardized column names and reshaped wide timing samples into separate rows. This audit adds descriptive statistics and consistency checks. Attribution and source links should accompany these derived extracts. This licensing statement concerns the three cited datasets only.

* [Zenodo 18778397](https://doi.org/10.5281/zenodo.18778397), Alberto A. Cabrejo Velazco (2026), *Data – Hypothesis Test / Simulation / VSM*. The source workbook for these tables is `Raw_Data_for_Replication.xlsx`.
* [Figshare 14444609, version 1](https://doi.org/10.6084/m9.figshare.14444609.v1), *Production planning of a furniture manufacturing company with random demand and production capacity using stochastic programming*. The related study by J. E. Gómez-Rocha, E. S. Hernández-Gress and H. Rivera-Gómez (2021) establishes the monthly planning context. The extracts use the Data sheets of `CapacityProduction.xlsx` and `Demand.xlsx`.
* [Mendeley Data 69wsz4p8n9, version 1](https://doi.org/10.17632/69wsz4p8n9.1), Patricia Acosta-Vargas (2020), *Improvement in the furniture manufacturing*. The selected sheets from `Dataset DEMAIC 21062020.xlsx` describe a locker process and indicators.
