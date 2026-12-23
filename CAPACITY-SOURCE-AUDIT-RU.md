# Production-capacity source audit

English version; the legacy filename is retained for compatibility.

Current follow-up: [working composite research profile](REFERENCE-FORECAST-RU.md). It returns dates under explicitly stated conditions; unknown actual-workshop inventory is still not replaced with assumptions. The audit below records the earlier evidence review. Later inspection of the embedded workbook diagram confirmed four distinct parallel cutting branches, as documented in the current reference report.

Reviewed 17 December 2026. This is a review of published data and related papers, not an inventory certificate for the user's workshop.

**“Four identical parallel machines” and “eight drying zones” are not confirmed capacities of our production facility.** Four equipment names do not establish four interchangeable production lines. Resource allocation and item routing must be checked separately.

## Figshare 14444609.v1 — monthly planning

Primary sources: [Gómez-Rocha et al., PLOS ONE, 2021](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0252801), sections 3.1 and 4; [dataset version 1](https://doi.org/10.6084/m9.figshare.14444609.v1).

The paper describes aggregate production planning for a selected primary product: a rustic chair. Its planning period is a **month**, with productivity expressed per worker per period. Historical productivity has mean 12 and standard deviation 2; the discrete model uses 10, 12 and 14 units. Demand has mean 353 and standard deviation 29. The authors report 40 historical observations from the preceding three years. These values concern that particular enterprise and product.

The paper states that per-worker production capacity is the same across months and overtime is not allowed.

Worker counts in optimization-result tables are monthly planning decisions, not automatically observed staffing. These data do not supply worker counts by operation, parallel-machine capacity, drying capacity, shift duration or a weekend calendar. Monthly productivity must not be divided by an arbitrarily selected number of workdays.

## Zenodo 18778397 — wooden-furniture operations

Primary sources: [Cabrejo Velazco et al., 2026](https://doi.org/10.1080/23311916.2026.2698337), tables 1, 2, 7 and 8; [published full text](https://www.researchgate.net/publication/410439361_A_hybrid_lean-green-digital_framework_for_sustainability-oriented_operational_improvement_in_furniture_SMEs_integrating_AHP_and_simulation_-_A_case_study_in_Peru); [dataset record 18778397](https://zenodo.org/records/18778397). The article cites the dataset's concept DOI [18778396](https://doi.org/10.5281/zenodo.18778396).

This is a separate Peruvian make-to-order enterprise. Table 1, p. 6, reports **one shift, eight hours per shift and 12 operators in total**.

Table 7 distinguishes a bandsaw, table saw, miter saw and planer; two assembly nail guns; and three painting spray guns. That list does not establish four identical universal machines. Table 2 gives aggregate capacity of 126.16 units/week. Table 8 uses minutes/item: mean drying-stage time is 240.2630 minutes before improvement and 236.6545 after. Those values concern the studied item and technology; they do not establish a universal drying duration for any coating. Neither drying-place count nor batch size follows from that table.

## Calendar conflict in the source workbook

[Raw_Data_for_Replication.xlsx in the published record](https://zenodo.org/api/records/18778397/files/Raw_Data_for_Replication.xlsx/content), sheet `Figure_Data`:

| Measure | Cell | Value |
|---|---|---:|
| Shifts/day | B9 | 1 |
| Hours/shift | C10 | 10 |
| Break, minutes/day | C11 | 50 |
| Available minutes/day | C12 | 550 |
| Days/month | B4 | 24 |
| Capacity, units/week | C19 | 126.16 |

A ten-hour shift minus a 50-minute break is consistent with 550 minutes. However, **the workbook's ten hours conflict with the eight hours in table 1 of the published paper**. The future-state block repeats the calendar in rows 40–43. These alternatives must not be silently mixed.

The user's eight-hour limit can be an explicit scenario condition. The published weekly output from the ten-hour calendar cannot simply be carried over without recalculation. An eight-hour shift alone does not define start time, breaks or working weekdays.

Row 27 lists stage positions: cutting C27=2; assembly G27=2; puttying K27=2; sanding O27=2; painting S27=2; drying W27=0; packing AA27=1. These sum to 11 **positions**, which does not prove 11 separate employees. The paper's 12 total operators cannot automatically be distributed across stages. Zero for drying means no operator position is listed there, not zero drying capacity.

## Original Arena reports

In the published `Model.txt`, nine separate resources `Maquina1`–`Maquina9` have `NumberScheduled=1`. Queue names distinguish the four cutting-device types, two assembly tools and three spray guns. This confirms the simulation's equipment inventory, but not interchangeability or reduction to one `SimPy.Resource(capacity=4)`.

No resource with a confirmed count of physical drying places was found in the reviewed reports. Cells, lines, links, units and SHA-256 hashes are recorded in the [machine-readable audit](CAPACITY-RAW-AUDIT.json). The current reference implementation additionally uses the subsequently reviewed parallel-branch diagram while retaining heterogeneous devices.

## Mendeley 69wsz4p8n9/1

[Original dataset record](https://data.mendeley.com/datasets/69wsz4p8n9/1), DOI 10.17632/69wsz4p8n9.1: Patricia Acosta-Vargas, version 1, 22 June 2020, CC BY 4.0.

The record describes furniture-manufacturing improvement data and DMAIC. Its accessible description does not provide machine inventory, staff by area, shift calendar or drying capacity. Absence from the description does not replace review of the individual source files.

The supplied ZIP files did not contain the original workbook; an attempt to download the original returned HTTP 403. This portion of the audit therefore reviewed the available processed CSV files and metadata. It does not claim that these parameters are absent from every original file.

## Evidence needed before promising a customer date

For the selected workshop profile, confirm each resource's capacity, operation compatibility, workers per operation and shared staff pool, shifts and breaks, transfer/process batch sizes, drying capacity and applicable coating, and current orders/resource occupancy.

The Figshare and Zenodo enterprises must remain distinct profiles. Their staffing, productivity and calendars do not form one observed factory.

Until conflicts and missing values are resolved, present SimPy/ML output as an estimate for the chosen scenario, listing the published evidence and selected conditions. A customer's requested date is a feasibility constraint, not a reason to increase unknown capacity.

## Application changes following the initial audit

Removed the automatic search for “four machines per stage / eight zones of 20 items.” Those numbers were generated scenario inputs, not extracted source values. Unknown capacities became `null` and their form fields were left empty. In the manual actual-workshop profile, a full-order date and commitment require explicit counts, an inventory source and manager confirmation. Values from one studied factory are not assigned to another.

Existing orders and historical JSON reports were preserved. At this initial audit stage, unsupported dates were suppressed from current API responses, including re-confirmation and status changes. The 1000-chair order retained its requested date of 3 February 2027, while feasibility was then unknown. The fitted Random Forest and 3D scene were retained; models were not retrained.

The later, explicitly selected composite research profile restores a conditional forecast for supported chairs using separately attributed evidence. See the current [reference report](REFERENCE-FORECAST-RU.md), rather than interpreting the previous no-date state as the present behavior of that profile.

Other prototype conditions still require evidence for an actual factory: coating holds, construction coefficients, stock/replenishment and the selected eight-hour calendar. Completing an inventory form alone does not establish full-factory forecast accuracy.

Initial audit verification: 47 backend tests, seven ML tests, 40 interface semantic checks and 16 targeted API assertions in an isolated database. The external HTTP suite was skipped without `TEST_API_URL`. Browser checks covered empty capacities, absence of a date or 4/8 proposal, and retention of 3D/training metrics. All ten personal order rows matched the backup after this check. See the later [reference API checks](REFERENCE-API-VERIFICATION.json) and [reference report](REFERENCE-FORECAST-RU.md).
