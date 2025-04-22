import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from tenacity import retry, stop_after_attempt, wait_exponential
from urllib3.util.retry import Retry
from ..connector.mysql_connector import MySQLConnector
import base64
import hashlib
import re

logger = logging.getLogger(__name__)

D_CONN_ID = 'mysql_dwh'
D_DATABASE = 'PabblDWH'
D_TABLE = 'L_STG_TP_AdsStatistic'
LOAD_METHOD = 'incremental'
JOIN_KEY = "id"

def decrypt_base64(encoded_str: str) -> str:
    try:
        decoded_bytes = base64.b64decode(encoded_str)
        return decoded_bytes.decode('utf-8')
    except Exception as e:
        logger.error(f"Error decoding base64 string: {str(e)}")
        raise
    
def convert_columns_to_camel_case(df: pd.DataFrame) -> pd.DataFrame:
    
    exceptions = {}

    def to_camel_case(col):
        key = col.lower()
        if key in exceptions:
            return exceptions[key]
        parts = re.split(r'[_\s]+', col)
        return parts[0].lower() + ''.join(word.capitalize() for word in parts[1:])

    df = df.rename(columns={col: to_camel_case(col) for col in df.columns})
    return df

def safe_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None

def create_session_with_retry():
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[408, 429, 500, 502, 503, 504],
    )
    session.mount('https://', HTTPAdapter(max_retries=retries))
    return session

def create_provider_statistic_schema() -> dict:
    return {
        "date": None,
        "impressions": None,
        "clicks": None,
        "conversions": None,
        "earnings": None,
        "currency": None,
        "sdkBootups": None,
        "uniqueViewers": None,
        "uniqueConversions": None,
        "eCpm": None,
        "platform": None,
        "coinSum": None,
        "appName": None,
        "storeId": None,
        "placement": None,
    }

def process_tapjoy_data(data):
    if 'errors' in data:
        raise Exception(f"Error in response: {data['errors']}")
    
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
            'earnings': reports['earnings'][i] / 1_000_000,
            'currency': 'USD',
            'uniqueViewers': reports['dailyUniqueViewers'][i],
            'uniqueConversions': reports['dailyUniqueConversions'][i],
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

def process_adgem_data(data):
    data = normalize_api_response_adgem(data)
    results = convert_columns_to_camel_case(pd.DataFrame(data))
    
    # Convert the date column to datetime format
    results['date'] = pd.to_datetime(results['date'], format='%m/%d/%y').dt.strftime('%Y-%m-%d')
    
    # Apply safe_float to numeric columns
    results['ctr'] = results['ctr'].apply(safe_float)
    results['cver'] = results['cver'].apply(safe_float)
    results['ecpm'] = results['ecpm'].apply(safe_float)
    
    return results

def process_digital_turbine_data(data):
    rows = []
    publisher_id = data.get("publisherId")
    
    for app in data.get("apps", []):
        app_id = app.get("appId")
        
        for spot in app.get("spots", []):
            spot_id = spot.get("spotId")
            
            for unit in spot.get("units", []):
                row = {
                    "publisherId": publisher_id,
                    "appId": app_id,
                    "spotId": spot_id,
                    **unit  # Merge unit data
                }
                rows.append(row)
    
    results = pd.DataFrame(rows)

    # Convert date column to datetime format
    results['date'] = pd.to_datetime(results['date'], unit='s').dt.strftime('%Y-%m-%d')
    
    results['contentCategories'] = results['contentCategories'].astype(str)
    
    # Apply safe_float to numeric columns
    results['fillRate'] = results['fillRate'].apply(safe_float)
    results['ctr'] = results['ctr'].apply(safe_float)
    results['ecpm'] = results['ecpm'].apply(safe_float)
    results['revenue'] = results['revenue'].apply(safe_float)
    return results

def convert_and_cast_provider_stats(data) -> pd.DataFrame:
    df = pd.DataFrame(data)

    dtype_map = {
        "date": "string",
        "impressions": "Int64",
        "clicks": "Int64",
        "conversions": "float64",
        "earnings": "float64",
        "currency": "string",
        "sdkBootups": "Int64",
        "uniqueViewers": "Int64",
        "uniqueConversions": "Int64",
        "eCpm": "float64",
        "platform": "string",
        "coinSum": "Int64",
        "appName": "string",
        "storeId": "string",
        "placement": "string",
    }

    applicable_dtypes = {col: dtype for col, dtype in dtype_map.items() if col in df.columns}

    return df.astype(applicable_dtypes)

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
def fetch_provider_statistics(url: str, provider: str, method: str = "GET", params: dict = {}, headers: dict = {}, auth = None) -> List[Dict[str, Any]]:
    print("url: ", url)
    print("params: ", params)
    print("headers: ", headers)
    session = create_session_with_retry()
    try:
        if method == "POST":
            response = session.post(url, headers=headers, data=params, auth=auth)
        else:
            response = session.get(url, headers=headers, params=params, auth=auth)
            
        response.raise_for_status()
        data = response.json()

        if provider == 'Tapjoy':
            data = process_tapjoy_data(data)
        elif provider == 'Adjoe':
            data = process_adjoe_data(data)
        elif provider == 'Adgem':
            return process_adgem_data(data)
        elif provider == 'Digital Turbine':
            return process_digital_turbine_data(data)
        else:
            return {"error": "Unsupported provider"}
        
        return convert_and_cast_provider_stats(data)
            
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
        df = fetch_provider_statistics(url, provider, params=params)
        logger.info(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['provider']}".encode()).hexdigest(), axis=1)
        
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
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else execution_date.strftime('%Y-%m-%d')
    
    app_config = {
        "roli": {
            "app_id": "1b61c072-396a-495e-bed4-556c58f8fa33",
            "placement_name": "Offerwall"
        },
        "adsgift": {
            "app_id": "83d44f23-6da7-47d6-a44f-3db653d25c68",
            "placement_name": "tapjoy_ow_173"
        },
        "screenbuddy": {
            "app_id": "b68f8f74-9bb6-4b0f-bb2a-c3a4fc70c109",
            "placement_name": "tapjoy_offerwall_9"
        }
    }
    
    placement_name = app_config[app_id]['placement_name']
    apps_id = app_config[app_id]['app_id']

    url = f"""https://api.tapjoy.com/graphql?query={{
        publisher{{
            placementNameAndAppId (appId: \"{apps_id}\", placementName: \"{placement_name}\") {{
                id
                name
                contents {{
                    id
                    name
                    type
                    ecpmSettings {{
                        country
                        cpmFloorType
                        price
                    }}
                }}
                insights(timeRange: {{from: \"{start_date}T00:00:00Z\", until: \"{end_date}T00:00:00Z\"}} timeIncrement: DAILY) {{
                    reports {{
                        clicks
                        conversions
                        impressions
                        dailyUniqueViewers
                        dailyUniqueConversions
                        earnings
                    }}
                    timestamps
                }}
            }}
        }}
    }}"""
    
    header = {
        "Authorization": "Bearer " + get_tapjoy_access_token(),
        "Content-Type": "application/json"
    }
    provider = "Tapjoy"

    try:
        df = fetch_provider_statistics(url, provider, method="POST", headers=header)
        logger.info(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df['provider'] = provider
        df['appName'] = app_id
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['provider']}{row['appName']}".encode()).hexdigest(), axis=1)
        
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
    
def normalize_api_response_adgem(response):
    if isinstance(response, dict):
        # if response is dict with integer-like keys
        if all(str(k).isdigit() for k in response.keys()):
            return list(response.values())
        return [response]
    elif isinstance(response, list):
        # if response is already a list of dicts (Response B)
        return response
    else:
        raise ValueError("Unexpected response format")
    
def etl_adgem_statistic(execution_date: datetime, **context) -> None:
    date_str = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_str
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_str

    api_key = decrypt_base64("ZXlKMGVYQWlPaUpLVjFRaUxDSmhiR2NpT2lKU1V6STFOaUo5LmV5SmhkV1FpT2lJeElpd2lhblJwSWpvaU5XWTNNVFl4WkdabU1HVmlOMk0wWm1NM016a3dOMkpoWm1Zek1UQTRZemN3T1RReE5qTTVNbVZpTkRsalpUTTVPV0U1TWpCaFlUVTVOMlE1TmpCaU5EQXhaalV6T1RNMVpXTmpOV000WkRjaUxDSnBZWFFpT2pFM05ESTVPVGszTXpBdU9EZ3hNelEzTENKdVltWWlPakUzTkRJNU9UazNNekF1T0RneE16UTVMQ0psZUhBaU9qRTNOelExTXpVM016QXVPRGM0TVRNc0luTjFZaUk2SWpJek9UZ3dJaXdpYzJOdmNHVnpJanBiWFgwLlJMbUwybnUtODZtY3ZKdm5ZYl9GQ1BlUEE5WHQ5RURaWjJqc2ZzV01DX1FDdHo5d21fMVlwZHEtQ21mRFJ1QjBnR29rUWJRMzMxWUxuLVYxNXAtWk1MOUIxMGI0LXlQZnQzYTRXU2RnS1VGUFhkVzNicnU1QVhqUl9rVWxnNjZaM0ktNWduS1cyemF6Zzlkb0UtTFZYWXliQ2kycUVLWlFENjZ3QWNwU055d1pHZ2VRVEYtS1RPS1FBRnhMSkZQeXVFYXhocjF4M3RSM2JzN2VEZEdJYm9MSnRqekVkYUJXZUNQdkg3RHlQYkNHb2tnUFdWemF5cHN0T1dmTVhuakItT09DN2prcml1dWhNZmlxNWVWLVpvXzRvdlM2cThEWXNaams1YWpsR3NVTlN1VGFjajFJQS1UZk9DaEduUWVleFk0YnprdGYzdmZjRzR2WmpfRWdWNFhqSkhOOEZndGlqbDR3bzBoZGtYbS16ODNFQVpXakxXdzlORlZHZGwtbEp6S3ZTdzdTR2RXUFBIeUZZaG52UVNnTHVZNEYzUUlCVGJWWHFzcHZBUHFTcnpER1pqcGNGWVBGVTJhX1V5cHhkQjFVSC1LRXU3N203dUlwZ25BanQyMFV2TUhLc1NKZWkyeGtJdDlBcmxEZ18ySGJ4dWE0ZTBKLXMzbDNkY2xzRTlOVjBFaU9LR3dpU1Y1ZUc4UzhYdXotdGc2M0dXOEhOZFRvX1J1cmdhSjJJcnVVUnZRSERjTEI2Mkw1WnQ2SDQ2SkxmWFVYMnVSSENXMEhXb3plWU1oU0M2VllKZjNidV9OZGVJdkljWk93RVBuREloN2prakp2Vk91U1VpMnpxN19nbTVsazJXb3p5Y1JLT0NKaEpVTHo3d0VTbGtYQWd6bUx0YUJmX0k4")
    url = f"https://dashboard.adgem.com/v1/report?group_by[]=app_id&group_by[]=date&date_range[start_date]={start_date}%2000%3A00%3A00&date_range[end_date]={end_date}%2000%3A00%3A00"
    params = {}
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json"
    }
    provider = "Adgem"
    
    try:
        logger.info('extracting from API..')
        df = fetch_provider_statistics(url, provider, params=params, headers=headers)
        logger.info(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{str(row['appId'])}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_Adgem_AdsStatistic",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise

def generate_oauth(consumer_key, consumer_secret):
    from requests_oauthlib import OAuth1
    return OAuth1(
        client_key=consumer_key,
        client_secret=consumer_secret,
        signature_method='HMAC-SHA1',
        signature_type='query'
    )
    
def etl_digital_turbine_statistic(execution_date: datetime, **context) -> None:
    date_start = (execution_date - timedelta(days=15)).strftime('%Y-%m-%d')
    date_end = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_start
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_end
    start_date_unix = int(datetime.strptime(start_date, '%Y-%m-%d').timestamp())
    end_date_unix = int(datetime.strptime(end_date, '%Y-%m-%d').timestamp())
    
    publisher_id = "202076"
    consumer_key = decrypt_base64("MzhkODFhMzctMzZkYS00OGUzLTg0ZTAtMGM1Nzg0OGRmODcz")
    consumer_secret = decrypt_base64("MDRlYjE2NTctMjU1OC00MDAyLTlkZGMtZjRlMTI4NGY2ZmNj")
    
    auth = generate_oauth(consumer_key, consumer_secret)
    url = f"https://revenuedesk.fyber.com/iamp/services/performance/{publisher_id}/vamp/{start_date_unix}/{end_date_unix}?publisherId={publisher_id}"
    provider = "Digital Turbine"
    params = {
        "publisher_id": publisher_id
    }
    
    try:
        logger.info('extracting from API..')
        df = fetch_provider_statistics(url, provider, params=params, auth=auth)
        logger.info(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} between {start_date} and {end_date}")
            return
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{str(row['appId'])}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_DigitalTurbine_AdsStatistic",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise