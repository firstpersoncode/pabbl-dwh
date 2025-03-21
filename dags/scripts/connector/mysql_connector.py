from airflow.providers.mysql.hooks.mysql import MySqlHook
from datetime import datetime, timedelta
from dataclasses import dataclass
from sqlalchemy.types import String
import pandas as pd
import re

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
    create_table_query: str = None
    columns: str = None
    
    def extract(self):
        hook = MySqlHook(mysql_conn_id=self.conn_id)
        chunk_size = 10000
        last_id = 0
        
        if self.load_method == "incremental":
            batch_key = self.date_key
            query = f"SELECT {self.columns} FROM {self.database}.{self.table} WHERE {batch_key} >= '{self.yesterday_date}' ORDER BY {batch_key} LIMIT {chunk_size}"
        else:
            batch_key = "id"
            query = f"SELECT {self.columns} FROM {self.database}.{self.table} WHERE {batch_key} >= {last_id} ORDER BY {batch_key} LIMIT {chunk_size}"
            
        engine = hook.get_sqlalchemy_engine()
        dfs = []
        
        prev_last_batch_key = None
        safety_net = 0
        while True:
            chunk = pd.read_sql_query(query, con=engine)
            print(f'{self.table} batch query: ', query)
            print(f'{self.table} batch result: ', len(chunk))
            
            if chunk.empty:
                break

            dfs.append(chunk)
            last_batch_key = chunk[batch_key].max()

            if last_batch_key == prev_last_batch_key:
                break
            
            prev_last_batch_key = last_batch_key
            
            query = f"SELECT {self.columns} FROM {self.database}.{self.table} WHERE {batch_key} >= '{last_batch_key}' ORDER BY {batch_key} LIMIT {chunk_size}"

            safety_net += 1
            if safety_net == 1000:
                print("reached safety net")
                break
        
        # return empty dataframe is dfs empty
        df_final = pd.concat(dfs, ignore_index=True).drop_duplicates() if dfs else pd.DataFrame()
        
        create_table_query = self.get_create_table_query(hook, self.database, self.table)
        
        if engine is not None:
            engine.dispose()
            
        return df_final, create_table_query
    
    def table_exists(self, hook, database, table):
        check_table_query = f"""
            SELECT COUNT(*) 
            FROM information_schema.tables 
            WHERE table_schema = '{database}' 
            AND table_name = '{table}'
        """
        result = hook.get_first(check_table_query)
        return result and result[0] > 0
    
    def get_create_table_query(self, hook, database, table):
        check_table_query = f"""
            SHOW CREATE TABLE {table}
        """
        result = hook.get_first(check_table_query)
        if result:
            create_table_query = result[1]
            
            # Remove AUTO_INCREMENT
            create_table_query = re.sub(r"AUTO_INCREMENT=\d+\s*", "", create_table_query, flags=re.IGNORECASE)
            create_table_query = create_table_query.replace("AUTO_INCREMENT", "")
            
            # Remove DEFAULT COMMENT
            pattern = r'`(\w+)`\s+([^,]+?)\s+DEFAULT\s+([^,]+?)(\s+COMMENT\s+\'[^\']+\')?([,\n])'
            create_table_query = re.sub(pattern, r'`\1` \2\4\5', create_table_query)
            
            # Remove DEFAULT
            pattern_simple = r'`(\w+)`\s+([^,]+?)\s+DEFAULT\s+([^,]+?)([,\n])'
            create_table_query = re.sub(pattern_simple, r'`\1` \2\4', create_table_query)
            
            # Remove ON UPDATE CURRENT_TIMESTAMP
            create_table_query = re.sub(r"ON UPDATE\s+CURRENT_TIMESTAMP\(\d*\)", "", create_table_query, flags=re.IGNORECASE)
            
            # Remove CONSTRAINT
            create_table_query = re.sub(r'^.*CONSTRAINT.*$\n?', '', create_table_query, flags=re.MULTILINE)
            
            # Remove PRIMARY KEY
            create_table_query = re.sub(r'^.*PRIMARY KEY.*$\n?', '', create_table_query, flags=re.MULTILINE)
            
            # Remove NOT NULL
            create_table_query = create_table_query.replace(" NOT NULL", " NULL")
            
            # Remove end comma
            create_table_query = re.sub(r",\s*\)", ")", create_table_query, flags=re.IGNORECASE)
            
            create_table_query = create_table_query.replace(table, f"L_STG_{table}")
            return create_table_query
        else:
            raise ValueError(f"Table {table} does not exist in database {database}")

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

            else:
                if self.create_table_query is not None:
                    print(f"Table doesn't exist. Creating table {self.table}..")
                    print(self.create_table_query)
                    hook.run(self.create_table_query)
            
            try:
                print(f"Loading data to {self.table}...")
                self.data.to_sql(name=self.table, con=engine, if_exists="append", index=False, chunksize=10000)
            except Exception as e:
                print(f'Failed to insert data: {str(e)}')
                raise
            
        except Exception as e:
            print(f'Failed to load data to {self.database}.{self.table}: {str(e)}')
            raise
        
        finally:
            if engine is not None:
                engine.dispose() 