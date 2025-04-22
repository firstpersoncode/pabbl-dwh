from airflow import DAG
from datetime import datetime
from airflow.providers.mysql.operators.mysql import MySqlOperator

default_args = {
    'owner': 'frendy',
    'start_date': datetime(2025, 2, 1),
    'retries': 0,
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'mysql_query_executor'

dag = DAG(
    dag_name,
    default_args=default_args,
    schedule_interval=None,
    catchup=False,
    concurrency=1,
    max_active_runs=1,
    tags=['manual', 'sql', 'executor'],
    params={"conn_id": "mysql_dwh", "query": "SELECT 1"}
)

execute_query = MySqlOperator(
    task_id='execute_query',
    mysql_conn_id=dag.params.get('conn_id'),
    sql=dag.params.get('query'),
    dag=dag
)

execute_query
