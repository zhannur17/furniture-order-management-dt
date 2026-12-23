# Working forecast for the wooden-chair research workshop

English version; the legacy filename is retained for compatibility.
Updated 17 December 2026. Local example: [1000-chair order](http://127.0.0.1:8010/#order/ORD-2026-0010).

The current manager forecast uses Random Forest operation durations in 200 SimPy trials. The P80 recommendation comes from the 160th completion in ascending order. See [the catalog forecast and timing checks](docs/17-catalog-planning.md).

## Published inputs and their sources

| Component | Confirmed published information | Source |
|---|---|---|
| Cutting | Four distinct devices in separate parallel branches; 38 time observations per device | [Zenodo 18778397](https://zenodo.org/records/18778397), `Simulation_Input_Data!A3`, rows 11–14 and embedded diagram |
| Assembly | Two nail guns with separate measurements | Same workbook, `A4`, rows 16–17 |
| Painting | Three spray guns with separate measurements | Same workbook, `A5`, rows 19–21 |
| Worker positions | Cutting/assembly/puttying/sanding/painting/packing: 2/2/2/2/2/1 | `Figure_Data!C27/G27/K27/O27/S27/AA27`; these are positions, not evidence of 11 separate people |
| Drying technology | 50–55 dining chairs per charge, mean cycle 25 minutes, one operator | [PIDS/FPRDI](https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf), printed p. 50 / PDF p. 67 |
| Ready for packing | Approximately 24 hours for cellulose/catalyst lacquer at 20°C; coating and film thickness matter | [UNIDO, 1989](https://downloads.unido.org/ot/48/20/4820340/15001-20000_17525.pdf), printed p. 213 / PDF p. 211 |

The lower published tunnel capacity, 50 chairs, is selected. A longer coating minimum already configured on an order is retained: order ORD-2026-0010 uses 48 hours.

Review of the workbook's embedded diagram clarified the earlier audit: the four cutting devices are shown as parallel branches. Their measured durations differ, so they are not modeled as four identical fast machines. Physical machine counts for manual stages are unknown and are not substituted with invented quantities; those stages are constrained by published worker positions.

## Explicit conditions of the composite profile

This is a **separate virtual research workshop assembled from multiple sources**. No complete observation set for one factory containing all these parameters was found. The Zenodo factory is not claimed to own the FPRDI tunnel.

- One tunnel is a selected scenario configuration, not a measured installation count at the Zenodo factory.
- An eight-hour Monday–Friday 09:00–17:00 calendar is selected to satisfy the user's constraint. The Zenodo article reports eight hours while its workbook reports ten; the contradiction is not resolved by assumption. The forecast uses the normal breakdown assumptions from the evaluation plan. Public holidays and leave require a workshop calendar.
- Device dispatch and normalization of relative durations are model rules. They are not new observations or training labels.
- Materials are assumed available at forecast start. Demonstration stock quantities and invented replenishment dates are not used by this profile.
- The tunnel accepts a shared batch of up to 50 available chairs, without an arbitrary delay to fill all places. Actual scheduled batches can therefore be small. Every cycle reserves one operator within the shift.
- After tunnel exit, a full hold of at least 24 hours at 20°C follows, or the order's longer minimum. This hold does not occupy the tunnel.
- **External holding capacity is unknown.** The simulation reports the required peak simultaneous occupancy; the date is conditional on that space being available. This output must not be described as measured workshop capacity. Additional loading/unloading times have not been measured and are not replaced with arbitrary minutes.
- Stage positions are interpreted as separate worker pools. Individual availability and sharing workers between stages require measurements.
- The chair tunnel applies to solid-wood chairs with the selected lacquer. Other coated products use ambient space. The schedule reports the peak space needed across orders.

Legacy workshop orders are neither deleted nor moved automatically. This profile has a separate queue containing only orders confirmed with the same `profile_id`. If the application switches back to a documented actual-workshop configuration, research-profile orders are excluded from that queue as well.

## Historical single-schedule example from 17 December

For the existing **1000-chair order requested for 3 February 2027**, retaining its original dimensions, options and 48-hour hold, the calculation at verification time returned **1 February 2027**. Warm calculation time was approximately **0.22 seconds**. All 1000 chairs have a final packing operation. The schedule requires external holding space for **69 chairs simultaneously** at peak. That is a conditional space requirement, not 69 measured factory places.

The requested date, order items and all other nine orders were preserved. No customer date was automatically confirmed. Calculated schedule events were not recorded as actual production events.

## Training, publication rights and checks

The previously fitted `RandomForestRegressor` is used: 231 paired measurements became 462 observations. The new capacities configure SimPy's physical constraints rather than creating fictitious training examples. Model weights were not retrained. The duration model does not outperform the simple baseline overall on its holdout evaluation; completion-date accuracy on an operating factory is unconfirmed. Product-geometry coefficients also remain prototype rules.

Zenodo is CC BY 4.0. UNIDO permits credited quotation/reprint. PIDS is `All rights reserved`: the project includes a small factual summary and a source link, not the full PDF, and does not present it as an openly licensed training dataset. Capacity and coating sources are not merged into a table of “real orders.”

The preparation run passed 69 backend checks, 74 interface semantic checks and 24 targeted API assertions. The external HTTP suite requiring `TEST_API_URL` was skipped; targeted API checks used isolated SQLite. See [API verification](REFERENCE-API-VERIFICATION.json) and [local-order result](REFERENCE-LIVE-VERIFICATION.json). These checks establish program behavior, not forecast accuracy.

Detailed provenance: [equipment and positions](data/reference/zenodo-capacity-evidence.json), [dryer and coating](data/reference/drying-equipment-evidence.json), [reference-profile specification](data/reference/active-reference-profile.json), and [other source candidates](REAL-CAPACITY-CANDIDATES.md).
