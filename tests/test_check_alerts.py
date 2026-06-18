from datetime import datetime, timezone
from decimal import Decimal

from alerting.check_alerts import build_alert_message, insert_alerts, send_webhook_alert


def test_build_alert_message_formats_volume_spike():
    event_time = datetime(2026, 6, 18, 5, 0, tzinfo=timezone.utc)

    message = build_alert_message(
        rule_name="volume_spike",
        symbol="BTCUSDT",
        event_time=event_time,
        metric_value=Decimal("2500.1234"),
        threshold_value=Decimal("1000.50"),
    )

    assert message == (
        "BTCUSDT volume spike detected at 2026-06-18 05:00 UTC. "
        "Volume was 2500.12, threshold baseline was 1000.50."
    )


def test_build_alert_message_formats_large_price_move():
    event_time = datetime(2026, 6, 18, 5, 0, tzinfo=timezone.utc)

    message = build_alert_message(
        rule_name="large_24h_price_move",
        symbol="ETHUSDT",
        event_time=event_time,
        metric_value=Decimal("-12.3456"),
        threshold_value=Decimal("10"),
    )

    assert message == (
        "ETHUSDT moved -12.35% over 24h at 2026-06-18 05:00 UTC. "
        "Threshold is 10.00%."
    )


def test_send_webhook_alert_is_noop_without_webhook_url(monkeypatch):
    monkeypatch.delenv("ALERT_WEBHOOK_URL", raising=False)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("requests.post should not be called without ALERT_WEBHOOK_URL")

    monkeypatch.setattr("alerting.check_alerts.requests.post", fail_if_called)

    sent = send_webhook_alert({"message": "test alert"})

    assert sent is False


class FakeCursor:
    def __init__(self, fetch_results):
        self.fetch_results = iter(fetch_results)
        self.executed_params = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, _query, params):
        self.executed_params.append(params)

    def fetchone(self):
        return next(self.fetch_results)


class FakeConnection:
    def __init__(self, cursor):
        self.cursor_instance = cursor
        self.commit_count = 0

    def cursor(self, cursor_factory=None):
        return self.cursor_instance

    def commit(self):
        self.commit_count += 1


def test_insert_alerts_returns_only_new_rows_and_counts_conflicts():
    event_time = datetime(2026, 6, 18, 5, 0, tzinfo=timezone.utc)
    inserted_row = {
        "id": 1,
        "rule_name": "volume_spike",
        "symbol": "BTCUSDT",
        "event_time": event_time,
        "severity": "warning",
        "message": "BTCUSDT volume spike detected.",
        "metric_value": Decimal("2500"),
        "threshold_value": Decimal("1000"),
        "source_model": "public_marts.mart_anomalies",
        "sent_to_webhook": False,
        "created_at": event_time,
    }
    cursor = FakeCursor(fetch_results=[inserted_row, None])
    conn = FakeConnection(cursor)
    alerts = [
        {
            "rule_name": "volume_spike",
            "symbol": "BTCUSDT",
            "event_time": event_time,
            "severity": "warning",
            "metric_value": Decimal("2500"),
            "threshold_value": Decimal("1000"),
            "source_model": "public_marts.mart_anomalies",
        },
        {
            "rule_name": "volume_spike",
            "symbol": "BTCUSDT",
            "event_time": event_time,
            "severity": "warning",
            "metric_value": Decimal("2500"),
            "threshold_value": Decimal("1000"),
            "source_model": "public_marts.mart_anomalies",
        },
    ]

    inserted_alerts, skipped_count = insert_alerts(conn, alerts)

    assert inserted_alerts == [inserted_row]
    assert skipped_count == 1
    assert conn.commit_count == 1
    assert len(cursor.executed_params) == 2
    assert "volume spike detected" in cursor.executed_params[0][4]
