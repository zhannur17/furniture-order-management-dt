# Chair workshop emulators

**Current study.** Use [the external UPC chair workshop](UPC.md) and
`emulator.independent.simulate`. Its equipment, staffing and service times
come from a separate furniture study. The [KS results](ks-upc.json) include
an important mismatch in pooled service variability.

## Historical chair workshop

The experiment runner calls `emulator.factory.simulate(orders, seed=..., disturbance=...)` once for each synthetic order stream. The result for each order contains its material release, stage timestamps for each physical chair, disruption counts and the last packing timestamp. All forecasting methods are scored against this same simulated outcome. The output does not enter model training, the sales database or the manager's production log.

The emulator uses only the Python standard library and the time zone database. It has its own queue implementation, equipment clocks, configuration and random streams. It never imports the backend, fitted model or SimPy. The evaluator can reveal completed events and observed tunnel exits as orders arrive. Future completion and material receipt times remain hidden until scoring.

This is **implementation independence**. Both the emulator and the forecast use information from the same woodworking study and the same composite coating scenario. The comparison tests model behaviour in that scenario. It cannot establish forecast accuracy at an operating factory.

## Inputs and source attribution

The machine-readable settings are in [parameters.json](parameters.json). The source workbook is *Raw data for replication / Data - Hypothesis Test/ Simulation/ VSM* by A. A. Cabrejo Velazco, A. P. Hurtado Erazo and L. Juarez Huiza (2026), [Zenodo 18778397](https://doi.org/10.5281/zenodo.18778397), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The extract records the source workbook SHA-256. We transcribed selected worksheet cells into named fields, split equipment observations by column and added experimental settings. The authors have not endorsed the resulting scenario.

The emulator draws base cycle times from the current-state value stream map, separate from the paired operation-duration rows used to train the regressor. In `Figure_Data`, row 23 gives minutes per unit, row 24 gives changeover minutes per day, row 26 gives quality and row 27 gives operating positions.

| Stage | Column | Base minutes | Changeover minutes/day | Quality | Positions | Machine rows in Simulation_Input_Data |
|---|---|---:|---:|---:|---:|---|
| Cutting | C | 85 | 50 | 0.78 | 2 | 11–14 |
| Assembly | G | 35 | 5 | 0.89 | 2 | 16–17 |
| Puttying | K | 4 | 0 | 0.96 | 2 | Manual |
| Sanding | O | 12 | 5 | 0.90 | 2 | Manual |
| Painting | S | 27 | 7 | 0.98 | 2 | 18–20 |
| Packing | AA | 10 | 0 | 1.00 | 1 | Manual |

Each device has 38 service observations from columns C–AN. The first 19 produce a device speed factor by dividing its mean service time by the mean of the device means at that station. The remaining 19 are reserved for a variability diagnostic within the emulator. Row 15 describes planer preparation. Adding it to every unit would count changeover twice. Station staffing describes positions, with dedicated crews assumed for this experiment.

Two other publications supply the composite coating scenario. [Ancog, *Gender and Technology*, printed page 50](https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf) describes a tunnel taking 50–55 chairs per charge, averaging 25 minutes and requiring one operator. We choose one tunnel and a limit of 50 chairs. [UNIDO, ID/108/Rev.2, printed page 213](https://downloads.unido.org/ot/48/20/4820340/15001-20000_17525.pdf) gives package-dry guidance at 20 °C. The experiment assigns the longer of 24 hours and the order's coating minimum after tunnel exit. These inputs replace the source workshop's original drying operation. The reported source quality for that different operation is excluded. Reference coating conditions and sufficient external holding space are assumptions. Actual inventory, temperature, handling time and compatibility with a given chair design require workshop measurements.

## Scheduling and disturbances

* The line handles solid wood chairs. Raw chairs go through cutting, assembly and packing. Painted chairs also require puttying, sanding, painting and drying before packing. Each chair travels independently. The order finishes when the final chair is packed.
* The calendar uses weekdays from 09:00 to 17:00 in Almaty, without holidays. Each station reserves its changeover interval **once at opening each working day**. This interpretation closes all lanes together during setup. It never charges changeover per job. The setup counter counts one station-day with work, credited to the first scheduled job using it.
* Stages process ready units in FIFO order. The earliest available worker and machine are booked together. An interrupted job resumes across shifts and retains its lane during repair. Each fully booked tunnel cycle must fit in one shift. A charge takes all waiting chairs up to the limit. The first chair is credited with the shared batch count. External holding continues through nights and weekends and releases the tunnel for another charge.
* To share the order specification with the forecast, the independent emulator implements the same engineering workload convention. For width, depth and height in metres, the surface multiplier is `max(0.25, (width × depth + 0.4 × width × height + 0.24 × height) / 8.3)`. It scales cutting and finishing. Packing uses its square root. Assembly uses `(8 + 2 × armrests + 4 × slatted_back) / 12` with binary options. These are uncalibrated engineering proxies. For the generator's dimensions the surface multiplier stays at its floor. At the balanced option mix, nominal assembly capacity is about 29.92 chairs per eight-hour shift before disruptions. This is a demand target, and actual throughput can be lower.
* The [verification plan](../docs/09-verification-plan.md) fixes the normal and high settings. Positive service durations use a mean-one lognormal multiplier with coefficient of variation 0.15 or 0.30. The operating time between failures is exponential with mean 200 or 100 productive hours per cutting, assembly or painting machine. Independent exponential repair durations average 3 or 4.5 working hours. Failure clocks exclude idle hours. The manual stations and the fixed tunnel cycle have no failure process in this experiment.
* The probability of a material delay per order is 5% or 15%. The delay length is an experimental assumption of one, two or three working days with equal probability. We interpret each station's quality fraction as a first-pass yield. On failure, that chair receives one extra service on the same lane with a fresh duration. This caps rework at one repeat per stage. The source does not specify a routing rule for defects.
* The `none` setting turns off daily setup, random variation, rework, failures and material delay for diagnostic comparisons. Machine differences and coating rules remain active. The random streams for material, service variation, quality, failures and repairs are separate. No future arrivals enter the calculation of earlier operations.

## Verification

Run from the repository root with the project's Python dependencies installed.

```bash
python -m unittest discover -s emulator/tests -v
python -m emulator.validation
```

The second command compares relative service-time variation in the normal setting with the reserved 19 observations per device. Each observed duration is divided by its own machine's first-half mean. Within each station the diagnostic pools those ratios and compares them to an equal-sized sample of the emulator's service multipliers. The seed is 20261217. The results are exploratory two-sided Kolmogorov–Smirnov statistics.

| Stage | Values per group | KS distance | Unadjusted p-value |
|---|---:|---:|---:|
| Cutting | 76 | 0.316 | 0.000945 |
| Assembly | 38 | 0.184 | 0.545 |
| Painting | 57 | 0.193 | 0.240 |

The cutting variation differs materially under the chosen normal stress regime. We kept the prespecified variation for the comparison and flag cutting for recalibration. The other two diagnostics provide insufficient evidence to reject equal distributions. The small, rounded observations contain ties, so the continuous-distribution p-values are approximate. The test covers relative equipment variability only. The reserved records come from the same workbook and may also inform the separate forecast profile. Validation of actual order completion requires independent production logs.
