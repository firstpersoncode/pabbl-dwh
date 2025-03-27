from datetime import datetime, timedelta
from airflow import DAG
from airflow.models import Variable
from airflow.operators.python import PythonOperator
from scripts.utils.adstatistic_utils import etl_adjoe_statistic, etl_tapjoy_statistic
import os
from airflow.operators.dummy import DummyOperator

default_args = {
    'owner': 'frendy',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_ad_statistic'

dag = DAG(
    dag_name,
    default_args=default_args,
    description='Extract ads statistics and load to MySQL',
    schedule_interval='0 1 * * *',
    start_date=datetime(2025, 3, 1),
    catchup=False,
    tags=['source:api', 'destination:mysql', 'etl'],
    concurrency=2,
    max_active_runs=1,
    params={"start_date": "2025-03-01", "end_date": "2025-03-01"}
)

start = DummyOperator(
    task_id='start',
    dag=dag
)

end = DummyOperator(
    task_id='end',
    dag=dag
)

extract_load_adjoe = PythonOperator(
    task_id=f'extract_load_adjoe',
    python_callable=etl_adjoe_statistic,
    provide_context=True,
    dag=dag
)

# extract_load_tapjoy = PythonOperator(
#     task_id=f'extract_load_tapjoy',
#     python_callable=etl_tapjoy_statistic,
#     provide_context=True
# )

start >> [extract_load_adjoe] >> end