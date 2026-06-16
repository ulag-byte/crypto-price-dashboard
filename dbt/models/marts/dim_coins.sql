WITH latest_markets AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY coingecko_id
            ORDER BY ingested_at DESC
        ) AS row_num
    FROM {{ ref('stg_coin_markets') }}
),

coin_mapping AS (
    SELECT
        symbol,
        base_asset,
        coingecko_id,
        coin_name AS mapped_coin_name
    FROM {{ ref('coin_mapping') }}
)

SELECT
    coin_mapping.symbol,
    coin_mapping.base_asset,
    coin_mapping.coingecko_id,
    COALESCE(latest_markets.coin_name, coin_mapping.mapped_coin_name) AS coin_name,
    latest_markets.market_cap AS coingecko_market_cap,
    latest_markets.market_cap_rank AS coingecko_market_cap_rank,
    latest_markets.circulating_supply,
    latest_markets.total_supply,
    latest_markets.max_supply,
    latest_markets.ath,
    latest_markets.ath_change_percentage,
    latest_markets.ath_date,
    latest_markets.atl,
    latest_markets.atl_change_percentage,
    latest_markets.atl_date,
    latest_markets.last_updated AS coingecko_last_updated,
    latest_markets.ingested_at AS coingecko_ingested_at
FROM coin_mapping
LEFT JOIN latest_markets
    ON coin_mapping.coingecko_id = latest_markets.coingecko_id
    AND latest_markets.row_num = 1