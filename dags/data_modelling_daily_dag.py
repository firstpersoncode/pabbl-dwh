from datetime import datetime, timedelta
from airflow import DAG
from airflow.models import Variable
from airflow.operators.dummy import DummyOperator
from airflow.operators.python import PythonOperator
from airflow.providers.mysql.operators.mysql import MySqlOperator
from scripts.etl.connector.helper import run_test_query
from airflow.utils.task_group import TaskGroup

default_args = {
    'owner': 'frendy',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=1)
}

airflow_home = Variable.get("airflow_home")
query_path = 'scripts/dwh/sql'
mysql_dwh_conn_id = 'mysql_dwh'
with DAG(
    'data_modelling_daily',
    default_args=default_args,
    description='DWH Tables Creation Daily',
    schedule_interval='0 5 * * *',
    start_date=datetime(2025, 2, 1),
    catchup=False,
    tags=['dwh', 'data modelling', 'daily'],
    concurrency=2,
    max_active_runs=1
) as dag:
    
    start_task = DummyOperator(
        task_id='start',
        dag=dag
    )
    
    create_dim_L_DIM_Date = MySqlOperator(
        task_id="create_dim_L_DIM_Date",
        mysql_conn_id=mysql_dwh_conn_id,
        sql=f'{query_path}/dim/L_DIM_Date.sql'
    )
    
    with TaskGroup(group_id='L_FACT_UserRedemption') as fact_user_redemption_group:
        create_fact_L_FACT_UserRedemption = MySqlOperator(
            task_id="create_fact_L_FACT_UserRedemption",
            mysql_conn_id=mysql_dwh_conn_id,
            sql=f'{query_path}/fact/L_FACT_UserRedemption.sql'
        )

        test_fact_L_FACT_UserRedemption = PythonOperator(
            task_id='test_fact_L_FACT_UserRedemption',
            python_callable=run_test_query,
            op_kwargs={'airflow_home_path': f'{airflow_home}/dags', 'file_path': f"{query_path}/fact/L_FACT_UserRedemption_test.sql"},
            retries=0
        )
        
        create_fact_L_FACT_UserRedemption >> test_fact_L_FACT_UserRedemption
    
    with TaskGroup(group_id='L_DIM_User') as dim_user_group:
        create_dim_L_DIM_User = MySqlOperator(
            task_id="create_dim_L_DIM_User",
            mysql_conn_id=mysql_dwh_conn_id,
            sql=f'{query_path}/dim/L_DIM_User.sql'
        )

        test_dim_L_DIM_User = PythonOperator(
            task_id='test_dim_L_DIM_User',
            python_callable=run_test_query,
            op_kwargs={'airflow_home_path': f'{airflow_home}/dags', 'file_path': f"{query_path}/dim/L_DIM_User_test.sql"},
            retries=0
        )
        
        create_dim_L_DIM_User >> test_dim_L_DIM_User

    start_task >> fact_user_redemption_group
    start_task >> dim_user_group