import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
import connector.helper as helpers
from connector.mysql_connector import MySQLConnector
from airflow.exceptions import AirflowException

def process_table(row):
    s_conn_id = row['s_conn_id']
    s_database = row['s_database']
    s_table = row['s_table']
    d_database = row['d_database']
    d_table = row['d_table']
    date_key = row['date_key']
    join_key = row['join_key']
    load_method = row['load_method']
    d_conn_id = 'mysql_dwh'
    yesterday_date = row['yesterday_date']
    columns = row['columns']

    print(f'Processing table {s_table}...')

    try:
        MySQLConnector(
            conn_id=s_conn_id,
            database=s_database,
            table=s_table,
            d_conn_id=d_conn_id,
            d_database=d_database,
            d_table=d_table,
            load_method=load_method,
            columns=columns
        ).extract_and_load()
    except Exception as e:
        print(f'Failed processing table {s_table}. {e}', file=sys.stderr)

if __name__ == "__main__":
    config_id = sys.argv[1]

    list_table = helpers.get_etl_config_from_csv_by_id(config_id)

    try:
        for _, row in list_table.iterrows():
            process_table(row)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print("All tables processed successfully ✅")
