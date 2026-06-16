import json
import os
import time
from datetime import datetime, timezone
from typing import Any

import psycopg2
import requests
from psycopg2.extras import RealDictCursor

COINGECKO_MARKETS_URL = os.getenv(
    "COINGECKO_MARKETS_URL",
    "https://api.coingecko.com/api/v3/coins/markets",
)

COINGECKO_IDS = [
    value.strip()
    for value in os.getenv(
        "COINGECKO_IDS",
        "bitcoin,ethereum,solana,binancecoin,ripple",
    ).split(",")
    if value.strip()
]

VS_CURRENCY = os.getenv("COINGECKO_VS_CURRENCY", "usd")
REQUEST_TIMEOUT_SECONDS = int(os.getenv("COINGECKO_REQUEST_TIMEOUT_SECONDS", "15"))
MAX_RETRIES = int(os.getenv("COINGECKO_MAX_RETRIES", "3"))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_datetime(value: str | None):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def connect_to_postgres():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "crypto_prices"),
        user=os.getenv("POSTGRES_USER", "crypto_user"),
        password=os.getenv("POSTGRES_PASSWORD", "crypto_password"),
    )


def start_pipeline_run(conn) -> int:
    with conn.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            INSERT INTO pipeline_run_log (pipeline_name, run_status, started_at)
            VALUES (%s, %s, %s)
            RETURNING id;
            """,
            ("coingecko_market_ingestion", "started", utc_now()),
        )
        run_id = cursor.fetchone()["id"]

    conn.commit()
    return run_id


def finish_pipeline_run(
    conn,
    run_id: int,
    status: str,
    started_at: datetime,
    rows_inserted: int,
    rows_skipped: int,
    api_response_ms: int,
    error_message: str | None = None,
) -> None:
    finished_at = utc_now()
    duration_seconds = (finished_at - started_at).total_seconds()

    with conn.cursor() as cursor:
        cursor.execute(
            """
            UPDATE pipeline_run_log
            SET
                run_status = %s,
                finished_at = %s,
                duration_seconds = %s,
                rows_inserted = %s,
                rows_skipped = %s,
                api_response_ms = %s,
                error_message = %s
            WHERE id = %s;
            """,
            (
                status,
                finished_at,
                duration_seconds,
                rows_inserted,
                rows_skipped,
                api_response_ms,
                error_message,
                run_id,
            ),
        )

    conn.commit()


def fetch_coin_markets(session: requests.Session) -> tuple[list[dict[str, Any]], int]:
    params = {
        "vs_currency": VS_CURRENCY,
        "ids": ",".join(COINGECKO_IDS),
        "order": "market_cap_desc",
        "per_page": len(COINGECKO_IDS),
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h,7d",
    }

    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            request_started = time.perf_counter()
            response = session.get(
                COINGECKO_MARKETS_URL,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
                headers={"accept": "application/json"},
            )
            elapsed_ms = round((time.perf_counter() - request_started) * 1000)

            if response.status_code == 429:
                raise RuntimeError(f"CoinGecko rate limit response: {response.text[:200]}")

            response.raise_for_status()
            return response.json(), elapsed_ms

        except (requests.RequestException, RuntimeError) as exc:
            last_error = exc
            if attempt == MAX_RETRIES:
                break
            time.sleep(2**attempt)

    raise RuntimeError(f"Failed to fetch CoinGecko markets: {last_error}")


def insert_market_rows(conn, markets: list[dict[str, Any]], ingested_at: datetime) -> int:
    rows_inserted = 0

    with conn.cursor() as cursor:
        for market in markets:
            cursor.execute(
                """
                INSERT INTO raw_coin_markets (
                    coingecko_id,
                    symbol,
                    coin_name,
                    current_price,
                    market_cap,
                    market_cap_rank,
                    fully_diluted_valuation,
                    total_volume,
                    high_24h,
                    low_24h,
                    price_change_24h,
                    price_change_percentage_24h,
                    market_cap_change_24h,
                    market_cap_change_percentage_24h,
                    circulating_supply,
                    total_supply,
                    max_supply,
                    ath,
                    ath_change_percentage,
                    ath_date,
                    atl,
                    atl_change_percentage,
                    atl_date,
                    roi,
                    last_updated,
                    source,
                    ingested_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (coingecko_id, ingested_at) DO NOTHING;
                """,
                (
                    market.get("id"),
                    market.get("symbol"),
                    market.get("name"),
                    market.get("current_price"),
                    market.get("market_cap"),
                    market.get("market_cap_rank"),
                    market.get("fully_diluted_valuation"),
                    market.get("total_volume"),
                    market.get("high_24h"),
                    market.get("low_24h"),
                    market.get("price_change_24h"),
                    market.get("price_change_percentage_24h"),
                    market.get("market_cap_change_24h"),
                    market.get("market_cap_change_percentage_24h"),
                    market.get("circulating_supply"),
                    market.get("total_supply"),
                    market.get("max_supply"),
                    market.get("ath"),
                    market.get("ath_change_percentage"),
                    parse_datetime(market.get("ath_date")),
                    market.get("atl"),
                    market.get("atl_change_percentage"),
                    parse_datetime(market.get("atl_date")),
                    json.dumps(market.get("roi")) if market.get("roi") is not None else None,
                    parse_datetime(market.get("last_updated")),
                    "coingecko",
                    ingested_at,
                ),
            )
            rows_inserted += cursor.rowcount

    conn.commit()
    return rows_inserted


def run_ingestion() -> None:
    started_at = utc_now()
    ingested_at = utc_now()
    rows_seen = 0
    rows_inserted = 0
    api_response_ms = 0

    conn = connect_to_postgres()
    run_id = start_pipeline_run(conn)

    try:
        with requests.Session() as session:
            markets, api_response_ms = fetch_coin_markets(session)

        rows_seen = len(markets)
        rows_inserted = insert_market_rows(conn, markets, ingested_at)
        rows_skipped = rows_seen - rows_inserted

        finish_pipeline_run(
            conn=conn,
            run_id=run_id,
            status="success",
            started_at=started_at,
            rows_inserted=rows_inserted,
            rows_skipped=rows_skipped,
            api_response_ms=api_response_ms,
        )

        print(
            "CoinGecko ingestion complete: "
            f"rows_seen={rows_seen}, "
            f"rows_inserted={rows_inserted}, "
            f"rows_skipped={rows_skipped}, "
            f"api_response_ms={api_response_ms}"
        )

    except Exception as exc:
        finish_pipeline_run(
            conn=conn,
            run_id=run_id,
            status="failed",
            started_at=started_at,
            rows_inserted=rows_inserted,
            rows_skipped=rows_seen - rows_inserted,
            api_response_ms=api_response_ms,
            error_message=str(exc),
        )
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    if not COINGECKO_IDS:
        raise ValueError("No CoinGecko IDs configured.")

    run_ingestion()