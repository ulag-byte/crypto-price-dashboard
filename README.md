# Crypto Price Dashboard

A Dockerized data engineering project that ingests public Binance OHLCV data,
stores raw candles in Postgres, transforms them with dbt, orchestrates the
pipeline with Airflow, and serves analytics through a Streamlit dashboard.

The project is intentionally built like a small production-style pipeline:
raw ingestion is idempotent, transformations are layered, data quality tests run
after every scheduled build, and the dashboard reads from curated mart tables
instead of raw source data.

## Architecture

```text
Binance public API
        |
        v
Python ingestion + backfill scripts
        |
        v
Postgres
  - public.raw_prices
  - public.pipeline_run_log
        |
        v
dbt models
  - staging.stg_prices
  - intermediate.int_prices_hourly
  - marts.mart_coin_metrics
  - marts.mart_anomalies
        |
        v
Streamlit dashboard

Airflow orchestrates:
ingest_prices -> dbt_run -> dbt_test
```

## Tech Stack

- **Docker Compose** for local orchestration
- **Postgres 16** for raw and transformed data
- **Python** for Binance ingestion and historical backfill
- **dbt Postgres** for transformations and data tests
- **Apache Airflow** for scheduling and task orchestration
- **Streamlit + Plotly** for the dashboard
- **DBeaver / psql** optional for database inspection

## Project Structure

```text
.
|-- airflow/
|   `-- Dockerfile
|-- dags/
|   `-- crypto_price_pipeline.py
|-- dbt/
|   |-- dbt_project.yml
|   |-- packages.yml
|   |-- profiles.yml
|   |-- models/
|   |   |-- staging/
|   |   |-- intermediate/
|   |   `-- marts/
|   `-- tests/
|       `-- generic/
|-- ingestion/
|   |-- ingest_binance_prices.py
|   |-- backfill_binance_prices.py
|   `-- requirements.txt
|-- postgres/
|   `-- init/
|-- streamlit_app/
|   `-- app.py
|-- docker-compose.yml
|-- Makefile
|-- .env.example
`-- README.md
```

## Prerequisites

- Docker Desktop
- Docker Compose
- GNU Make
- Git

No local Airflow, dbt, Postgres, or Streamlit installation is required. Those
run inside containers.

## Setup

1. Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

2. Review `.env` and adjust ports or credentials if needed.

3. Build/start the services:

```powershell
make up
```

4. If this is the first run, initialize Airflow:

```powershell
docker compose run --rm airflow-init
docker compose up -d airflow-webserver airflow-scheduler streamlit
```

5. Install dbt packages:

```powershell
docker compose run --rm dbt deps --profiles-dir .
```

## Services

| Service | URL / Connection |
| --- | --- |
| Airflow | http://localhost:8080 |
| Streamlit | http://localhost:8501 |
| Postgres | localhost:5432 |

Default local credentials:

```text
Airflow: admin / admin
Postgres database: crypto_prices
Postgres user: crypto_user
Postgres password: crypto_password
```

## Make Commands

```powershell
make up        # Start long-running services
make down      # Stop containers without deleting data
make ps        # Show container status
make logs      # Follow Docker Compose logs
make restart   # Restart the stack
make ingest    # Run the latest-candle ingestion once
make backfill  # Backfill historical Binance candles
```

Do not use `docker compose down -v` unless you intentionally want to delete the
local Postgres volume and all stored data.

## Pipeline

The Airflow DAG is defined in:

```text
dags/crypto_price_pipeline.py
```

It runs:

```text
ingest_prices -> dbt_run -> dbt_test
```

The DAG is scheduled every 15 minutes. It fetches recent Binance candles, loads
new rows into Postgres, rebuilds dbt models, and runs dbt tests.

`dbt deps` is intentionally not part of the scheduled DAG. It should be run only
when `dbt/packages.yml` changes:

```powershell
docker compose run --rm dbt deps --profiles-dir .
```

## Data Model

### Raw

- `public.raw_prices`
  - one row per Binance OHLCV candle
  - unique key: `(symbol, interval, open_time)`
  - uses `ON CONFLICT DO NOTHING` for idempotent retries/backfills

- `public.pipeline_run_log`
  - tracks ingestion/backfill status, inserted/skipped rows, duration, API time,
    and errors

### dbt Models

- `public_staging.stg_prices`
  - cleaned staging view over raw Binance candles

- `public_intermediate.int_prices_hourly`
  - hourly OHLCV aggregates from 15-minute candles

- `public_marts.mart_coin_metrics`
  - dashboard-ready hourly metrics, including 24h change, moving average, and
    volume rank

- `public_marts.mart_anomalies`
  - volume spike flags based on recent historical volume

## Data Quality

The dbt project includes tests for:

- not-null fields
- unique raw candle identifiers
- accepted values for source/interval
- positive prices
- non-negative volume
- duplicate detection using `dbt_utils`

Run manually:

```powershell
docker compose run --rm dbt test --profiles-dir .
```

## Historical Backfill

The backfill script loads historical 15-minute Binance candles:

```powershell
make backfill
```

By default, it backfills the last 30 days for:

```text
BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT
```

The script is safe to rerun because inserts are idempotent.

## Dashboard

The Streamlit app reads from mart tables and pipeline metadata. It includes:

- freshness indicator
- latest pipeline status
- market overview table
- 24h volume and trades
- indexed price comparison
- candlestick detail view
- volume spike anomalies
- recent pipeline run history

Open it at:

```text
http://localhost:8501
```

## Development Notes

- `.env` is ignored because it contains local credentials.
- Use `.env.example` as the committed template.
- dbt generated files are ignored:
  - `dbt/target/`
  - `dbt/dbt_packages/`
  - `dbt/logs/`
- Airflow runtime logs are ignored under `logs/`.
- The scheduled runtime path should stay focused on data work:

```text
ingest -> dbt run -> dbt test
```

Dependency installation belongs to setup/build time, not every scheduled run.
