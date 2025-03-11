from airflow.providers.mysql.hooks.mysql import MySqlHook
from datetime import datetime, timedelta
from dataclasses import dataclass
from sqlalchemy.types import String
import pandas as pd

@dataclass
class MySQLConnector:
    conn_id: str
    database: str
    table: str
    load_method: str
    date_key: str = None
    join_key: str = None
    yesterday_date: str = None
    data: pd.DataFrame = None
    
    def extract(self):
        hook = MySqlHook(mysql_conn_id=self.conn_id)
        if self.load_method == "incremental":
            query = f"SELECT * FROM {self.database}.{self.table} WHERE {self.date_key} >= '{self.yesterday_date}'"
        else:
            query = f"SELECT * FROM {self.database}.{self.table}"
            
        engine = hook.get_sqlalchemy_engine()
        chunk_size = 10000
        dfs = []

        for chunk in pd.read_sql_query(query, con=engine, chunksize=chunk_size):
            dfs.append(chunk)

        df_final = pd.concat(dfs, ignore_index=True)
        
        if engine is not None:
            engine.dispose() 
            
        return df_final
    
    def table_exists(self, hook, database, table):
        check_table_query = f"""
            SELECT COUNT(*) 
            FROM information_schema.tables 
            WHERE table_schema = '{database}' 
            AND table_name = '{table}'
        """
        result = hook.get_first(check_table_query)
        return result and result[0] > 0

    def load(self):
        try:
            hook = MySqlHook(mysql_conn_id=self.conn_id)
            engine = hook.get_sqlalchemy_engine()
            
            if len(self.data) < 1:
                print(f'No new data from {self.database}.{self.table}')
                return True
            
            if self.table_exists(hook, self.database, self.table):
                if self.load_method == "full load":
                    query = f"TRUNCATE TABLE {self.database}.{self.table}"
                    print(query)
                    hook.run(query)
                elif self.load_method == "incremental":
                    print(self.data.head())
                    query = f"DELETE FROM {self.database}.{self.table} WHERE {self.join_key} IN ({', '.join(map(str, self.data[self.join_key].tolist()))})"
                    print(query)
                    hook.run(query)

            dtype_mapping = {col: String(255) for col in self.data.select_dtypes(include=['object']).columns}
            
            try:
                self.data.to_sql(name=self.table, con=engine, if_exists="append", index=False, dtype=dtype_mapping, chunksize=10000)
            except Exception as e:
                print(f'Failed to insert data: {str(e)}')
                raise
            
        except Exception as e:
            print(f'Failed to load data to {self.database}.{self.table}: {str(e)}')
            raise
        
        finally:
            if engine is not None:
                engine.dispose() 