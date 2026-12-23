# Sylva Twin local preview

This file retains its historical name for compatibility. Use the [integration guide](docs/21-team-handoff.md) to assemble both contributors' changes. The standalone DIP-19 prototype contains only the initial workflow. The instructions below apply to the full application.

## Advisor site on Windows

1. Start Docker Desktop and wait for the engine to be ready.
2. Run `START-ADVISOR.cmd` from the combined project. The launcher checks for the model, the digital twin, the results and the catalog. It starts a local PostgreSQL server, the API and the web client.
3. Open the [order list](http://127.0.0.1:8090/#orders), [model metrics](http://127.0.0.1:8090/ml/), [study](http://127.0.0.1:8090/defense/) or [API](http://127.0.0.1:8091/docs).

The demonstration uses a separate Compose project. On an empty database the API estimates three orders with the current model. A restart keeps saved orders, previously quoted dates and recorded stages. The launcher does not import the old SQL example orders.

## Interpreting an estimate

The manager sees a single P80 packing date based on 200 SimPy trials with fitted operation times. The catalog provides ten sets of product options. The research workshop uses a composite inventory, with a batch tunnel for eligible coated chairs and a separate hold after coating. The simulation is conditional on the work calendar, material information and queue at quotation. A date from an earlier version stays in that order's history.

Use the [commission checks](docs/19-commission-checks.md) for examples and limits. The study evaluates small chair orders against an independent emulator. Real customer accuracy remains to be verified.

## Other launch options

The [README](README.md) explains the SQLite preview on port 8010 and the standard Docker stack on port 8080. Their data stores are separate. Keep personal data, selected factory profiles and database files out of source control.
