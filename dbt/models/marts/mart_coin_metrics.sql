WITH hourly AS (
    SELECT
        symbol,
        open_hour,
        open_price,
        high_price,
        low_price,
        close_price,
        volume,
        quote_asset_volume,
        number_of_trades,
        candle_count
    FROM {{ ref('int_prices_hourly') }}
),

coin_metadata AS (
    SELECT
        symbol,
        coin_name,
        coingecko_id,
        coingecko_market_cap_rank,
        circulating_supply,
        total_supply,
        max_supply,
        ath,
        coingecko_last_updated
    FROM {{ ref('dim_coins') }}
),

metrics AS (
    SELECT
        symbol,
        open_hour,
        open_price,
        high_price,
        low_price,
        close_price,
        volume,
        quote_asset_volume,
        number_of_trades,
        candle_count,

        LAG(close_price, 1) OVER (
            PARTITION BY symbol
            ORDER BY open_hour
        ) AS previous_hour_close,

        LAG(close_price, 24) OVER (
            PARTITION BY symbol
            ORDER BY open_hour
        ) AS close_24h_ago,

        AVG(close_price) OVER (
            PARTITION BY symbol
            ORDER BY open_hour
            ROWS BETWEEN 167 PRECEDING AND CURRENT ROW
        ) AS moving_avg_7d,

        RANK() OVER (
            PARTITION BY open_hour
            ORDER BY volume DESC
        ) AS volume_rank
    FROM hourly
),

enriched AS (
    SELECT
        metrics.symbol,
        coin_metadata.coin_name,
        coin_metadata.coingecko_id,
        metrics.open_hour,
        metrics.open_price,
        metrics.high_price,
        metrics.low_price,
        metrics.close_price,
        metrics.previous_hour_close,
        metrics.close_24h_ago,

        CASE
            WHEN metrics.close_24h_ago IS NULL OR metrics.close_24h_ago = 0 THEN NULL
            ELSE ROUND(
                ((metrics.close_price - metrics.close_24h_ago) / metrics.close_24h_ago) * 100,
                4
            )
        END AS pct_change_24h,

        metrics.moving_avg_7d,
        metrics.volume,
        metrics.quote_asset_volume,
        metrics.number_of_trades,
        metrics.volume_rank,
        metrics.candle_count,

        coin_metadata.coingecko_market_cap_rank,
        coin_metadata.circulating_supply,
        coin_metadata.total_supply,
        coin_metadata.max_supply,
        coin_metadata.ath,
        coin_metadata.coingecko_last_updated,

        CASE
            WHEN coin_metadata.circulating_supply IS NULL THEN NULL
            ELSE metrics.close_price * coin_metadata.circulating_supply
        END AS computed_market_cap
    FROM metrics
    LEFT JOIN coin_metadata
        ON metrics.symbol = coin_metadata.symbol
)

SELECT
    symbol,
    coin_name,
    coingecko_id,
    open_hour,
    open_price,
    high_price,
    low_price,
    close_price,
    previous_hour_close,
    close_24h_ago,
    pct_change_24h,
    moving_avg_7d,
    volume,
    quote_asset_volume,
    number_of_trades,
    volume_rank,
    candle_count,
    coingecko_market_cap_rank,
    circulating_supply,
    total_supply,
    max_supply,
    ath,
    coingecko_last_updated,
    computed_market_cap,

    RANK() OVER (
        PARTITION BY open_hour
        ORDER BY computed_market_cap DESC NULLS LAST
    ) AS computed_market_cap_rank
FROM enriched
