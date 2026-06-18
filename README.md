# Crypto Price Dashboard

[![CI](https://github.com/ulag-byte/crypto-price-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/ulag-byte/crypto-price-dashboard/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Postgres](https://img.shields.io/badge/Postgres-16-4169E1?logo=postgresql&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-1.9-FF694B?logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-2.10-017CEE?logo=apacheairflow&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

An end-to-end, containerized data engineering project that ingests public market
data from **Binance** and **CoinGecko**, stores it in Postgres, transforms it
with **dbt**, orchestrates everything with **Airflow**, detects anomalies, raises
alerts, and serves a polished **Streamlit + Plotly** dashboard.

The project is intentionally built like a small production-style platform:
ingestion is idempotent, transformations are layered and tested, every scheduled
run is logged for observability, alerts are deduplicated, and the dashboard reads
exclusively from curated mart tables rather than raw source data.

## Features

- **Two data sources** – 15-minute Binance OHLCV candles plus CoinGecko market
  metadata (supply, market cap, ATH).
- **Live computed market cap** – `Binance price × CoinGecko circulating supply`,
  with a CoinMarketCap-style ranking.
- **Layered dbt models** – staging → intermediate → marts, with data-quality
  tests enforced in CI and after every scheduled build.
- **Idempotent ingestion** – `ON CONFLICT DO NOTHING` upserts make every run and
  backfill safe to re-execute.
- **Pipeline observability** – every ingestion, backfill, and alert run is
  recorded in `pipeline_run_log` (status, rows, duration, API latency, errors).
- **Anomaly alerting** – volume spikes and large 24h price moves are written to
  an `alert_log` with `(rule, symbol, event_time)` deduplication, with an
  optional outbound webhook.
- **Modern dashboard** – three switchable themes, a market-overview table with
  per-coin sparklines, Binance-style candlestick charts, anomaly and alert
  panels, and timestamps localized to a configurable timezone.
- **Tested & linted** – `pytest` + `ruff` run on every push via GitHub Actions.

## Architecture

```text
   Binance public API                      CoinGecko API
           |                                     |
           v                                     v
 ingest / backfill (Python)          ingest_coingecko_markets (Python)
           |                                     |
           v                                     v
 ============================  Postgres  ============================
   public.raw_prices                    public.raw_coin_markets
   public.pipeline_run_log              public.alert_log
 ===================================================================
           |
           v
   dbt models (layered + tested)
     staging      -> stg_prices, stg_coin_markets
     intermediate -> int_prices_hourly
     marts        -> dim_coins, mart_coin_metrics, mart_anomalies
           |
           +--------------------------+
           v                          v
   Alert check (Python)        Streamlit + Plotly dashboard
   -> public.alert_log         -> reads mart tables + logs

Airflow orchestrates two DAGs:
  crypto_price_pipeline   (every 15 min): ingest -> dbt_run -> dbt_test -> check_alerts
  coingecko_market_pipeline (hourly):     ingest -> dbt_run -> dbt_test  (market models)
```

## Tech Stack

- **Docker Compose** – local orchestration of all services
- **Postgres 16** – raw, transformed, and operational data
- **Python 3.12** – Binance/CoinGecko ingestion, backfill, and alert checks
- **dbt (Postgres)** – layered transformations and data tests
- **Apache Airflow** – scheduling and task orchestration
- **Streamlit + Plotly** – interactive dashboard
- **pytest + ruff + GitHub Actions** – tests, linting, and CI

## Project Structure

```text
.
|-- airflow/
|   `-- Dockerfile                       # Airflow image (+ dbt, requests, psycopg2)
|-- dags/
|   |-- crypto_price_pipeline.py         # Binance ingest -> dbt -> tests -> alerts
|   `-- coingecko_market_pipeline.py     # CoinGecko ingest -> market dbt models
|-- ingestion/
|   |-- ingest_binance_prices.py         # latest closed candles
|   |-- backfill_binance_prices.py       # historical candles (paginated)
|   |-- ingest_coingecko_markets.py      # market cap / supply metadata
|   `-- requirements.txt
|-- alerting/
|   `-- check_alerts.py                  # rule evaluation + dedup + optional webhook
|-- dbt/
|   |-- dbt_project.yml
|   |-- packages.yml                     # dbt_utils
|   |-- profiles.yml
|   |-- seeds/
|   |   `-- coin_mapping.csv             # Binance symbol -> CoinGecko id
|   |-- models/
|   |   |-- staging/                     # stg_prices, stg_coin_markets
|   |   |-- intermediate/                # int_prices_hourly
|   |   `-- marts/                       # dim_coins, mart_coin_metrics, mart_anomalies
|   `-- tests/generic/                   # is_positive, is_non_negative
|-- postgres/
|   `-- init/                            # schema bootstrap SQL (raw, markets, alerts)
|-- streamlit_app/
|   `-- app.py                           # dashboard
|-- tests/                               # pytest (ingestion + alerting)
|-- .github/workflows/ci.yml             # ruff + pytest
|-- docker-compose.yml
|-- Makefile
|-- .env.example
`-- README.md
```

## Prerequisites

- Docker Desktop
- Docker Compose
- GNU Make (optional, for the shortcut commands)
- Git

No local Python, Airflow, dbt, Postgres, or Streamlit installation is required —
everything runs inside containers.

## Setup

1. Copy the example environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Review `.env` and adjust ports, credentials, or symbols if needed.

3. Start the stack:

   ```powershell
   make up
   ```

4. On first run, initialize Airflow:

   ```powershell
   docker compose run --rm airflow-init
   docker compose up -d airflow-webserver airflow-scheduler streamlit
   ```

5. Install dbt packages (only needed once, or when `dbt/packages.yml` changes):

   ```powershell
   docker compose run --rm dbt deps --profiles-dir .
   ```

6. (Optional) Seed historical data so the charts and 24h metrics are populated:

   ```powershell
   make backfill
   ```

Then enable the DAGs in the Airflow UI to begin scheduled runs.

## Services

| Service   | URL / Connection        |
| --------- | ----------------------- |
| Airflow   | http://localhost:8080   |
| Streamlit | http://localhost:8501   |
| Postgres  | localhost:5432          |

Default local credentials (override in `.env`):

```text
Airflow:  admin / admin
Postgres: crypto_user / crypto_password  (database: crypto_prices)
```

## Make Commands

```powershell
make up        # Start long-running services
make down      # Stop containers without deleting data
make ps        # Show container status
make logs      # Follow Docker Compose logs
make restart   # Restart the stack
make ingest    # Run the latest-candle Binance ingestion once
make backfill  # Backfill historical Binance candles
```

> Avoid `docker compose down -v` unless you intentionally want to delete the
> local Postgres volume and all stored data.

## Pipelines

Two Airflow DAGs orchestrate the platform.

### `crypto_price_pipeline` — every 15 minutes

```text
ingest_prices -> dbt_run -> dbt_test -> check_alerts
```

Fetches recent closed Binance candles, loads new rows into Postgres, rebuilds the
dbt models, runs data-quality tests, and evaluates alert rules.

### `coingecko_market_pipeline` — hourly

```text
ingest_coin_markets -> dbt_run (market models) -> dbt_test (market models)
```

Refreshes market-cap and supply metadata from CoinGecko on a slower cadence and
rebuilds the affected models (`stg_coin_markets`, `dim_coins`, `mart_coin_metrics`,
`mart_anomalies`).

> `dbt deps` is intentionally **not** part of the scheduled DAGs. It belongs to
> setup/build time and should be run only when `dbt/packages.yml` changes.

## Data Model

### Source / operational tables (`public`)

- **`raw_prices`** — one row per Binance OHLCV candle; unique key
  `(symbol, interval, open_time)`; idempotent via `ON CONFLICT DO NOTHING`.
- **`raw_coin_markets`** — CoinGecko market snapshots (price, market cap, supply,
  ATH/ATL); unique key `(coingecko_id, ingested_at)`.
- **`pipeline_run_log`** — run-level observability for ingestion, backfill, and
  alert jobs (status, rows inserted/skipped, duration, API time, errors).
- **`alert_log`** — fired alerts with `(rule_name, symbol, event_time)`
  deduplication and webhook-delivery tracking.

### dbt models

| Layer        | Model                       | Materialization | Description                                                            |
| ------------ | --------------------------- | --------------- | ---------------------------------------------------------------------- |
| staging      | `stg_prices`                | view            | Cleaned Binance candles, with derived `open_hour` / `open_date`.       |
| staging      | `stg_coin_markets`          | view            | Cleaned CoinGecko market metadata.                                     |
| intermediate | `int_prices_hourly`         | view            | Hourly OHLCV aggregates rolled up from 15-minute candles.              |
| marts        | `dim_coins`                 | table           | Latest CoinGecko supply/metadata joined to Binance symbols.            |
| marts        | `mart_coin_metrics`         | table           | Dashboard metrics: 24h change, 7d moving average, volume rank, and live computed market cap + rank. |
| marts        | `mart_anomalies`            | table           | Volume-spike flags based on the trailing 7-day hourly volume baseline. |

A dbt **seed** (`coin_mapping.csv`) maps Binance symbols to CoinGecko ids.

## Alerting

The alert check ([`alerting/check_alerts.py`](alerting/check_alerts.py)) runs at the
end of the Binance DAG and evaluates two rules against the marts:

- **`volume_spike`** — flagged rows from `mart_anomalies`.
- **`large_24h_price_move`** — `|pct_change_24h| ≥ ALERT_PRICE_CHANGE_PCT`
  (default 10%), escalated to `critical` at 2× the threshold.

Each candidate is inserted into `alert_log` with `ON CONFLICT DO NOTHING`, so a
given `(rule, symbol, event_time)` only ever fires once. New alerts appear in the
dashboard's **Recent Alerts** panel. If `ALERT_WEBHOOK_URL` is set, each new alert
is also POSTed to that webhook (Discord/Slack-compatible JSON payload); otherwise
alerts are stored in the database only.

## Data Quality & Testing

- **dbt tests** — not-null, uniqueness, accepted values (source/interval),
  positive prices, non-negative volume, positive supply/market cap, and
  duplicate detection via `dbt_utils`. Run manually:

  ```powershell
  docker compose run --rm dbt test --profiles-dir .
  ```

- **Python tests** — `pytest` covers ingestion parsing (closed-candle handling,
  field mapping) and alert message/dedup logic:

  ```powershell
  python -m pytest
  ```

- **CI** — [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs `ruff` and
  `pytest` on every push and pull request.

## Dashboard

The Streamlit app reads from mart tables and operational logs. It includes:

- **Three switchable themes** (Midnight Neon, Graphite Minimal, Daylight Glass).
- **KPI bar** — tracked coins, total market cap, 24h trades, active volume spikes.
- **Freshness & status pills** — time since the last successful run and latest candle.
- **Market overview table** — CoinMarketCap-style ranking by computed market cap,
  with smart price formatting, color-coded 24h change, and per-coin sparklines.
- **Coin detail** — Binance-style candlestick + volume chart with a 7-day moving
  average, plus an indexed multi-coin comparison view.
- **Volume spike anomalies** and **Recent alerts** panels.
- **Pipeline run history** for operational visibility.
- **Localized timestamps** — all times are shown in a configurable local timezone
  (`DASHBOARD_TZ`, default `Europe/Riga`) while data is stored in UTC.

Open it at http://localhost:8501.

## Configuration

Configured via `.env` (see `.env.example`). Key variables:

| Variable                  | Default                                     | Description                                         |
| ------------------------- | ------------------------------------------- | --------------------------------------------------- |
| `POSTGRES_USER` / `_PASSWORD` / `_DB` / `_PORT` | `crypto_user` / `crypto_password` / `crypto_prices` / `5432` | Postgres connection.       |
| `AIRFLOW_UID` / `AIRFLOW_PORT` | `50000` / `8080`                       | Airflow runtime user and web port.                  |
| `STREAMLIT_PORT`          | `8501`                                      | Dashboard port.                                     |
| `BINANCE_SYMBOLS`         | `BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT`   | Symbols to ingest.                                  |
| `BINANCE_INTERVAL`        | `15m`                                       | Candle interval.                                    |
| `BACKFILL_DAYS`           | `30`                                        | History range for `make backfill`.                  |
| `ALERT_PRICE_CHANGE_PCT`  | `10`                                        | 24h % move threshold for price alerts.              |
| `ALERT_WEBHOOK_URL`       | _(empty)_                                   | Optional outbound webhook for new alerts.           |

Additional optional overrides with built-in defaults (add to `.env` to change):
`DASHBOARD_TZ` (default `Europe/Riga`) and `COINGECKO_IDS`
(default `bitcoin,ethereum,solana,binancecoin,ripple`).

## Development Notes

- `.env` is git-ignored because it holds local credentials; `.env.example` is the
  committed template.
- Generated/runtime artifacts are ignored: `dbt/target/`, `dbt/dbt_packages/`,
  `dbt/logs/`, and Airflow logs under `logs/`.
- The scheduled runtime path stays focused on data work
  (`ingest -> dbt run -> dbt test -> alerts`); dependency installation belongs to
  setup/build time, not every scheduled run.
- All timestamps are stored in UTC; timezone conversion happens only at the
  dashboard presentation layer.

## Possible Future Work

- Technical-indicator models (RSI, MACD, Bollinger Bands) and panels.
- Outbound alert delivery to Telegram/Discord with retry handling.
- Incremental dbt materializations for the marts as history grows.
- Running `dbt build` against an ephemeral Postgres in CI.

## License

Released under the [MIT License](LICENSE).
