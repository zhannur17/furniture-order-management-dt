# DIP-25 · External chair workshop for the current paired study

The research question is how well the current estimate transfers to an independently specified workshop. The experiment passes the same synthetic order stream to all methods and scores them against one simulated outcome per order. **An emulator outcome is a scenario label.** It provides no observed factory completion date and never enters the Random Forest training set.

The entry point is `emulator.independent.simulate(orders, seed=..., disturbance=...)`. Its inputs are [the workshop profile](upc_chairs.json), the orders and the experiment seed. It uses a readiness heap and seven separate resource clocks. It imports no forecast code, SimPy, Zenodo parameters, fitted model or forecast output. The previous [emulator](factory.py) remains available to reproduce the historical runs.

## Which numbers come from the factory?

The main source is [Valenzuela Leandro & Castro Chara (2024), Universidad Peruana de Ciencias Aplicadas](https://hdl.handle.net/10757/673182). It reports on La Casa del Buen Maestro in Lima, a wooden chair manufacturer. The study documents the existing process and a subsequent improvement. This implementation fixes the **existing process** before evaluating the forecasts. Printed page numbers below correspond to PDF pages 14 numbers later in the [downloaded edition](https://repositorioacademico.upc.edu.pe/server/api/core/bitstreams/ec5b2a51-9c35-591e-8a3a-604455dc82e6/content).

| Source | Field used | Interpretation |
|---|---|---|
| p. 48, Fig. 29 | 786 minutes lost across eight late receipts | Mean delay of 98.25 working minutes, applied only to orders selected for a shortage. |
| p. 49, Table 12 | Eight hours less one hour of lunch and 30 minutes of daily preparation | Each production day allows 390 productive minutes. |
| pp. 54–56, Fig. 32 and Table 14 | 229.1 min per chair, including 27 min of handling and 130.4 min of drying | Unit test reconciles the individual movements, waits and active times before the experimental hold and packing extension. |
| pp. 160–161, Table 58 and p. 205, Appendix 9 | Seven operators with four machine positions and three manual positions | The circular saw operator handles straight cutting and tenoning. The band saw operator handles mortising and curved cutting. |
| pp. 203–204, Appendix 8 | 12 timed observations for each of nine tasks and separate standard minutes | 108 observed values support a variability diagnostic. Published standards determine the simulated service means. |
| p. 205, Appendix 10 | Recorded equipment outages | The study confirms failures occur. The protocol defines the stress levels separately. |

The one circular saw requires 53.6 + 0.4 minutes per chair. Its nominal capacity is 390 / 54 = **7.22 chairs per shift** before disruption and queues. Every chair revisits the saw. Re-entry, transfer delays and priority by readiness can reduce the realized throughput. No order duration has been fitted to a desired number of days. The source's roughly 14-day figure for 100 units on p. 176 concerns a different operating calendar and a monthly capacity calculation.

### Adaptation and licensing

The UPC record identifies [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The translated numerical extract in [upc_chairs.json](upc_chairs.json) carries that attribution, the same license and the SHA-256 of the consulted PDF. We grouped the activities, transcribed Appendix 8 and added experiment settings. Reuse of the adapted UPC data must retain the attribution, noncommercial and share-alike conditions. The two supporting studies below contribute aggregate facts with citations only. Their full texts, figures and datasets are excluded.

## How the scenario differs from an observed order

* **Clock.** The published 390 productive minutes are placed at 09:30–13:00 and 14:00–17:00 Almaty time. Setup occupies 09:00–09:30 for the whole plant. All lanes suspend active work across lunch and closures. The five-day week and project [Kazakhstan holiday calendar](../backend/app/work_calendar.py) provide a common comparison clock in 2026–2027. The external study used 26 working days per month. Only weekends close outside the supplied period. The lunar holiday in 2027 and exceptional swaps remain unresolved in the project calendar.
* **Chair definition.** The source documents one chair design. The emulator varies quantity, coating route and minimum hold. It has no measured multipliers for dimensions, back shape or armrests. The ten product categories in the sales interface have no claim to validation against this single family.
* **Stations.** Four machine operators perform straightening, sawing, mortising and edge rounding. The other three positions cover fit inspection, assembly and finishing. Each lane admits one chair at a time. The published movements consume working time on the route without reserving a separate transport resource. All three manual positions and all four machine positions are finite. Overlap of transfers is an assumption. The same finishing operator also handles the packing extension.
* **Coating and waiting.** A coated chair follows the two-coat varnish example as a proxy for the painted order. The trace groups initial abrasion and filler under `puttying` and final abrasion under `sanding`. Glue, filler and the two short waits from Fig. 32 run unattended. After both coats, an additional air-drying hold follows the order's explicit minimum (24 or 48 hours in the generator). The wait spans nights, holidays and weekends without consuming a worker. The reference tunnel is absent here. Holding space is assumed sufficient. Raw chairs omit the finishing cycle and retain glue drying and packing.
* **Defects.** [Nur Irawan, 2023, Tables 4.1–4.2](https://repository.unissula.ac.id/33041/1/Teknik%20Industri_31601900059_fullpdf.pdf) records 21 defects among 134 chairs at CV Halilintar Perkasa. We use 12 shape or crack cases as assembly repeats, seven surface cases as sanding repeats and two colour cases as final coat repeats. Each chair draws a single category. An applicable task repeats once on the same lane. This is a transfer assumption. The original workshop's repair duration and scrap policy are unknown.
* **Packing.** UPC ends at transfer to storage. An [interview about packing at PT Wonojati Wijoyo, Chapter IV, PDF p. 35](https://etheses.iainkediri.ac.id/17240/5/20401091_Bab%20IV.pdf#page=35) reports 90–100 or more simple chairs or tables per day. We take 90 as a scenario input and normalize it to the local shift, giving 390 / 90 = 4.33 minutes per unit. This is a throughput proxy. The site, shift, crew and packaging design differ. The last packed unit determines the order timestamp.
* **Disruptions.** The [verification plan](../docs/09-verification-plan.md) specifies normal and high stresses. Active service multipliers are mean-one lognormal with CV 0.15 or 0.30. Time to failure is exponential with a mean of 200 or 100 productive machine hours. Repairs take an exponential 3 or 4.5 working hours on average. A shortage delays 5% or 15% of orders in expectation. The diagnostic mode `none` keeps the daily schedule and turns off random variation, failure, shortage and rework. These settings describe the experiment. They are not fitted vendor probabilities.

## Checks and reproducibility

From the project root run the following commands.

```bash
python -m unittest discover -s emulator/tests -v
python -m emulator.validate_upc
```

The tests cover the source timing reconciliation, lunch and holidays, traces and final packing, shared equipment re-entry, absence of double booking, disruption counts, repeatability, invalid inputs and [saved diagnostic values](ks-upc.json).

For each operation, the first six samples establish a reference mean. Divide each of samples 7–12 by this reference and compare those six ratios with 10,000 draws from the normal service model. Finishing combines five independent service draws weighted by their standard minutes. The two-sided Kolmogorov–Smirnov comparison uses seed 20261223 and Holm adjustment across nine operations.

| Operation | KS distance | Raw p | Holm p |
|---|---:|---:|---:|
| Straightening | 0.360 | 0.336 | 1.000 |
| Straight cutting | 0.337 | 0.410 | 1.000 |
| Mortising | 0.358 | 0.341 | 1.000 |
| Tenoning | 0.263 | 0.716 | 1.000 |
| Fit inspection | 0.314 | 0.496 | 1.000 |
| Curved cutting | 0.459 | 0.112 | 0.787 |
| Edge rounding | 0.532 | 0.041 | 0.372 |
| Assembly | 0.474 | 0.093 | 0.743 |
| Finishing | 0.286 | 0.615 | 1.000 |

**No single operation rejects at 5% after adjustment. The pooled diagnostic flags a mismatch.** Pooling 54 ratios gives D = 0.259 and unadjusted p ≈ 0.00109. Simulated variability exceeds the observed CV for all nine tasks. Rounding, possible dependence, six observations per task and estimated reference means limit the interpretation. The production means use the published standards, which already summarize the twelve original samples. Only the relative variability check separates the two halves. The protocol keeps CV = 0.15 in the normal scenario. The results do not establish empirical calibration of lead times or P80 coverage for customer orders.
