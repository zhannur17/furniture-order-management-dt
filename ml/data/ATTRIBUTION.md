# Training data attribution

## Per-unit baseline cycles in the reference workshop

The live reference workshop uses only `before_minutes_per_unit` from `lead_time_pairs.csv` for its full-cycle Random Forest. These 231 values match the original workbook, `Lead_Time_Paired Data!B21:AH27`. The current-state map in `Figure_Data` gives daily changeover minutes in row 24 and total break minutes in C11. The application transfers those allowances to the chosen eight-hour shift. The time of day is a model policy. The [paper](https://doi.org/10.1080/23311916.2026.2698337) separates waiting between stages from the cycles, so the simulator schedules waiting once.

Run `python train_cycle.py` from this directory. The equipment forest below supplies relative device factors only. The older before/after model remains available for custom inventories and historical comparisons. The live reference model never trains on requested dates, simulated completion dates or postings.

`lead_time_pairs.csv`: Alberto A. Cabrejo Velazco (2026), Data - Hypothesis Test/ Simulation/ VSM, Zenodo, DOI https://doi.org/10.5281/zenodo.18778397. CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ . Derived from the paired lead-time table previously extracted for this project. Original source preserved in the earlier project archive. Changes here: reshape before/after measurements into separate regression observations; no cross-stage observations are presented as real complete orders. No endorsement by the source author is implied.

`order_paths.csv`: derived from Abdelrahman Elsaraf (@engamohammed), Production timing, Kaggle, version 14, updated 2024-04-27, https://www.kaggle.com/datasets/engamohammed/production-timing . Publisher declares CC0: Public Domain, https://creativecommons.org/publicdomain/zero/1.0/ . Source: data actual time work 2023.csv. Changes: grouping by production ID, normalized item and sales order; retain candidate machining/painting/packing paths with consistent chronology and stable identifiers. Training further excludes internal MAN records. Origin as factory observations is the publisher's declaration, not an independent factory audit.

## Equipment service times

`equipment_minutes.csv` is derived from [Raw_Data_for_Replication.xlsx](https://zenodo.org/api/records/18778397/files/Raw_Data_for_Replication.xlsx/content), Cabrejo Velazco, A. A., Hurtado Erazo, A. P. and Juarez Huiza, L. (2026), [Data - Hypothesis Test/ Simulation/ VSM](https://doi.org/10.5281/zenodo.18778397), Zenodo, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No endorsement is implied.

The extraction reshapes 38 service times in minutes per machine from `Simulation_Input_Data!C11:AN14` (cutting), `C16:AN17` (assembly) and `C18:AN20` (painting). It normalizes machine IDs and retains the exact source cell and column index for every value. Row 10 describes arrivals. Row 15 describes planer setup (TSUP4 in the embedded process diagram and Table 7 of the [study](https://doi.org/10.1080/23311916.2026.2698337)). Both rows are excluded. The service times carry no product or customer order labels. Using one source job as a proxy for one chair is a transfer assumption.

From `ml/`, run `python train_equipment.py --workbook Raw_Data_for_Replication.xlsx` to verify the workbook hash and rebuild the CSV and model. Run `python train_equipment.py` for an offline refit using the CSV and existing stage model for the historical diagnostic. The held-out columns measure prediction error for known machines only.

Other data from Figshare, Mendeley and IKEA were not used to fit these artifacts. No synthetic completed-order targets or simulated labels were added. Each source retains its own license.
