from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator


default_args = {
    "owner": "kyryl",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


with DAG(
    dag_id="crypto_price_pipeline",
    description="Ingest Binance crypto prices and transform them with dbt.",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule_interval="*/15 * * * *",
    catchup=False,
    max_active_runs=1,
    tags=["crypto", "binance", "dbt"],
) as dag:

    ingest_prices = BashOperator(
        task_id="ingest_prices",
        bash_command="python /opt/airflow/ingestion/ingest_binance_prices.py",
    )

    # dbt_deps = BashOperator(
    #     task_id="dbt_deps",
    #     bash_command="cd /opt/airflow/dbt && dbt deps --profiles-dir . --log-path /tmp/dbt_logs",
    # )

    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=(
            "cd /opt/airflow/dbt && "
            "dbt run --profiles-dir . "
            "--log-path /tmp/dbt_logs "
            "--target-path /tmp/dbt_target"
        ),
    )

    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=(
            "cd /opt/airflow/dbt && "
            "dbt test --profiles-dir . "
            "--log-path /tmp/dbt_logs "
            "--target-path /tmp/dbt_target"
        ),
    )

    ingest_prices >> dbt_run >> dbt_test