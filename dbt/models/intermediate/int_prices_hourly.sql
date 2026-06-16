WITH prices AS (
    SELECT
        symbol,
        open_hour,
        open_time,
        open_price,
        high_price,
        low_price,
        close_price,
        volume,
        quote_asset_volume,
        number_of_trades
    FROM {{ ref('stg_prices') }}
),

ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY symbol, open_hour
            ORDER BY open_time ASC
        ) AS open_rank,
        ROW_NUMBER() OVER (
            PARTITION BY symbol, open_hour
            ORDER BY open_time DESC
        ) AS close_rank
    FROM prices
),

aggregated AS (
    SELECT
        symbol,
        open_hour,
        MAX(CASE WHEN open_rank = 1 THEN open_price END) AS open_price,
        MAX(high_price) AS high_price,
        MIN(low_price) AS low_price,
        MAX(CASE WHEN close_rank = 1 THEN close_price END) AS close_price,
        SUM(volume) AS volume,
        SUM(quote_asset_volume) AS quote_asset_volume,
        SUM(number_of_trades) AS number_of_trades,
        COUNT(*) AS candle_count
    FROM ranked
    GROUP BY
        symbol,
        open_hour
)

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
FROM aggregated