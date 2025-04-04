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
        data, create_table_query = MySQLConnector(
            conn_id=s_conn_id,
            database=s_database,
            table=s_table,
            load_method=load_method,
            date_key=date_key,
            join_key=join_key,
            yesterday_date=yesterday_date,
            columns=columns
        ).extract()

        print(f'Extracted {len(data)} rows from {s_table}')

        MySQLConnector(
            conn_id=d_conn_id,
            database=d_database,
            table=d_table,
            load_method=load_method,
            date_key=date_key,
            join_key=join_key,
            data=data,
            create_table_query=create_table_query
        ).load()

        print(f'Finished processing {s_table} ✅')
    except Exception as e:
        print(f'Failed processing table {s_table}. {e}', file=sys.stderr)

if __name__ == "__main__":
    dag_name = sys.argv[1]
    yesterday_date = sys.argv[2]

    print('DAG Name: ', dag_name)

    list_table = helpers.get_etl_config_from_csv(dag_name)
    print(f'Total tables: {len(list_table)}')

    try:
        for _, row in list_table.iterrows():
            row['yesterday_date'] = yesterday_date
            process_table(row)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print("All tables processed successfully ✅")
