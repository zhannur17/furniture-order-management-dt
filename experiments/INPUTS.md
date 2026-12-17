# Research orders and comparison policies

These experiments cover the [wooden-chair research profile](../data/reference/active-reference-profile.json). Generated orders and emulated outcomes are synthetic. They have no connection to the manager's order database or to the labels used to fit the Random Forest. A replication pairs one input stream and one set of emulator outcomes across all three methods.

## Workload

The clock starts at 09:00 in Almaty on Monday 4 January 2027. Only Monday to Friday, 09:00–17:00, contributes arrival time. The first 20 working days fill the queues. The next 200 orders enter the comparison. Their quantity, finish and dimensions are scenario assumptions.

| Variable | Sampling rule |
|---|---|
| Product and material | Solid wood chair |
| Quantity | Uniform integer from 1 to 6, mean 3.5 |
| Width and depth | Independent uniform choices from 400 to 600 mm in steps of 25 mm |
| Height | Uniform from 750 to 1100 mm in steps of 25 mm |
| Armrests and backrest | Independent equal chances of armrests or none, and a solid or slatted back |
| Finish | 75% painted, 25% raw |
| Minimum hold after tunnel exit | Painted orders have an equal chance of 24 or 48 hours. Raw orders skip coating and drying. |

An [assembly position](../emulator/parameters.json) has 480 minutes per shift. The two positions give 960 minutes. The nominal assembly duration is 35 minutes for 12 component equivalents. The assumed product mix averages 8 + 2 × 0.5 + 4 × 0.5 = 11 equivalents. These inputs give a reference capacity of 960 / (35 × 11/12) ≈ 29.92 chairs per shift, before disruptions.

The generator draws exponential interarrival times in open hours. For nominal load fraction *u*, the arrival rate is *u* × 29.92 / (8 × 3.5) orders per hour, using the unrounded capacity. Loads of 70%, 85% and 95% cross with normal and high disturbance settings to give six scenarios. A finite run can differ from its target. The load label describes offered demand relative to nominal assembly capacity. Actual resource utilization depends on the emulator and the realized orders.

Arrival and item draws come from independent streams derived from the supplied seed. Reusing the seed preserves the order stream across disturbance settings. Changing load with the same seed scales the arrival intervals and preserves the sequence of product choices. A different number of orders may arrive during warm-up. An order key is unique within its scenario and replication.

## B1 — historical lead time

The runner supplies a separate sample of 100 completed orders under the same scenario. The estimate in working days is **ceil(mean(history) × 1.20)**. Only the final result is rounded up. The buffer is configurable for sensitivity checks. B1 cannot see the evaluation outcomes or live queues.

## B2 — static capacity

The order book starts empty for each replication and accepts warm-up and evaluation orders in arrival order. It holds nominal hours *W* at each station. For every elapsed fraction *d* of a weekday shift, the book deducts *d × c* hours once from each station, flooring the remaining hours at zero. Daily capacity *c* equals eight times the smaller of the worker count and device count. Manual stations use the worker count alone.

B2 uses the same predicted operation minutes and [product workload rules](../backend/app/technology.py) as the twin. For active work *h* equals the nominal unit hours times quantity. Starting with *F* = 0, each active station updates **F = max(F, W / c) + h / c**. B2 then books *h* more hours at that station. The example from the [verification plan](../docs/09-verification-plan.md) gives 1, 1.25 and 1.75 shifts, or two working days for an opening-time arrival.

Painted orders reserve one whole 25-minute staffed cycle per group of up to 50 chairs within an order. A cycle that cannot finish before closing moves to the next opening. The final batch then completes the full coating hold outside the tunnel. The hold runs overnight and on weekends, occupies no tunnel capacity and delays packing. Working days count both the acceptance and completion dates. A Friday order packed on Monday takes two working days.

The book allows each station to work down its nominal load from acceptance and pools parallel capacity. It ignores upstream starvation, individual machine speeds, inter-order batching and actual production feedback. These approximations can produce optimistic lead times. The emulator never updates B2's book.

The input tests use the [application schema](../backend/app/schemas.py) and check the calendar, seeds, backlog, hand calculation and drying boundary cases. From the combined project root run `python -m unittest discover -s experiments/tests -p test_inputs.py -v`.
