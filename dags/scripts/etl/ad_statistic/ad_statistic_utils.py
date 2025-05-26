import shutil
import base64
import hashlib
import json
import logging
import glob
import os
import re
from datetime import datetime, timedelta
from io import StringIO
from typing import Any, Dict, List

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from tenacity import retry, stop_after_attempt, wait_exponential
from urllib3.util.retry import Retry

from ..connector.mysql_connector import MySQLConnector

logger = logging.getLogger(__name__)

D_CONN_ID = 'mysql_dwh'
D_DATABASE = 'PabblDWH'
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
    def to_camel_case(s: str) -> str:
        # For snake_case
        if "_" in s:
            parts = s.split("_")
            return parts[0].lower() + ''.join(word.capitalize() for word in parts[1:])
        
        # For PascalCase or mixed cases like 'SDKHash'
        # Convert using regex to split on capital letters, then reassemble
        parts = re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])', s)
        if not parts:
            return s.lower()
        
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

def process_adjoe_data(data):
    results = pd.DataFrame(data)
    
    # Apply safe_float to numeric columns
    results['Date'] = pd.to_datetime(results['Date'])
    results['Revenue'] = results['Revenue'].apply(safe_float)
    results['eCPM'] = results['eCPM'].apply(safe_float)
    
    results = convert_columns_to_camel_case(results)
    return results

def process_gads_manager_data(data):
    results = data
    
    # Apply safe_float to numeric columns
    results['Date'] = pd.to_datetime(results['Date'])
    results['Gross Revenue'] = results['Gross Revenue'].apply(safe_float)
    results['Pabbl Fee'] = results['Pabbl Fee'].apply(safe_float)
    results['App Program'] = results['App Program'].apply(safe_float)
    results['eCPM'] = results['eCPM'].apply(safe_float)
    
    results['Impressions'] = results['Impressions'].apply(lambda x: int(re.sub(r"[^\d]", "", str(x))) if pd.notnull(x) else 0)
    results['Total Rewards'] = results['Total Rewards'].apply(lambda x: int(re.sub(r"[^\d]", "", str(x))) if pd.notnull(x) else 0)
    
    results = convert_columns_to_camel_case(results)
    return results

def process_tapjoy_data(data):
    if 'errors' in data:
        raise Exception(f"Error in response: {data['errors']}")

    insights = data["data"]["publisher"]["placementNameAndAppId"]["insights"]
    reports = insights["reports"][0]
    timestamps = insights["timestamps"]

    rows = []
    for i, ts in enumerate(timestamps):
        row = {"date": pd.to_datetime(ts)}
        for metric, values in reports.items():
            row[metric] = values[i]
        rows.append(row)

    results = pd.DataFrame(rows)
    return results

def process_adgem_data(data):
    data = normalize_api_response_adgem(data)
    results = pd.DataFrame(data)
    
    # Convert the date column to datetime format
    results['date'] = pd.to_datetime(results['date'], format='%m/%d/%y').dt.strftime('%Y-%m-%d')
    
    # Apply safe_float to numeric columns
    results['ctr'] = results['ctr'].apply(safe_float)
    results['cver'] = results['cver'].apply(safe_float)
    results['ecpm'] = results['ecpm'].apply(safe_float)
    
    results = convert_columns_to_camel_case(results)
    return results

def process_cpx_data(data):
    # use adgem normalizer
    data = normalize_api_response_adgem(data)
    results = pd.DataFrame(data)
    
    # Convert the date column to datetime format
    results['date'] = pd.to_datetime(results['date'])
    
    # Apply safe_float to numeric columns
    results['sum_usd'] = results['sum_usd'].apply(safe_float)
    results['sum_survey_ratings'] = results['sum_survey_ratings'].apply(safe_float)
    results['sum_outs'] = results['sum_outs'].apply(safe_float)
    results['sum_complete'] = results['sum_complete'].apply(safe_float)
    results['sum_complete_cancel'] = results['sum_complete_cancel'].apply(safe_float)
    results['sum_usd_cancel'] = results['sum_usd_cancel'].apply(safe_float)
    
    results = convert_columns_to_camel_case(results)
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

def process_digital_turbine_offerwall_data(data):
    csv_url = data.get("url")
    
    if not csv_url:
        raise ValueError("No URL found in the response data.")
    
    # Fetch the CSV data
    print('fetching CSV..')
    response = requests.get(csv_url)
    response.raise_for_status()
    
    # Read the CSV data into a DataFrame
    csv_data = StringIO(response.text)
    results = pd.read_csv(csv_data)
    
    results["OFW Container Impressions"] = results["OFW Container Impressions"].apply(safe_float)
    
    results = convert_columns_to_camel_case(results)
    return results

def process_applovin_data(data):
    if data.get("code") != 200:
        raise Exception(f"Error in response: {data}")
    
    results = pd.DataFrame(data["results"])
    
    # reformat and rename the date column
    results['date'] = pd.to_datetime(results['day'])
    results = results.drop(columns=['day'])
    
    # Apply safe_float to numeric columns
    results['estimated_revenue'] = results['estimated_revenue'].apply(safe_float)
    results['ecpm'] = results['ecpm'].apply(safe_float)
    
    results = convert_columns_to_camel_case(results)
    return results

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
def fetch_provider_statistics(url: str, provider: str, method: str = "GET", params: dict = {}, headers: dict = {}, auth = None) -> List[Dict[str, Any]]:
    print("url: ", url)
    print("params: ", params)
    session = create_session_with_retry()
    try:
        if method == "POST":
            response = session.post(url, headers=headers, data=params, auth=auth)
        else:
            response = session.get(url, headers=headers, params=params, auth=auth)
            
        response.raise_for_status()
        data = response.json()

        if provider == "Tapjoy":
            return process_tapjoy_data(data)
        elif provider == "Adjoe":
            return process_adjoe_data(data)
        elif provider == "Adgem":
            return process_adgem_data(data)
        elif provider == "Digital Turbine Exchange":
            return process_digital_turbine_data(data)
        elif provider == "Digital Turbine Offerwall":
            return process_digital_turbine_offerwall_data(data)
        elif provider == "AppLovin":
            return process_applovin_data(data)
        elif provider == "CPX":
            return process_cpx_data(data)
        else:
            return {"error": "Unsupported provider"}
                    
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data: {str(e)}")
        print("Retrying due to error:", str(e))
        raise

def etl_adjoe_statistic(execution_date: datetime, **context) -> None:
    date_str = (execution_date - timedelta(days=7)).strftime('%Y-%m-%d')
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
        print('extracting from API..')
        df = fetch_provider_statistics(url, provider, params=params)
        print(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['provider']}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_Adjoe_AdStats",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise

def get_tapjoy_access_token() -> str:
    print("Fetching Tapjoy access token..")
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

def get_tapjoy_app_config() -> dict:
    return {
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
    
def etl_tapjoy_statistic(app_id: str, execution_date: datetime, **context) -> None:
    date_str = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_str
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else execution_date.strftime('%Y-%m-%d')
    
    app_config = get_tapjoy_app_config()
    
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
        print(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df['provider'] = provider
        df['appName'] = app_id
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['provider']}{row['appName']}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_Tapjoy_AdStats",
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
    date_str = (execution_date - timedelta(days=7)).strftime('%Y-%m-%d')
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
        print('extracting from API..')
        df = fetch_provider_statistics(url, provider, params=params, headers=headers)
        print(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} on {date_str}")
            return
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{str(row['appId'])}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_Adgem_AdStats",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise

def generate_dt_oauth(consumer_key, consumer_secret):
    from requests_oauthlib import OAuth1
    return OAuth1(
        client_key=consumer_key,
        client_secret=consumer_secret,
        signature_method='HMAC-SHA1',
        signature_type='query'
    )

def etl_dt_exchange_statistic(execution_date: datetime, **context) -> None:
    date_start = (execution_date - timedelta(days=15)).strftime('%Y-%m-%d')
    date_end = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_start
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_end
    start_date_unix = int(datetime.strptime(start_date, '%Y-%m-%d').timestamp())
    end_date_unix = int(datetime.strptime(end_date, '%Y-%m-%d').timestamp())
    
    publisher_id = "202076"
    consumer_key = decrypt_base64("MzhkODFhMzctMzZkYS00OGUzLTg0ZTAtMGM1Nzg0OGRmODcz")
    consumer_secret = decrypt_base64("MDRlYjE2NTctMjU1OC00MDAyLTlkZGMtZjRlMTI4NGY2ZmNj")
    
    auth = generate_dt_oauth(consumer_key, consumer_secret)
    url = f"https://revenuedesk.fyber.com/iamp/services/performance/{publisher_id}/vamp/{start_date_unix}/{end_date_unix}?publisherId={publisher_id}"
    provider = "Digital Turbine Exchange"
    params = {
        "publisher_id": publisher_id
    }
    
    try:
        print('extracting from API..')
        df = fetch_provider_statistics(url, provider, params=params, auth=auth)
        print(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} between {start_date} and {end_date}")
            return
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{str(row['appId'])}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_DigTur_EX_AdStats",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise

def get_dt_access_token() -> str:
    url = "https://reporting.fyber.com/auth/v1/token"
    payload = json.dumps({
        "grant_type": "client_credentials",
        "client_id": decrypt_base64("M2M5ZDA0ODlhNWJhMTYzNGE1ZDczNTU3YjQ4NWJhNGM="),
        "client_secret": decrypt_base64("MEZKTkpITjhaU2lRLTNHNnpQNm1pMFEwNExZR0pta2NSUEhRNm5zZjRBRkVWQXh4dnlWd0J6cHFXaDNhOFdQbjZLX3NveUczY1lVdWU5SE0tTVlhVnFOaFdfSUl2SGp6ekxiNTFhWnJpMF90bG93LXJLX3pvQkRzY1IyRHN3eVhqQ3Rtb1MwTGNhbDM2WFprSDZyRnJQRFQzYjZxTnNCX3BFZWhSaHRJY3F0S0VGYnJfLVFocDhQVHVmZTk5UjBWUEYwajJaTnZHTExybVltVlZoMkFLV21lbVRUX1pDUTVJc005YjdYdkxxRGdLaHhUbVZ5YWJScDVtLTVjRmM2am9NTWt6c0QtaVNqUEFfeEpGRVF1Z1lGanJRWjhrNlM1dzVtUFdHaUgwa3ROcEpUWVBqbjRGbEtFX0phNVdLN0NPVlJqZnhGdXZacHl4TzdwRHhXY1d3")
    })
    
    headers = {
    'Content-Type': 'application/json'
    }

    try:
        response = requests.post(url, data=payload, headers=headers)
        response.raise_for_status()
        token_data = response.json()
        return token_data.get("accessToken", "")
    except requests.exceptions.RequestException as e:
        raise

def get_date_ranges(start_date, end_date, chunk_size=20):
    start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
    end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
    
    ranges = []
    current_start = start_date

    while current_start <= end_date:
        current_end = min(current_start + timedelta(days=chunk_size - 1), end_date)
        ranges.append((current_start, current_end))
        current_start = current_end + timedelta(days=1)

    return ranges

def etl_dt_offerwal_statistic(execution_date: datetime, **context) -> None:
    date_start = (execution_date - timedelta(days=15)).strftime('%Y-%m-%d')
    date_end = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_start
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_end

    provider = "Digital Turbine Offerwall"
    url = "https://reporting.fyber.com/api/v1/report/offerwall?format=csv"
    date_ranges = get_date_ranges(start_date, end_date)

    for chunk_start, chunk_end in date_ranges:
        params = json.dumps({
            "source": "performance",
            "dateRange": {
                "start": chunk_start.strftime('%Y-%m-%d'),
                "end": chunk_end.strftime('%Y-%m-%d')
            },
            "metrics": [
                "Publisher Revenue",
                "OFW Unique Users",
                "OFW Container Impressions",
                "Offer Conversions",
                "Offer Impressions",
                "Offer Clicks",
                "Offer Info Click"
            ],
            "splits": [
                "Date",
                "App Store Name",
                "Placement Identifier"
            ],
            "filters": []
        })

        headers = {
            "Authorization": "Bearer " + get_dt_access_token(),
            'Content-Type': 'application/json'
        }

        try:
            print(f"Extracting from API for range {chunk_start} to {chunk_end}...")
            df = fetch_provider_statistics(url, provider, method="POST", params=params, headers=headers)
            print(f"{len(df)} records retrieved for {chunk_start} to {chunk_end}")

            if df.empty:
                logger.warning(f"No data received for {provider} between {chunk_start} and {chunk_end}")
                continue

            df['provider'] = provider
            df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{str(row['appStoreName'])}".encode()).hexdigest(), axis=1)

            MySQLConnector(
                conn_id=D_CONN_ID,
                database=D_DATABASE,
                table="L_STG_DigTur_OW_AdStats",
                load_method=LOAD_METHOD,
                join_key=JOIN_KEY,
                data=df
            ).load()

        except Exception as e:
            logger.error(f"Error processing data for range {chunk_start} to {chunk_end}: {str(e)}")
            raise
        
def etl_applovin_statistic(execution_date: datetime, **context) -> None:
    date_start = (execution_date - timedelta(days=15)).strftime('%Y-%m-%d')
    date_end = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_start
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_end

    provider = "AppLovin"
    url = "https://r.applovin.com/maxReport"
    api_key = decrypt_base64("R0RXVjJvVTA3OHZCRzBHSFZfdXY5ZUJYVUZjNUxpSzJRck5HdUVtVV9pR1YzY25icktfX0xsWnRoQk9wRTZEN1FrVFpwNG9lWmNRNl9KYlI0Q2djQ0o=")
    date_ranges = get_date_ranges(start_date, end_date)

    for chunk_start, chunk_end in date_ranges:
        params = {
            "start": chunk_start.strftime('%Y-%m-%d'),
            "end": chunk_end.strftime('%Y-%m-%d'),
            "api_key": api_key,
            "columns": "day,application,store_id,network,network_placement,platform,package_name,ad_format,ecpm,estimated_revenue,impressions,fill_rate,custom_network_name",
            "format": "json"
        }

        try:
            print(f"Extracting from API for range {chunk_start} to {chunk_end}...")
            df = fetch_provider_statistics(url, provider, method="GET", params=params)
            print(f"{len(df)} records retrieved for {chunk_start} to {chunk_end}")

            if df.empty:
                logger.warning(f"No data received for {provider} between {chunk_start} and {chunk_end}")
                continue

            df['provider'] = provider
            df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['application']}{row['adFormat']}".encode()).hexdigest(), axis=1)

            MySQLConnector(
                conn_id=D_CONN_ID,
                database=D_DATABASE,
                table="L_STG_AppLovin_AdStats",
                load_method=LOAD_METHOD,
                join_key=JOIN_KEY,
                data=df
            ).load()

        except Exception as e:
            logger.error(f"Error processing data for range {chunk_start} to {chunk_end}: {str(e)}")
            raise

def get_cpx_app_config() -> dict:
    return {
        "roli": {
            "app_id": "24816",
            "app_name": "Roli"
        },
        "adsgift": {
            "app_id": "23700",
            "app_name": "Adsgift"
        },
        "screenbuddy": {
            "app_id": "25809",
            "app_name": "ScreenBuddy"
        }
    }
    
def etl_cpx_statistic(app_id: str, execution_date: datetime, **context) -> None:
    
    app_config = get_cpx_app_config()
    period = 'last_30_days'
    apps_name = app_config[app_id]['app_name']
    apps_id = app_config[app_id]['app_id']
    
    api_key = decrypt_base64("NDA0NDk4ZDJiMzc5YzExZDk4YjNlMTc3NmI1NjFjMzY=")

    url = f"https://publisher.cpx-research.com/index.php?page=api-statistics-daily&api_key={api_key}&app_id={apps_id}&group_by=day&time_period={period}&country=0"
    
    header = {}
    provider = 'CPX'

    try:
        df = fetch_provider_statistics(url, provider, method="GET", headers=header)
        print(f"{len(df)} records retrieved")
        
        if df.empty:
            logger.warning(f"No data received for {provider} from {period}")
            return
            
        df['provider'] = provider
        df['appName'] = app_id
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['provider']}{row['appName']}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_CPX_AdStats",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise
    
def etl_google_admanager_statistic(output_path: str, **context) -> None:
    try:
        provider = "Google AdManager"

        # Find all JSON files in current and subdirectories of output_path
        json_files = glob.glob(os.path.join(output_path, "**", "*.json"), recursive=True)

        if not json_files:
            logger.warning(f"No JSON files found in {output_path}")
            return

        dfs = []
        for file in json_files:
            try:
                with open(file, "r") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        dfs.append(pd.DataFrame(data))
                    elif isinstance(data, dict):
                        dfs.append(pd.DataFrame([data]))
                    else:
                        logger.warning(f"Unknown data format in {file}")
            except Exception as e:
                logger.warning(f"Failed to read {file}: {str(e)}")
                continue

            print(f"removing file {file}")
            try:
                os.remove(file)
            except Exception as e:
                logger.warning(f"Failed to remove file {file}: {str(e)}")

        # Remove all subdirectories inside output_path
        for root, dirs, _ in os.walk(output_path):
            for d in dirs:
                dir_path = os.path.join(root, d)
                print(f"removing directory {dir_path}")
                try:
                    shutil.rmtree(dir_path)
                except Exception as e:
                    logger.warning(f"Failed to remove directory {dir_path}: {str(e)}")

        if not dfs:
            logger.warning(f"No valid data loaded from JSON files in {output_path}")
            return

        df = pd.concat(dfs, ignore_index=True)
        df = process_gads_manager_data(df)
            
        df['provider'] = provider
        df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['adUnitName']}".encode()).hexdigest(), axis=1)
        
        MySQLConnector(
            conn_id=D_CONN_ID,
            database=D_DATABASE,
            table="L_STG_GAdsManager_AdStats",
            load_method=LOAD_METHOD,
            join_key=JOIN_KEY,
            data=df
        ).load()
        
    except Exception as e:
        logger.error(f"Error processing data: {str(e)}")
        raise