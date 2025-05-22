import os

config = {
    "environment": os.environ.get("ENVIRONMENT", "development"),
    "script_path": os.environ.get("CRAWLER_SCRIPT_PATH", "dags/scripts/crawler"),
    "selenium": {
        "browser_profile_id": os.environ.get("SELENIUM_BROWSER_PROFILE_ID", "default"),
        "headless": False,
        "window_width": 1080,
        "window_height": 1024,
        "max_retry_count": 10,
        "element_timeout": 20000,
    },
    "looker_studio": {
        "url":  os.environ.get("LOOKER_STUDIO_REPORT_URL", "https://lookerstudio.google.com"),
        "report_name": os.environ.get("LOOKER_STUDIO_REPORT_NAME", "Pabbl - Internal"),
        "max_retry": {
            "report": 5,
            "date_range": 3,
            "year": 3,
            "date_button": 3,
            "extract_report": 3,
            "get_data": 3,
            "page_refresh": 3,
        }
    }
}

if config["environment"] == "development":
    import json
    print("Application configuration loaded:", json.dumps(config, indent=2))