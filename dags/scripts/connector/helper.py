from airflow.hooks.mysql_hook import MySqlHook
import pandas as pd
from airflow.exceptions import AirflowException
import os

def get_etl_config(dag_name: str)-> pd.DataFrame:
    mysql_hook = MySqlHook(mysql_conn_id='airflow_db')
    sql = f"SELECT * FROM AirFlow.etl_config WHERE dag_name = '{dag_name}' AND is_active = 1"
    print('Executing SQL: ', sql)
    connection = mysql_hook.get_conn()
    cursor = connection.cursor()
    cursor.execute(sql)
    result = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]
    df = pd.DataFrame(result, columns=columns)
    return df

def get_etl_config_from_csv(dag_name: str) -> pd.DataFrame:
    config_path = os.path.join(os.path.dirname(__file__), '../config/etl_config.csv')
    df = pd.read_csv(config_path)
    df_filtered = df[(df['dag_name'] == dag_name) & (df['is_active'] == 1)]
    return df_filtered

def get_etl_config_from_csv_by_id(config_id: str) -> pd.DataFrame:
    config_path = os.path.join(os.path.dirname(__file__), '../config/etl_config.csv')
    df = pd.read_csv(config_path)
    df_filtered = df[(df['id'] == int(config_id)) & (df['is_active'] == 1)]
    return df_filtered

def run_test_query(airflow_home_path:str, file_path:str) -> pd.DataFrame:
    mysql_hook = MySqlHook(mysql_conn_id='mysql_dwh')
    query_file_path = f'{airflow_home_path}/{file_path}'
    with open(query_file_path, "r", encoding="utf-8") as file:
        sql = file.read()
        
    print('Executing SQL:', sql)

    engine = mysql_hook.get_sqlalchemy_engine()
    df = pd.read_sql_query(sql, con=engine)

    if not df.empty:
        raise AirflowException("Test query returned results, indicating an issue!")

    return df