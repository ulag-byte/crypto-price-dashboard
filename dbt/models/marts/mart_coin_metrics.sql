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
)

SELECT
    symbol,
    open_hour,
    open_price,
    high_price,
    low_price,
    close_price,
    previous_hour_close,
    close_24h_ago,

    CASE
        WHEN close_24h_ago IS NULL OR close_24h_ago = 0 THEN NULL
        ELSE ROUND(((close_price - close_24h_ago) / close_24h_ago) * 100, 4)
    END AS pct_change_24h,

    moving_avg_7d,
    volume,
    quote_asset_volume,
    number_of_trades,
    volume_rank,
    candle_count
FROM metrics