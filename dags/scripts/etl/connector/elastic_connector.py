from airflow.providers.elasticsearch.hooks.elasticsearch import ElasticsearchHook
from datetime import datetime, timedelta
from dataclasses import dataclass
from elasticsearch import Elasticsearch
import pandas as pd

@dataclass
class ElasticsearchConnector:
    conn_id: str
    index: str = None
    date_key: str = None
    yesterday_date: str = None
    query: dict = None

    def get_client(self):
        hook = ElasticsearchHook(elasticsearch_conn_id=self.conn_id)
        conn = hook.get_connection(self.conn_id)
        
        host = f"{conn.schema or 'http'}://{conn.host}:{conn.port}" if conn.port else f"{conn.schema or 'http'}://{conn.host}"
        es = Elasticsearch(
            hosts=[host],  
            http_auth=(conn.login, conn.password) if conn.login else None,
        )
        return es
    
    def extract(self):
        es = self.get_client()

        query = {
            "range": {
                self.date_key: {"gte": self.yesterday_date}
            }
        }
        
        print(query)
        
        results = es.search(index=self.index, query=query, size=10000, scroll='2m')
        
        hits = results['hits']['hits']
        df = pd.DataFrame([hit['_source'] for hit in hits])
        
        scroll_id = results['_scroll_id']
        while len(hits) > 0:
            results = es.scroll(scroll_id=scroll_id, scroll='2m')
            hits = results['hits']['hits']
            if hits:
                df = pd.concat([df, pd.DataFrame([hit['_source'] for hit in hits])], ignore_index=True)
        
        return df
    
    def extract_from_query(self):
        es = self.get_client()
        
        print(self.query)
        
        results = es.search(index=self.index, query=query, size=10000, scroll='2m')
        
        hits = results['hits']['hits']
        df = pd.DataFrame([hit['_source'] for hit in hits])
        
        scroll_id = results['_scroll_id']
        while len(hits) > 0:
            results = es.scroll(scroll_id=scroll_id, scroll='2m')
            hits = results['hits']['hits']
            if hits:
                df = pd.concat([df, pd.DataFrame([hit['_source'] for hit in hits])], ignore_index=True)
        
        return df
