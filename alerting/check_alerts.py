import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import psycopg2
import requests
from psycopg2.extras import RealDictCursor

PIPELINE_NAME = "alert_check"
PRICE_CHANGE_THRESHOLD = Decimal(os.getenv("ALERT_PRICE_CHANGE_PCT", "10"))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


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
            (PIPELINE_NAME, "started", utc_now()),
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
                error_message = %s
            WHERE id = %s;
            """,
            (
                status,
                finished_at,
                duration_seconds,
                rows_inserted,
                rows_skipped,
                error_message,
                run_id,
            ),
        )

    conn.commit()


def build_alert_message(
    rule_name: str,
    symbol: str,
    event_time: datetime,
    metric_value: Decimal | float | int | None,
    threshold_value: Decimal | float | int | None,
) -> str:
    if rule_name == "volume_spike":
        return (
            f"{symbol} volume spike detected at {event_time:%Y-%m-%d %H:%M UTC}. "
            f"Volume was {metric_value:.2f}, threshold baseline was {threshold_value:.2f}."
        )

    if rule_name == "large_24h_price_move":
        return (
            f"{symbol} moved {metric_value:.2f}% over 24h at {event_time:%Y-%m-%d %H:%M UTC}. "
            f"Threshold is {threshold_value:.2f}%."
        )

    return f"{rule_name} alert for {symbol} at {event_time:%Y-%m-%d %H:%M UTC}."


def fetch_candidate_alerts(conn) -> list[dict[str, Any]]:
    with conn.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            WITH volume_spikes AS (
                SELECT
                    'volume_spike' AS rule_name,
                    symbol,
                    open_hour AS event_time,
                    'warning' AS severity,
                    volume AS metric_value,
                    avg_volume_7d AS threshold_value,
                    'public_marts.mart_anomalies' AS source_model
                FROM public_marts.mart_anomalies
                WHERE is_volume_spike = true
            ),

            large_price_moves AS (
                SELECT
                    'large_24h_price_move' AS rule_name,
                    symbol,
                    open_hour AS event_time,
                    CASE
                        WHEN ABS(pct_change_24h) >= %(critical_threshold)s THEN 'critical'
                        ELSE 'warning'
                    END AS severity,
                    pct_change_24h AS metric_value,
                    %(price_threshold)s AS threshold_value,
                    'public_marts.mart_coin_metrics' AS source_model
                FROM public_marts.mart_coin_metrics
                WHERE pct_change_24h IS NOT NULL
                  AND ABS(pct_change_24h) >= %(price_threshold)s
            )

            SELECT *
            FROM volume_spikes

            UNION ALL

            SELECT *
            FROM large_price_moves

            ORDER BY event_time DESC, symbol, rule_name;
            """,
            {
                "price_threshold": PRICE_CHANGE_THRESHOLD,
                "critical_threshold": PRICE_CHANGE_THRESHOLD * 2,
            },
        )

        return list(cursor.fetchall())


def insert_alerts(conn, alerts: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    inserted_alerts = []
    skipped_count = 0

    with conn.cursor(cursor_factory=RealDictCursor) as cursor:
        for alert in alerts:
            message = build_alert_message(
                rule_name=alert["rule_name"],
                symbol=alert["symbol"],
                event_time=alert["event_time"],
                metric_value=alert["metric_value"],
                threshold_value=alert["threshold_value"],
            )

            cursor.execute(
                """
                INSERT INTO alert_log (
                    rule_name,
                    symbol,
                    event_time,
                    severity,
                    message,
                    metric_value,
                    threshold_value,
                    source_model
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (rule_name, symbol, event_time) DO NOTHING
                RETURNING
                    id,
                    rule_name,
                    symbol,
                    event_time,
                    severity,
                    message,
                    metric_value,
                    threshold_value,
                    source_model,
                    sent_to_webhook,
                    created_at;
                """,
                (
                    alert["rule_name"],
                    alert["symbol"],
                    alert["event_time"],
                    alert["severity"],
                    message,
                    alert["metric_value"],
                    alert["threshold_value"],
                    alert["source_model"],
                ),
            )

            inserted = cursor.fetchone()

            if inserted:
                inserted_alerts.append(dict(inserted))
            else:
                skipped_count += 1

    conn.commit()
    return inserted_alerts, skipped_count


def send_webhook_alert(alert: dict[str, Any]) -> bool:
    webhook_url = os.getenv("ALERT_WEBHOOK_URL")

    if not webhook_url:
        return False

    response = requests.post(
        webhook_url,
        json={"content": alert["message"]},
        timeout=10,
    )
    response.raise_for_status()
    return True


def mark_webhook_sent(conn, alert_id: int) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            UPDATE alert_log
            SET
                sent_to_webhook = true,
                webhook_sent_at = %s
            WHERE id = %s;
            """,
            (utc_now(), alert_id),
        )

    conn.commit()


def notify_new_alerts(conn, alerts: list[dict[str, Any]]) -> int:
    sent_count = 0

    for alert in alerts:
        sent = send_webhook_alert(alert)
        if sent:
            mark_webhook_sent(conn, alert["id"])
            sent_count += 1

    return sent_count


def run_alert_check() -> None:
    started_at = utc_now()
    conn = connect_to_postgres()
    run_id = start_pipeline_run(conn)

    try:
        candidate_alerts = fetch_candidate_alerts(conn)
        new_alerts, skipped_count = insert_alerts(conn, candidate_alerts)
        sent_count = notify_new_alerts(conn, new_alerts)

        finish_pipeline_run(
            conn=conn,
            run_id=run_id,
            status="success",
            started_at=started_at,
            rows_inserted=len(new_alerts),
            rows_skipped=skipped_count,
        )

        print(
            "Alert check complete: "
            f"candidates={len(candidate_alerts)}, "
            f"new_alerts={len(new_alerts)}, "
            f"skipped={skipped_count}, "
            f"webhook_sent={sent_count}"
        )

    except Exception as exc:
        finish_pipeline_run(
            conn=conn,
            run_id=run_id,
            status="failed",
            started_at=started_at,
            rows_inserted=0,
            rows_skipped=0,
            error_message=str(exc),
        )
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    run_alert_check()