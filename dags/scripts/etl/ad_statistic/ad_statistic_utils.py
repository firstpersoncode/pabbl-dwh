import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, TypedDict, Optional
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from tenacity import retry, stop_after_attempt, wait_exponential
from urllib3.util.retry import Retry
from ..connector.mysql_connector import MySQLConnector
import base64

logger = logging.getLogger(__name__)

D_CONN_ID = 'mysql_dwh'
D_DATABASE = 'pabbl_dwh'
D_TABLE = 'L_STG_TP_AdsStatistic'
LOAD_METHOD = 'incremental'
JOIN_KEY = "CONCAT(date, provider, COALESCE(platform, '-'))"

def decrypt_base64(encoded_str: str) -> str:
    try:
        decoded_bytes = base64.b64decode(encoded_str)
        return decoded_bytes.decode('utf-8')
    except Exception as e:
        logger.error(f"Error decoding base64 string: {str(e)}")
        raise
    
def create_session_with_retry():
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[408, 429, 500, 502, 503, 504],
    )
    session.mount('https://', HTTPAdapter(max_retries=retries))
    return session

def create_provider_list_schema():
    return {
        'app': None,
        'applicationId': None,
        'provider': None,
        'placement': None
    }

class ProviderStatisticSchema(TypedDict, total=False):
    date: Optional[str]
    impressions: Optional[int]
    clicks: Optional[int]
    conversions: Optional[float]
    earnings: Optional[float]
    currency: Optional[str]
    sdkBootups: Optional[int]
    dailyUniqueViewers: Optional[int]
    dailyUniqueConversions: Optional[int]
    eCpm: Optional[float]
    platform: Optional[str]
    coinSum: Optional[int]
    appName: Optional[str]
    storeId: Optional[str]
    placement: Optional[str]

def create_provider_statistic_schema() -> ProviderStatisticSchema:
    return ProviderStatisticSchema()

def process_tapjoy_data(data):
    reports = data['data']['publisher']['placementNameAndAppId']['insights']['reports'][0]
    timestamps = data['data']['publisher']['placementNameAndAppId']['insights']['timestamps']
    
    results = []
    for i in range(len(timestamps)):
        result = create_provider_statistic_schema()
        result.update({
            'date': timestamps[i][:10],
            'impressions': reports['impressions'][i],
            'clicks': reports['clicks'][i],
            'conversions': reports['conversions'][i],
            'earnings': reports['earnings'][i],
            'currency': 'USD',
            'daily_unique_viewers': reports['dailyUniqueViewers'][i],
            'daily_unique_conversions': reports['dailyUniqueConversions'][i],
        })
        results.append(result)
    return results

def process_adjoe_data(data):
    results = []
    for row in data:
        result = create_provider_statistic_schema()
        result.update({
            'date': row['Date'],
            'impressions': row['OfferwallImpressions'],
            'earnings': row['Revenue'],
            'currency': row['Currency'],
            'sdkBootups': row['SDKBootups'],
            'platform': row['Platform'],
            'eCpm': float(row['eCPM']) if row['eCPM'] is not None else None,
            'coinSum': row['CoinSum'],
            'appName': row['AppName'],
            'storeId': row['StoreID']
        })
        results.append(result)
    return results

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
def fetch_provider_statistics(url: str, provider: str, method: str = "GET", params: dict = {}, headers: dict = {}) -> List[Dict[str, Any]]:
    print("url: ", url)
    print("params: ", params)
    print("headers: ", headers)
    session = create_session_with_retry()
    try:
        if method == "POST":
            response = session.post(url, headers=headers, data=params)
        else:
            response = session.get(url, headers=headers, params=params)
            
        response.raise_for_status()
        data = response.json()

        if provider == 'Tapjoy':
            return process_tapjoy_data(data)
        elif provider == 'Adjoe':
            return process_adjoe_data(data)
        else:
            return {"error": "Unsupported provider"}
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data: {str(e)}")
        print("Retrying due to error:", str(e))
        raise

def etl_adjoe_statistic(execution_date: datetime, **context) -> None:
    date_str = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_str
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_str

    api_key = decrypt_base64("NDBmOWVmYWMwMGFiMWI0Yzg4YWIwYjcwMTQxYzA5Njg=")
    url = f"https://prod.adjoe.zone/v1/ssp-api/{api_key}/aggregation/daily"
    params = {
        "start_at": start_date,
        "stop_at": end_date
    }
    provider = "Adjoe"
    
    try:
        logger.info('extracting from API..')
        data = fetch_provider_statistics(url, provider, params)
        logger.info(f"{len(data)} records retrieved")
        
        if not data:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df = pd.DataFrame(data)
        
        df['provider'] = provider
        
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table=D_TABLE,
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise

def get_tapjoy_access_token() -> str:
    logger.info("Fetching Tapjoy access token..")
    url = "https://api.tapjoy.com/v1/oauth2/token"
    payload = {}
    token = "WlRSalpXSXlNMll0TVRWak5DMDBObU0wTFdKaE9EZ3RPRE14TURCaFptUmtabVkwT2psaVVGWlJlV3RDYWtabFNVbzViek5pTlVWQlkxVnBNa3RrY1VZelF6VjRRVWxRWkdvMVNtRnlRV2hNYVhrNFlXSklTV2RhZDJoTUsweFNNMmRyZDFwR1UxcDZUMXBrVFZsNE9XUjRVVFl3ZFhaMGQxQjNQVDA9"
    headers = {
        'Authorization': f'Basic {decrypt_base64(token)}'
    }

    try:
        response = requests.post(url, headers=headers, data=payload)
        response.raise_for_status()
        token_data = response.json()
        return token_data.get("access_token", "")
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching Tapjoy access token: {str(e)}")
        raise
    
def etl_tapjoy_statistic(app_id: str, execution_date: datetime, **context) -> None:
    date_str = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_str
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_str
    
    app_id_list = {
        "roli": "1b61c072-396a-495e-bed4-556c58f8fa33",
        "adsgift": "83d44f23-6da7-47d6-a44f-3db653d25c68",
        "screenbuddy": "b68f8f74-9bb6-4b0f-bb2a-c3a4fc70c109"
    }

    url = "https://api.tapjoy.com/graphql?query={publisher{placementNameAndAppId (appId: "+ app_id_list[app_id] +", placementName: \"Offerwall\") {idnamecontents {idnametypeecpmSettings {countrycpmFloorTypeprice}} insights(timeRange: {from: \""+ start_date +"\"T00:00:00Z\", until: \""+ end_date +"T00:00:00Z\"} timeIncrement: DAILY) {reports {clicksconversionsimpressionsdailyUniqueViewersdailyUniqueConversionsearnings} timestamps}}}}"
    header = {
        "Authorization": "Bearer " + get_tapjoy_access_token(),
        "Content-Type": "application/json"
    }
    provider = "Tapjoy"

    try:
        data = fetch_provider_statistics(url, provider, method="POST", headers=header)
        logger.info(f"{len(data)} records retrieved")
        
        if not data:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df = pd.DataFrame(data)
        
        df['provider'] = provider
        
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table=D_DATABASE,
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=data
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise