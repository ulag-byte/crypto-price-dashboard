WITH source AS (
    SELECT
        id,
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
        source AS data_source,
        ingested_at
    FROM public.raw_prices
)

SELECT
    id AS raw_price_id,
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
    data_source,
    ingested_at,
    DATE_TRUNC('hour', open_time) AS open_hour,
    DATE(open_time) AS open_date
FROM source