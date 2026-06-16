from datetime import datetime, timezone

from ingestion.ingest_binance_prices import ms_to_utc_datetime, parse_closed_klines


def test_ms_to_utc_datetime_converts_milliseconds_to_utc_datetime():
    result = ms_to_utc_datetime(0)

    assert result == datetime(1970, 1, 1, tzinfo=timezone.utc)


def test_parse_closed_klines_maps_binance_kline_fields():
    kline = [
        1710000000000,  # open time
        "100.00",       # open
        "110.00",       # high
        "90.00",        # low
        "105.00",       # close
        "123.45",       # volume
        1710000899999,  # close time
        "12962.25",     # quote asset volume
        42,             # number of trades
        "60.00",        # taker buy base volume
        "6300.00",      # taker buy quote volume
        "0",            # unused
    ]

    rows = parse_closed_klines("BTCUSDT", [kline])

    assert len(rows) == 1

    row = rows[0]

    assert row[0] == "BTCUSDT"
    assert row[1] == "15m"
    assert row[2] == ms_to_utc_datetime(1710000000000)
    assert row[3] == ms_to_utc_datetime(1710000899999)
    assert row[4] == "100.00"
    assert row[5] == "110.00"
    assert row[6] == "90.00"
    assert row[7] == "105.00"
    assert row[8] == "123.45"
    assert row[9] == "12962.25"
    assert row[10] == 42
    assert row[11] == "60.00"
    assert row[12] == "6300.00"
    assert row[13] == "binance"


def test_parse_closed_klines_drops_unclosed_current_candle(monkeypatch):
    current_time_ms = 1710000500000

    monkeypatch.setattr(
        "ingestion.ingest_binance_prices.time.time",
        lambda: current_time_ms / 1000,
    )

    unclosed_kline = [
        1710000000000,
        "100.00",
        "110.00",
        "90.00",
        "105.00",
        "123.45",
        1710000899999,  # closes after current_time_ms
        "12962.25",
        42,
        "60.00",
        "6300.00",
        "0",
    ]

    rows = parse_closed_klines("BTCUSDT", [unclosed_kline])

    assert rows == []