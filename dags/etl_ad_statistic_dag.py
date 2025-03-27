from datetime import datetime, timedelta
from airflow import DAG
from airflow.models import Variable
from airflow.operators.python import PythonOperator
from scripts.utils.adnetwork_utils import etl_adjoe_statistic
import os

default_args = {
    'owner': 'frendy',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_ad_statistic_dag'

dag = DAG(
    dag_name,
    default_args=default_args,
    description='Extract provider statistics and load to MySQL',
    schedule_interval='0 1 * * *',
    start_date=datetime(2025, 3, 1),
    catchup=False,
    tags=['source:api', 'destination:mysql', 'etl'],
    concurrency=2,
    max_active_runs=1,
    params={"start_date": "2024-10-01", "end_date": "2024-10-01"}
)
        
extract = PythonOperator(
    task_id=f'extract_load_adjoe',
    python_callable=etl_adjoe_statistic,
    provide_context=True
)
