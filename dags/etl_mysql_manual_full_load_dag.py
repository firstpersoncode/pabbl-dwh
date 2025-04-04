from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.models import Variable
from datetime import datetime
from airflow.operators.dummy import DummyOperator

default_args = {
    'owner': 'frendy',
    'start_date': datetime(2025, 2, 1),
    'retries': 0,
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_mysql_manual_full_load'
airflow_home = Variable.get("airflow_home")

dag = DAG(
    dag_name,
    default_args=default_args,
    schedule_interval=None,
    catchup=False,
    concurrency=1,
    max_active_runs=1,
    tags=['source:mysql','destination:mysql', 'etl', 'manual', 'full_load'],
    params={"config_id": "9"}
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
    bash_command=f'python3 {airflow_home}/dags/scripts/etl/mysql_extract_load_manual.py ' + '{{ params.config_id }}',
    dag=dag
)

start_task >> extract_task >> end_task
