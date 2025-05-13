from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.dummy import DummyOperator
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.providers.mysql.operators.mysql import MySqlOperator
from airflow.models import Variable

default_args = {
    'owner': 'frendy',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=1),
    "email": ["f.nancy@pabbl.com"]
}

dag_name = 'etl_ad_statistic_controller'

airflow_home = Variable.get("airflow_home")
query_path = 'scripts/dwh/sql'
mysql_dwh_conn_id = 'mysql_dwh'

dag = DAG(
    dag_name,
    default_args=default_args,
    description='Extract ads statistics and load to MySQL',
    schedule_interval='0 10,20 * * *',
    start_date=datetime(2025, 3, 1),
    catchup=False,
    tags=['source:api', 'destination:mysql', 'etl', 'controller'],
    concurrency=2,
    max_active_runs=1
)

start = DummyOperator(
    task_id='start',
    dag=dag
)

end = DummyOperator(
    task_id='end',
    dag=dag
)

extract_load_adgem = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_adgem',
    trigger_dag_id='etl_ad_statistic_adgem',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ ds }}"
    },
    dag=dag
)

extract_load_adjoe = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_adjoe',
    trigger_dag_id='etl_ad_statistic_adjoe',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ ds }}"
    },
    dag=dag
)

extract_load_digital_turbine = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_digital_turbine',
    trigger_dag_id='etl_ad_statistic_digital_turbine',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ ds }}"
    },
    dag=dag
)

extract_load_tapjoy = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_tapjoy',
    trigger_dag_id='etl_ad_statistic_tapjoy',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ macros.ds_add(ds, 1) }}"
    },
    dag=dag
)

extract_load_applovin = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_applovin',
    trigger_dag_id='etl_ad_statistic_applovin',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ macros.ds_add(ds, 1) }}"
    },
    dag=dag
)

extract_load_admob = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_admob',
    trigger_dag_id='etl_ad_statistic_admob',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ ds }}"
    },
    dag=dag
)

extract_load_cpx = TriggerDagRunOperator(
    task_id='trigger_etl_ad_statistic_cpx',
    trigger_dag_id='etl_ad_statistic_cpx',
    wait_for_completion=True,
    conf={
        "start_date": "{{ macros.ds_add(ds, -14) }}",
        "end_date": "{{ ds }}"
    },
    dag=dag
)

create_fact_L_FACT_AdNetwork_Performance = MySqlOperator(
    task_id="create_fact_L_FACT_AdNetwork_Performance",
    mysql_conn_id=mysql_dwh_conn_id,
    sql=f'{query_path}/fact/L_FACT_AdNetwork_Performance.sql',
    dag=dag,
    trigger_rule="all_done"
)


start >> [
    extract_load_adgem, 
    extract_load_adjoe, 
    extract_load_digital_turbine, 
    extract_load_tapjoy, 
    extract_load_applovin, 
    extract_load_admob,
    extract_load_cpx
] >> create_fact_L_FACT_AdNetwork_Performance >>  end
