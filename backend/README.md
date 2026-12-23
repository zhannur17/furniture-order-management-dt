# Furniture order API

The DIP-19 backend stores showroom orders and their delivery estimates in PostgreSQL. A manager can estimate an order, choose a commitment date, and follow the order through production.

The initial estimator uses synthetic station times. This version has no dependency on the later digital twin or trained models. The schema reserves an optional JSONB document for future production records. On startup, existing rows without a document retain SQL NULL.

To start the showroom interface with the API, use the [full-stack instructions](../README.md#run-the-showroom-locally) from the repository root.

## Run with Docker Compose

Run this command from the directory containing `compose.yaml` (the repository's `backend/` directory or the extracted backend ZIP).

```sh
docker compose up --build -d --wait
```

Open [Swagger UI](http://127.0.0.1:8000/docs) to try the endpoints. [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) describes their request and response models. [Health](http://127.0.0.1:8000/health) checks the connection to PostgreSQL. To use a different local port, set `API_PORT` before running Compose.

The development stack exposes the API on the loopback interface and keeps PostgreSQL on its internal network. Order data lives in a named volume. Stop the stack with `docker compose down` and use the same project name and directory when starting it again to reuse that volume.

## Try one order in Swagger

1. Open `POST /orders/estimate`, select **Try it out**, and use the example wardrobe. Set `requested_date` to a future date. Set `compare` to `true` to include the two baseline dates. Execute the request and copy the returned `order_id`.
2. Open `POST /orders` and send the following confirmation. Replace the ID with the one you just copied and choose the date you can promise.

   ```json
   {
     "order_id": "ORD-2027-0001",
     "committed_date": "2099-01-15"
   }
   ```

3. Open `GET /orders/{order_id}` with the same ID to read the saved estimate and commitment. `GET /orders?status=confirmed` lists confirmed orders.
4. Send `{"status": "in_production"}` to `PATCH /orders/{order_id}/status` to start production. Send `{"status": "completed"}` when the work finishes.

## Endpoints

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/catalog/products` | List supported furniture types, dimensions, materials, finishes and options. |
| POST | `/orders/estimate` | Validate the order, compute a delivery range and store it with status `estimated`. |
| POST | `/orders` | Confirm an estimate with `order_id` and `committed_date`, or save a draft with the order fields and `"status": "draft"`. |
| GET | `/orders` | List summaries. Supports `status`, `sort`, `offset` and `limit`. |
| GET | `/orders/{order_id}` | Retrieve the customer, items, stored estimate and order dates. |
| PUT | `/orders/{order_id}` | Replace the editable order fields and generate a fresh estimate. A previously confirmed order needs a new confirmation. |
| PATCH | `/orders/{order_id}/status` | Move a confirmed order into production, then to completion. |
| GET | `/factory/status` | Show workload across the six stations using confirmed and in-production orders. |
| GET | `/health` | Check that the API can query its database. |

New requested and committed dates must be later than the current UTC date. A material shortage returns HTTP 409 with the shortage details. Set `allow_backorder` on an estimate to include the simulated delivery wait. Editing an in-production or completed order also returns 409. Invalid order fields return 422 with field-level messages.

The prototype uses 200 simulation runs with seed 42. The three dates are the 5th, 50th and 95th percentiles of simulated completion dates. The probability is the share of runs finishing by the requested date. Each of the six stations has an eight-hour working day. The workload and material reservations come from open production commitments. Completing an order releases its reservations in the demo stock pool.

The comparison uses synthetic inputs from the showroom prototype. B1 uses a sample of lead times plus a two-day buffer. B2 assumes 70% planned utilization over ten working days. These figures support demonstrations. The independent factory emulator and research experiments are separate project components. The browser mockup in the main repository uses its own in-memory data.

## Run with Python and PostgreSQL

Use Python 3.12 and a PostgreSQL database owned by the application user. Replace the sample connection URL with your database details. The application creates its tables on first start.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export DATABASE_URL='postgresql+psycopg://furniture:furniture@127.0.0.1:5432/furniture'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Run the integration tests

The tests exercise a running server over HTTP and write sample orders. The commands below use a separate Compose project, database volume and port. Run them here with Python 3.12 available on the host.

```sh
API_PORT=18019 docker compose -p dip19-test up --build -d --wait
TEST_API_URL=http://127.0.0.1:18019 python3.12 -m unittest discover -s tests -v
docker compose -p dip19-test down
```
