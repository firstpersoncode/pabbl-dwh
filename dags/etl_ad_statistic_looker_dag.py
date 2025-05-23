from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.dummy import DummyOperator
from scripts.etl.ad_statistic.ad_statistic_utils import etl_google_admanager_statistic
import subprocess

default_args = {
    'owner': 'frendy',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 0,
    'retry_delay': timedelta(minutes=1),
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_ad_statistic_looker'
output_path = '/home/airflow/airflow/dags/scripts/crawler/.output/lookerstudio/Pabbl\ -\ Internal/'

def run_lookerstudio_crawler(start_date, end_date, **kwargs):
    cmd = [
        "python", "-m", "scripts.crawler.script",
        "--crawler", "lookerstudio",
        "--start_date", start_date,
        "--end_date", end_date
    ]
    subprocess.run(cmd, check=True)

dag = DAG(
    dag_name,
    default_args=default_args,
    description='Extract ads statistics and load to MySQL',
    schedule_interval=None,
    start_date=datetime(2025, 3, 1),
    catchup=False,
    tags=['source:api', 'destination:mysql', 'etl'],
    concurrency=2,
    max_active_runs=1,
    params={"start_date": None, "end_date": None}
)

start = DummyOperator(
    task_id='start',
    dag=dag
)

end = DummyOperator(
    task_id='end',
    dag=dag
)

run_looker_crawler = PythonOperator(
    task_id=f'run_looker_crawler',
    python_callable=run_lookerstudio_crawler,
    provide_context=True,
    op_kwargs={
        'start_date': '{{ ds }}',
        'end_date': '{{ ds }}'
    },
    dag=dag
)

process_data_looker = PythonOperator(
    task_id='process_data_looker',
    python_callable=etl_google_admanager_statistic,
    op_kwargs={
        'output_path': output_path
    },
    dag=dag
)
start >> run_looker_crawler >> end
