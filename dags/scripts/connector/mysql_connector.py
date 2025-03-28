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
    d_conn_id: str = None
    d_database: str = None
    d_table: str = None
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
        while True:
            chunk = pd.read_sql_query(query, con=engine)
            
            if chunk.empty:
                break

            dfs.append(chunk)
            last_batch_key = chunk[batch_key].max()

            if last_batch_key == prev_last_batch_key:
                break
            
            prev_last_batch_key = last_batch_key
            
            query = f"SELECT {self.columns} FROM {self.database}.{self.table} WHERE {batch_key} >= '{last_batch_key}' ORDER BY {batch_key} LIMIT {chunk_size}"
        
        # return empty dataframe is dfs empty
        df_final = pd.concat(dfs, ignore_index=True).drop_duplicates(subset=["id"], keep='last') if dfs else pd.DataFrame()
        
        print(f'{self.table} total rows: ', len(df_final))
        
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
            # create_table_query = re.sub(r'^.*PRIMARY KEY.*$\n?', '', create_table_query, flags=re.MULTILINE)
            
            # Remove NOT NULL
            create_table_query = create_table_query.replace(" NOT NULL", " NULL")
            
            # Fix Id NULL
            create_table_query = create_table_query.replace("`id` int(11) NULL ", "`id` int(11) NOT NULL ")
            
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
                    hook.run(query)
                elif self.load_method == "incremental":
                    query = f"DELETE FROM {self.database}.{self.table} WHERE {self.join_key} IN ({', '.join(map(str, self.data[self.join_key].tolist()))})"
                    print(query)
                    hook.run(query)

            else:
                if self.create_table_query is not None:
                    print(f"Table doesn't exist. Creating table {self.table}..")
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
                
    def extract_and_load(self):
        try: 
            # define connection
            hook_source = MySqlHook(mysql_conn_id=self.conn_id)
            hook_dest = MySqlHook(mysql_conn_id=self.d_conn_id)
            engine = hook_source.get_sqlalchemy_engine()
            engine_dest = hook_dest.get_sqlalchemy_engine()
            
            # defince chunksize
            chunk_size = 10000
            last_id = 0
            wave = 1
            
            # get DDL query for source table
            create_table_query = self.get_create_table_query(hook_source, self.database, self.table)
            
            if self.d_table == 'L_STG_P_Users':
                self.d_table = 'L_STG_P_Users_test'
                create_table_query = create_table_query.replace('L_STG_P_Users', 'L_STG_P_Users_test')
            
            # truncate if table exists otherwise create table
            if self.table_exists(hook_dest, self.d_database, self.d_table):
                query = f"TRUNCATE TABLE {self.d_database}.{self.d_table}"
                hook_dest.run(query)
            elif create_table_query is not None:
                print(f"Table doesn't exist. Creating table {self.d_table}..")
                hook_dest.run(create_table_query)
            
            batch_key = "id"
            query = f"SELECT {self.columns} FROM {self.database}.{self.table} WHERE {batch_key} >= {last_id} ORDER BY {batch_key} LIMIT {chunk_size}"
                
            dfs = []
            
            prev_last_batch_key = None
            while True:
                chunk = pd.read_sql_query(query, con=engine)
                
                if chunk.empty:
                    break

                dfs.append(chunk)
                last_batch_key = chunk[batch_key].max()

                if last_batch_key == prev_last_batch_key:
                    break
                
                prev_last_batch_key = last_batch_key
                
                query = f"SELECT {self.columns} FROM {self.database}.{self.table} WHERE {batch_key} >= '{last_batch_key}' ORDER BY {batch_key} LIMIT {chunk_size}"
                
                if len(dfs) > 10:
                    print("Processing wave", wave)
                    wave += 1
                    
                    df_final = pd.DataFrame()
                    df_final = pd.concat(dfs, ignore_index=True).drop_duplicates(subset=["id"], keep='last')
                    try:
                        print("Deleting data from destination table...")
                        with engine_dest.connect() as connection:
                            query = f"DELETE FROM {self.d_database}.{self.d_table} WHERE id BETWEEN {df_final['id'].min()} AND {df_final['id'].max()}"
                            connection.execute(query)
                        print(f"Loading {len(df_final)} row data to {self.d_table}...")
                        df_final.to_sql(name=self.d_table, con=engine_dest, if_exists="append", index=False, chunksize=10000)
                    except Exception as e:
                        print(f'Failed to insert data: {str(e)}')
                        raise
                    
                    dfs = []
            df_final = pd.DataFrame()
            df_final = pd.concat(dfs, ignore_index=True).drop_duplicates(subset=["id"], keep='last')
            
            try:
                print("Deleting data from destination table...")
                query = f"DELETE FROM {self.d_database}.{self.d_table} WHERE id BETWEEN {df_final['id'].min()} AND {df_final['id'].max()}"
                hook_dest.run(query)
                print(f"Loading {len(df_final)} row data to {self.d_table}...")
                df_final.to_sql(name=self.d_table, con=engine_dest, if_exists="append", index=False, chunksize=10000)
            except Exception as e:
                print(f'Failed to insert data: {str(e)}')
                raise
            
        except Exception as e:
            print(f"Error extract and load data. {e}")