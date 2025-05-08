from dotenv import load_dotenv
import argparse
import json
from datetime import datetime

load_dotenv()

from .scripts import google

def main() -> None:
    parser = argparse.ArgumentParser(description='Run web crawlers')
    parser.add_argument('--query', type=str, help='Search query for Google crawler')
  
    args = parser.parse_args()

    print(f"Running crawler at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    result = google.google_crawler(args.query)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()

