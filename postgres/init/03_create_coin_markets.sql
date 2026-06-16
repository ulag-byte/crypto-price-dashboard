CREATE TABLE IF NOT EXISTS raw_coin_markets (
    id BIGSERIAL PRIMARY KEY,
    coingecko_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    coin_name TEXT NOT NULL,
    current_price NUMERIC(30, 10),
    market_cap NUMERIC(30, 2),
    market_cap_rank INTEGER,
    fully_diluted_valuation NUMERIC(30, 2),
    total_volume NUMERIC(30, 2),
    high_24h NUMERIC(30, 10),
    low_24h NUMERIC(30, 10),
    price_change_24h NUMERIC(30, 10),
    price_change_percentage_24h NUMERIC(18, 8),
    market_cap_change_24h NUMERIC(30, 2),
    market_cap_change_percentage_24h NUMERIC(18, 8),
    circulating_supply NUMERIC(30, 8),
    total_supply NUMERIC(30, 8),
    max_supply NUMERIC(30, 8),
    ath NUMERIC(30, 10),
    ath_change_percentage NUMERIC(18, 8),
    ath_date TIMESTAMPTZ,
    atl NUMERIC(30, 10),
    atl_change_percentage NUMERIC(18, 8),
    atl_date TIMESTAMPTZ,
    roi JSONB,
    last_updated TIMESTAMPTZ,
    source TEXT NOT NULL DEFAULT 'coingecko',
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT raw_coin_markets_unique_coin_ingested
        UNIQUE (coingecko_id, ingested_at)
);

CREATE INDEX IF NOT EXISTS idx_raw_coin_markets_coingecko_ingested
    ON raw_coin_markets (coingecko_id, ingested_at DESC);

CREATE INDEX IF NOT EXISTS idx_raw_coin_markets_rank
    ON raw_coin_markets (market_cap_rank);