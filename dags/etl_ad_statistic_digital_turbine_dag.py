from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from scripts.etl.ad_statistic.ad_statistic_utils import etl_dt_data_exchange_statistic, etl_dt_offerwal_statistic
from airflow.operators.dummy import DummyOperator

default_args = {
    'owner': 'frendy',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=1),
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_ad_statistic_digital_turbine'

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

extract_load_dt_data_exchange = PythonOperator(
    task_id=f'extract_load_dt_data_exchange',
    python_callable=etl_dt_data_exchange_statistic,
    provide_context=True,
    dag=dag
)

extract_load_dt_offerwal = PythonOperator(
    task_id=f'extract_load_dt_offerwal',
    python_callable=etl_dt_offerwal_statistic,
    provide_context=True,
    dag=dag
)

start >> [extract_load_dt_data_exchange, extract_load_dt_offerwal] >> end
