CREATE TABLE IF NOT EXISTS raw_prices (
    id BIGSERIAL PRIMARY KEY,
    symbol TEXT NOT NULL,
    interval TEXT NOT NULL,
    open_time TIMESTAMPTZ NOT NULL,
    close_time TIMESTAMPTZ NOT NULL,
    open_price NUMERIC(20, 8) NOT NULL,
    high_price NUMERIC(20, 8) NOT NULL,
    low_price NUMERIC(20, 8) NOT NULL,
    close_price NUMERIC(20, 8) NOT NULL,
    volume NUMERIC(30, 8) NOT NULL,
    quote_asset_volume NUMERIC(30, 8),
    number_of_trades INTEGER,
    taker_buy_base_volume NUMERIC(30, 8),
    taker_buy_quote_volume NUMERIC(30, 8),
    source TEXT NOT NULL DEFAULT 'binance',
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT raw_prices_unique_symbol_interval_open_time
        UNIQUE (symbol, interval, open_time),

    CONSTRAINT raw_prices_positive_prices
        CHECK (
            open_price > 0
            AND high_price > 0
            AND low_price > 0
            AND close_price > 0
        ),

    CONSTRAINT raw_prices_non_negative_volume
        CHECK (volume >= 0)
);

CREATE INDEX IF NOT EXISTS idx_raw_prices_symbol_open_time
    ON raw_prices (symbol, open_time);

CREATE INDEX IF NOT EXISTS idx_raw_prices_ingested_at
    ON raw_prices (ingested_at);


CREATE TABLE IF NOT EXISTS pipeline_run_log (
    id BIGSERIAL PRIMARY KEY,
    pipeline_name TEXT NOT NULL,
    run_status TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    duration_seconds NUMERIC(12, 3),
    rows_inserted INTEGER DEFAULT 0,
    rows_skipped INTEGER DEFAULT 0,
    api_response_ms INTEGER,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT pipeline_run_log_valid_status
        CHECK (run_status IN ('started', 'success', 'failed'))
);

CREATE INDEX IF NOT EXISTS idx_pipeline_run_log_started_at
    ON pipeline_run_log (started_at);

CREATE INDEX IF NOT EXISTS idx_pipeline_run_log_pipeline_status
    ON pipeline_run_log (pipeline_name, run_status);