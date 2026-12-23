# Docker verification · 18 December 2026

The combined application was tested on Docker Desktop with WSL2, Linux x86-64, Docker Engine 29.10.2, Compose 5.8.1 and PostgreSQL 17.12. The API image ran Python 3.12.16, scikit-learn 1.7.2 and SimPy 4.1.1 as UID 10001. The source included the separate team handoff. A backend branch alone lacks the fitted model, reference data and manager interface.

## Order and persistence checks

Use a new Compose project and unused loopback ports for test orders. The checks below used an empty PostgreSQL database and an unconfigured workshop. Keep personal orders out of the test project.

1. Start the services with `docker compose up --build -d --wait`. Verify the web, API and database health checks with `docker compose ps`. Check the manager page, OpenAPI schema, catalog and Three.js modules through the web port.
2. Activate the wooden-chair reference profile as described in the [launch guide](../README.md). Estimate 1,000 painted solid wood chairs, each 450 × 650 × 700 mm (width × height × depth), with a solid back, armrests and a 48-hour coating hold. Confirm the test order and record the returned order, forecast and workshop profile.
3. Run `docker compose up -d --force-recreate --wait db api web` in that same test project. Compare the container IDs, read the order through the API and query the corresponding `furniture_orders` row. Keep both named volumes.

| Check | Observed result |
|---|---|
| Manager and model | Ten catalog categories, matching operation model SHA-256 and a single SimPy schedule |
| Production route | 8,000 events for 1,000 units including painting, a tunnel cycle, a separate hold of at least 48 hours each and final packing |
| Staffing | Work segments fell within 09:00–17:00 on weekdays. The maximum per worker per day was 8 hours |
| Dates for this test only | With an empty queue on 18 December 2026, the last packing operation finished on 1 February 2027 in the schedule. The test customer requested 3 February, which was recorded as the commitment |
| Persistence | All three container IDs changed. The confirmed order, commitment, canonical forecast hash and profile hash survived recreation |
| Navigation | The initial image returned 404 at `/ml/`. The corrected image served a read-only report with all seven operations and the two aggregate error values. The web health check now probes this page and the proxied API |
| Integration suite | All seven HTTP tests passed using the API image, a separate empty PostgreSQL database and the explicit test inventory |

The date depends on the start time, queue, supplied materials, available holding space and selected reference workshop. The exercise tested integration and persistence. Accuracy on real full orders remains unverified.

## Research profile

The [research commands](../experiments/README.md) ran in the isolated experiments container. The short audit checked 96 orders and 288 paired forecasts. The full audit checked six scenarios, 30 replications per scenario, 36,000 synthetic outcomes and 108,000 paired forecasts. Eight non-timing CSV files matched the Windows run byte for byte. The two JSON files matched after line-ending normalization. Timing files were excluded.

The separate DIP-24 generator reproduced all four CSV files and the manifest byte for byte, including 10,500 training rows, 2,250 validation rows and 2,250 test rows. This run verified data preparation and left fitted weights unchanged. See the [study results](14-experiment-results.md) for the performance and limitations of the forecasts.
