import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import psycopg2
import requests
from psycopg2.extras import RealDictCursor


BINANCE_KLINES_URL = os.getenv(
    "BINANCE_KLINES_URL",
    "https://api.binance.com/api/v3/klines",
)

SYMBOLS = [
    symbol.strip().upper()
    for symbol in os.getenv(
        "BINANCE_SYMBOLS",
        "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT",
    ).split(",")
    if symbol.strip()
]

INTERVAL = os.getenv("BINANCE_INTERVAL", "15m")
BACKFILL_DAYS = int(os.getenv("BACKFILL_DAYS", "30"))
REQUEST_LIMIT = int(os.getenv("BINANCE_BACKFILL_LIMIT", "1000"))
REQUEST_TIMEOUT_SECONDS = int(os.getenv("BINANCE_REQUEST_TIMEOUT_SECONDS", "10"))
MAX_RETRIES = int(os.getenv("BINANCE_MAX_RETRIES", "3"))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def dt_to_ms(value: datetime) -> int:
    return int(value.timestamp() * 1000)


def ms_to_utc_datetime(timestamp_ms: int) -> datetime:
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)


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
            ("binance_price_backfill", "started", utc_now()),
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


def fetch_klines(
    session: requests.Session,
    symbol: str,
    start_ms: int,
    end_ms: int,
) -> tuple[list[list[Any]], int]:
    params = {
        "symbol": symbol,
        "interval": INTERVAL,
        "startTime": start_ms,
        "endTime": end_ms,
        "limit": REQUEST_LIMIT,
    }

    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            request_started = time.perf_counter()
            response = session.get(
                BINANCE_KLINES_URL,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            elapsed_ms = round((time.perf_counter() - request_started) * 1000)

            if response.status_code in (418, 429):
                raise RuntimeError(
                    f"Binance rate limit response for {symbol}: "
                    f"{response.status_code} {response.text[:200]}"
                )

            response.raise_for_status()
            return response.json(), elapsed_ms

        except (requests.RequestException, RuntimeError) as exc:
            last_error = exc
            if attempt == MAX_RETRIES:
                break
            time.sleep(2**attempt)

    raise RuntimeError(f"Failed to fetch klines for {symbol}: {last_error}")


def parse_closed_klines(symbol: str, klines: list[list[Any]]) -> list[tuple[Any, ...]]:
    current_time_ms = int(time.time() * 1000)
    rows = []

    for kline in klines:
        open_time_ms = int(kline[0])
        close_time_ms = int(kline[6])

        if close_time_ms > current_time_ms:
            continue

        rows.append(
            (
                symbol,
                INTERVAL,
                ms_to_utc_datetime(open_time_ms),
                ms_to_utc_datetime(close_time_ms),
                kline[1],
                kline[2],
                kline[3],
                kline[4],
                kline[5],
                kline[7],
                int(kline[8]),
                kline[9],
                kline[10],
                "binance",
            )
        )

    return rows


def insert_price_rows(conn, rows: list[tuple[Any, ...]]) -> int:
    rows_inserted = 0

    with conn.cursor() as cursor:
        for row in rows:
            cursor.execute(
                """
                INSERT INTO raw_prices (
                    symbol,
                    interval,
                    open_time,
                    close_time,
                    open_price,
                    high_price,
                    low_price,
                    close_price,
                    volume,
                    quote_asset_volume,
                    number_of_trades,
                    taker_buy_base_volume,
                    taker_buy_quote_volume,
                    source
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (symbol, interval, open_time) DO NOTHING;
                """,
                row,
            )
            rows_inserted += cursor.rowcount

    conn.commit()
    return rows_inserted


def backfill_symbol(
    conn,
    session: requests.Session,
    symbol: str,
    start_ms: int,
    end_ms: int,
) -> tuple[int, int, int]:
    rows_seen = 0
    rows_inserted = 0
    api_response_ms = 0
    next_start_ms = start_ms

    while next_start_ms < end_ms:
        klines, elapsed_ms = fetch_klines(
            session=session,
            symbol=symbol,
            start_ms=next_start_ms,
            end_ms=end_ms,
        )
        api_response_ms += elapsed_ms

        if not klines:
            break

        rows = parse_closed_klines(symbol, klines)
        rows_seen += len(rows)
        rows_inserted += insert_price_rows(conn, rows)

        last_open_time_ms = int(klines[-1][0])
        next_start_ms = last_open_time_ms + 1

        print(
            f"{symbol}: fetched={len(klines)}, "
            f"rows_seen={rows_seen}, rows_inserted={rows_inserted}"
        )

        if len(klines) < REQUEST_LIMIT:
            break

        time.sleep(0.2)

    rows_skipped = rows_seen - rows_inserted
    return rows_seen, rows_inserted, rows_skipped, api_response_ms


def run_backfill() -> None:
    started_at = utc_now()
    end_time = started_at
    start_time = end_time - timedelta(days=BACKFILL_DAYS)

    start_ms = dt_to_ms(start_time)
    end_ms = dt_to_ms(end_time)

    total_rows_seen = 0
    total_rows_inserted = 0
    total_api_response_ms = 0

    conn = connect_to_postgres()
    run_id = start_pipeline_run(conn)

    try:
        with requests.Session() as session:
            for symbol in SYMBOLS:
                rows_seen, rows_inserted, rows_skipped, api_response_ms = backfill_symbol(
                    conn=conn,
                    session=session,
                    symbol=symbol,
                    start_ms=start_ms,
                    end_ms=end_ms,
                )

                total_rows_seen += rows_seen
                total_rows_inserted += rows_inserted
                total_api_response_ms += api_response_ms

                print(
                    f"{symbol} complete: rows_seen={rows_seen}, "
                    f"rows_inserted={rows_inserted}, rows_skipped={rows_skipped}"
                )

        total_rows_skipped = total_rows_seen - total_rows_inserted

        finish_pipeline_run(
            conn=conn,
            run_id=run_id,
            status="success",
            started_at=started_at,
            rows_inserted=total_rows_inserted,
            rows_skipped=total_rows_skipped,
            api_response_ms=total_api_response_ms,
        )

        print(
            "Backfill complete: "
            f"days={BACKFILL_DAYS}, "
            f"symbols={len(SYMBOLS)}, "
            f"rows_seen={total_rows_seen}, "
            f"rows_inserted={total_rows_inserted}, "
            f"rows_skipped={total_rows_skipped}, "
            f"api_response_ms={total_api_response_ms}"
        )

    except Exception as exc:
        finish_pipeline_run(
            conn=conn,
            run_id=run_id,
            status="failed",
            started_at=started_at,
            rows_inserted=total_rows_inserted,
            rows_skipped=total_rows_seen - total_rows_inserted,
            api_response_ms=total_api_response_ms,
            error_message=str(exc),
        )
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    if not SYMBOLS:
        raise ValueError("No Binance symbols configured.")

    run_backfill()