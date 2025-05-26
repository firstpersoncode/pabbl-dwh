from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.dummy import DummyOperator
from scripts.etl.ad_statistic.ad_statistic_utils import etl_yieldmonk_statistic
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

dag_name = 'etl_ad_statistic_yieldmonk'
output_path = '/home/airflow/airflow/dags/scripts/crawler/.output/lookerstudio/Pabbl - Internal/'

def run_lookerstudio_crawler(start_date, end_date, **kwargs):
    cmd = [
        "python3", "-m", "dags.scripts.crawler.script",
        "--crawler", "lookerstudio",
        "--start_date", start_date,
        "--end_date", end_date
    ]

    print(f"Running command: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        check=True,
        cwd="/home/airflow/airflow",
        capture_output=True,
        text=True
    )
    print(result.stdout)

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
        'start_date': '{{ params.start_date }}',
        'end_date': '{{ params.end_date }}'
    },
    dag=dag
)

process_data_looker = PythonOperator(
    task_id='process_data_looker',
    python_callable=etl_yieldmonk_statistic,
    op_kwargs={
        'output_path': output_path
    },
    dag=dag
)
start >> run_looker_crawler >> process_data_looker >> end
