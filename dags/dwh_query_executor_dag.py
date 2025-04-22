from airflow import DAG
from airflow.providers.mysql.operators.mysql import MySqlOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'frendy',
    'start_date': datetime(2025, 2, 1),
    'retries': 0,
    'retry_delay': timedelta(minutes=5),
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'email': ['f.nancy@pabbl.com']
}

dag = DAG(
    'dwh_query_executor',
    default_args=default_args,
    schedule_interval=None,
    catchup=False,
    concurrency=1,
    max_active_runs=1,
    tags=['manual', 'sql', 'executor'],
    params={
        "query": "SELECT 1"
    }
)

execute_query = MySqlOperator(
    task_id='execute_query',
    mysql_conn_id='mysql_dwh',
    sql="{{ params.query }}",
    dag=dag
)

execute_query