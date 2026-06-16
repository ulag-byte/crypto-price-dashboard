WITH metrics AS (
    SELECT
        symbol,
        open_hour,
        close_price,
        volume,
        moving_avg_7d,
        pct_change_24h
    FROM {{ ref('mart_coin_metrics') }}
),

volume_baseline AS (
    SELECT
        symbol,
        open_hour,
        close_price,
        volume,
        moving_avg_7d,
        pct_change_24h,

        AVG(volume) OVER (
            PARTITION BY symbol
            ORDER BY open_hour
            ROWS BETWEEN 167 PRECEDING AND 1 PRECEDING
        ) AS avg_volume_7d
    FROM metrics
),

flagged AS (
    SELECT
        symbol,
        open_hour,
        close_price,
        volume,
        avg_volume_7d,
        moving_avg_7d,
        pct_change_24h,

        CASE
            WHEN avg_volume_7d IS NULL THEN false
            WHEN avg_volume_7d = 0 THEN false
            WHEN volume >= avg_volume_7d * 2 THEN true
            ELSE false
        END AS is_volume_spike
    FROM volume_baseline
)

SELECT
    symbol,
    open_hour,
    close_price,
    volume,
    avg_volume_7d,
    moving_avg_7d,
    pct_change_24h,
    is_volume_spike
FROM flagged
WHERE is_volume_spike = true