from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.models import Variable
from datetime import datetime
from airflow.operators.dummy import DummyOperator
from airflow.operators.python import PythonOperator
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
import subprocess

default_args = {
    'owner': 'frendy',
    'start_date': datetime(2025, 2, 1),
    'retries': 0,
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_elastic_daily_dag'
airflow_home = Variable.get("airflow_home")

dag = DAG(
    dag_name,
    default_args=default_args,
    schedule_interval='0 1 * * *',
    catchup=False,
    concurrency=1,
    max_active_runs=1,
    tags=['source:elastic','destination:mysql', 'etl', 'incremental', 'daily']
)

start_task = DummyOperator(
    task_id='start',
    dag=dag
)

end_task = DummyOperator(
    task_id='end',
    dag=dag
)

extract_task = BashOperator(
    task_id='extract_load',
    bash_command=f'python3 {airflow_home}/dags/scripts/etl/elastic_extract_load.py {dag_name}' + ' {{ds}}',
    dag=dag
)

start_task >> extract_task >> end_task
