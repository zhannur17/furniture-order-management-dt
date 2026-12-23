# Review entry point

Start with the [commission checks](docs/19-commission-checks.md), the [current study](experiments/V4.md) and the [per-author handoff](docs/21-team-handoff.md).

The current implementation and launch instructions are in [README.md](README.md). The working forecast is documented in [REFERENCE-FORECAST-RU.md](REFERENCE-FORECAST-RU.md).

The current [catalog forecast](docs/17-catalog-planning.md) combines fitted Random Forest operation times and 200 SimPy trials. The manager sees the P80 date. The 3D workshop can display the selected route or recorded stage events.

## Capacity and applicability

The [source audit](CAPACITY-SOURCE-AUDIT-RU.md) and [raw cells/hashes](CAPACITY-RAW-AUDIT.json) explain why the former automatic choice of four identical machines and eight drying zones was removed.

A manually documented actual-workshop profile still requires explicit inventory before it can return a date. Separately, the user can activate the published **composite wooden-chair research profile**, whose sources and selected conditions are stated explicitly. It does not establish the inventory of the user's factory or prove full-order accuracy.

The [initial archive review](docs/12-review-and-decisions-ru.md) is retained as a historical record. Its earlier list of missing ML, 3D and stage tracking describes the supplied archive before later implementation.

## Run and check

Use the complete repository and follow README for the Windows preview or:

```sh
docker compose up --build -d --wait
```

From `backend/`, run:

```sh
python -m unittest discover -s tests -v
```

External HTTP integration tests need a separate disposable test database and `TEST_API_URL`. Program tests and source attribution do not replace an independent evaluation of completion-date error on real factory orders.
