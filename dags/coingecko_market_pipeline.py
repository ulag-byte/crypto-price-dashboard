from datetime import datetime, timedelta

from airflow.operators.bash import BashOperator

from airflow import DAG

default_args = {
    "owner": "kyryl",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


with DAG(
    dag_id="coingecko_market_pipeline",
    description="Ingest CoinGecko market metadata and refresh coin dimension models.",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule_interval="@hourly",
    catchup=False,
    max_active_runs=1,
    tags=["crypto", "coingecko", "dbt"],
) as dag:
    ingest_coin_markets = BashOperator(
        task_id="ingest_coin_markets",
        bash_command="python /opt/airflow/ingestion/ingest_coingecko_markets.py",
    )

    dbt_run_coin_markets = BashOperator(
        task_id="dbt_run_coin_markets",
        bash_command=(
            "cd /opt/airflow/dbt && "
            "dbt run --profiles-dir . "
            "--select stg_coin_markets dim_coins mart_coin_metrics mart_anomalies "
            "--log-path /tmp/dbt_logs "
            "--target-path /tmp/dbt_target"
        ),
    )

    dbt_test_coin_markets = BashOperator(
        task_id="dbt_test_coin_markets",
        bash_command=(
            "cd /opt/airflow/dbt && "
            "dbt test --profiles-dir . "
            "--select stg_coin_markets dim_coins mart_coin_metrics mart_anomalies "
            "--log-path /tmp/dbt_logs "
            "--target-path /tmp/dbt_target"
        ),
    )

    ingest_coin_markets >> dbt_run_coin_markets >> dbt_test_coin_markets
