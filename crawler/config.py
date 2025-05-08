import os

config = {
    "environment": os.environ.get("ENVIRONMENT", "development"),
    "selenium": {
        "headless": os.environ.get("SELENIUM_HEADLESS", "true").lower() == "true",
        "window_width": int(os.environ.get("SELENIUM_WINDOW_WIDTH", 1080)),
        "window_height": int(os.environ.get("SELENIUM_WINDOW_HEIGHT", 1024)),
        "max_retry_count": int(os.environ.get("SELENIUM_MAX_RETRY_COUNT", 10)),
        "element_timeout": int(os.environ.get("SELENIUM_ELEMENT_TIMEOUT", 20000)),
    }
}

if config["environment"] == "development":
    import json
    print("Application configuration loaded:", json.dumps(config, indent=2))