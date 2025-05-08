import os
import pickle
import hashlib
import socket
import pandas as pd
import re
from datetime import datetime, timedelta
from google_auth_oauthlib.flow import Flow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from ...connector.mysql_connector import MySQLConnector

PORT = 8080
REDIRECT_URI = f"http://localhost:{PORT}/"
CLIENT_SECRETS_FILE = "client_secret.json"
TOKEN_FILE = "token.pickle"
API_NAME = "admob"
API_VERSION = "v1"
API_SCOPE = ["https://www.googleapis.com/auth/admob.readonly", "https://www.googleapis.com/auth/admob.report"]
PUBLISHER_ID = 'pub-5754253038121183'

D_CONN_ID = 'mysql_dwh'
D_DATABASE = 'PabblDWH'
LOAD_METHOD = 'incremental'
JOIN_KEY = "id"

def authenticate():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    token_path = os.path.join(current_dir, TOKEN_FILE)
    client_secrets_path = os.path.join(current_dir, CLIENT_SECRETS_FILE)

    if os.path.exists(token_path):
        with open(token_path, "rb") as token:
            credentials = pickle.load(token)
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
    else:
        flow = Flow.from_client_secrets_file(
            client_secrets_path, scopes=API_SCOPE
        )
        flow.redirect_uri = REDIRECT_URI

        passthrough_val = hashlib.sha256(os.urandom(1024)).hexdigest()
        auth_url, state = flow.authorization_url(
            access_type="offline",
            state=passthrough_val,
            include_granted_scopes="true"
        )

        print("Paste this URL in your browser:")
        print(auth_url)
        print(f"Waiting for callback on {REDIRECT_URI}...")

        code = _get_auth_code(passthrough_val)
        flow.fetch_token(code=code)
        credentials = flow.credentials
        with open(token_path, "wb") as token:
            pickle.dump(credentials, token)
        print("Authentication complete. Token saved.")

    return build(API_NAME, API_VERSION, credentials=credentials)

def _get_auth_code(passthrough_val):
    sock = socket.socket()
    sock.bind(("localhost", PORT))
    sock.listen(1)
    conn, addr = sock.accept()
    data = conn.recv(1024)
    params = _parse_query(data)
    conn.sendall(b"HTTP/1.1 200 OK\n\nYou may close this tab.")
    conn.close()

    if params.get("state") != passthrough_val:
        raise ValueError("State mismatch")
    return params.get("code")

def _parse_query(data):
    decoded = data.decode("utf-8")
    match = re.search("GET\s/\?(.*?)\s", decoded)
    if not match:
        return {}
    return dict(pair.split("=") for pair in match.group(1).split("&"))

def get_account(service, publisher_id):
    """Gets and prints an AdMob account.

    Args:
    service: An AdMob Service Object.
    publisher_id: An ID that identifies the publisher.
    """

    # Execute the request.
    response = service.accounts().get(
        name='accounts/{}'.format(publisher_id)).execute()

    # Print the response.
    print('Name: ' + response['name'])
    print('Publisher ID: ' + response['publisherId'])
    print('Currency code: ' + response['currencyCode'])
    print('Reporting time zone: ' + response['reportingTimeZone'])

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

def safe_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
    
def process_report(report):
    rows = [item["row"] for item in report if "row" in item]

    processed = []
    for row in rows:
        dims = row["dimensionValues"]
        metrics = row["metricValues"]
        
        processed.append({
            "date": dims["DATE"]["value"],
            "appId": dims["APP"]["value"],
            "appName": dims["APP"]["displayLabel"],
            "platform": dims["PLATFORM"]["value"],
            "adSourceId": dims["AD_SOURCE"]["value"],
            "adSource": dims["AD_SOURCE"]["displayLabel"],
            "adUnitId": dims["AD_UNIT"]["value"],
            "adUnit": dims["AD_UNIT"]["displayLabel"],
            "format": dims["FORMAT"]["value"],
            "currency": "USD",
            "estimatedEarnings": int(metrics["ESTIMATED_EARNINGS"]["microsValue"]),
            "adRequests": int(metrics["AD_REQUESTS"]["integerValue"]),
            "matchedRequests": int(metrics["MATCHED_REQUESTS"]["integerValue"]),
            "clicks": int(metrics["CLICKS"]["integerValue"]),
            "impressions": int(metrics["IMPRESSIONS"]["integerValue"]),
            "matchRate": safe_float(metrics["MATCH_RATE"]["doubleValue"]),            
        })

    # Convert to DataFrame
    df = pd.DataFrame(processed)

    # Optionally convert date to datetime type
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d")
    df['provider'] = 'Admob'
    df['id'] = df.apply(lambda row: hashlib.md5(f"{row['date']}{row['appId']}{row['adSource']}{row['format']}".encode()).hexdigest(), axis=1)

    MySQLConnector(
        conn_id=D_CONN_ID,
        database=D_DATABASE,
        table="L_STG_AdMob_AdStats",
        load_method=LOAD_METHOD,
        join_key=JOIN_KEY,
        data=df
    ).load()

def run_admob_report(execution_date: datetime, **context):
    date_start = (execution_date - timedelta(days=15)).strftime('%Y-%m-%d')
    date_end = (execution_date - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = context["params"]["start_date"] if context["params"]["start_date"] else date_start
    end_date = context["params"]["end_date"] if context["params"]["end_date"] else date_end
    
    service = authenticate()
    
    date_ranges = get_date_ranges(start_date, end_date)
    
    try:
        for chunk_start, chunk_end in date_ranges:
            start = chunk_start.strftime('%Y-%m-%d').split("-")
            end = chunk_end.strftime('%Y-%m-%d').split("-")
            request_body = {
                "report_spec": {
                    "date_range": {
                        "start_date": {"year": int(start[0]), "month": int(start[1]), "day": int(start[2])},
                        "end_date": {"year": int(end[0]), "month": int(end[1]), "day": int(end[2])}
                    },
                "dimensions": ["DATE", "APP", "PLATFORM", "AD_SOURCE", "AD_UNIT", "FORMAT"],
                    "metrics": ["ESTIMATED_EARNINGS", "AD_REQUESTS", "MATCHED_REQUESTS", "CLICKS", "IMPRESSIONS", "MATCH_RATE"],
                    "sort_conditions": [{"dimension": "DATE", "order": "DESCENDING"}],
                    "localizationSettings": {
                        "currencyCode": "USD"
                    }
                }
            }

            report = service.accounts().mediationReport().generate(
                parent=f"accounts/{PUBLISHER_ID}", body=request_body
            ).execute()
            
            process_report(report)
            
    except Exception as e:
        print(f"Error processing data for range {chunk_start} to {chunk_end}: {str(e)}")
        raise

    return report