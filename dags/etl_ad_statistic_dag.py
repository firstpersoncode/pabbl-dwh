from datetime import datetime, timedelta
from airflow import DAG
from airflow.models import Variable
from airflow.operators.python import PythonOperator
from scripts.etl.ad_statistic.ad_statistic_utils import etl_adjoe_statistic, etl_tapjoy_statistic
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
    schedule_interval='0 10 * * *',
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

extract_load_adjoe = PythonOperator(
    task_id=f'extract_load_adjoe',
    python_callable=etl_adjoe_statistic,
    provide_context=True,
    dag=dag
)

extract_load_tapjoy_roli = PythonOperator(
    task_id=f'extract_load_tapjoy_roli',
    python_callable=etl_tapjoy_statistic,
    op_kwargs={
        'app_id': 'roli'
    },
    dag=dag,
    provide_context=True
)

extract_load_tapjoy_adsgift = PythonOperator(
    task_id=f'extract_load_tapjoy_adsgift',
    python_callable=etl_tapjoy_statistic,
    op_kwargs={
        'app_id': 'adsgift'
    },
    dag=dag,
    provide_context=True
)

extract_load_tapjoy_screenbuddy = PythonOperator(
    task_id=f'extract_load_tapjoy_screenbuddy',
    python_callable=etl_tapjoy_statistic,
    op_kwargs={
        'app_id': 'screenbuddy',
        'start_date': (dag.params.get('start_date') or (datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d')),
        'end_date': (dag.params.get('end_date') or (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'))
    },
    dag=dag,
    provide_context=True
)

start >> [extract_load_adjoe, extract_load_tapjoy_roli, extract_load_tapjoy_adsgift, extract_load_tapjoy_screenbuddy] >> end
