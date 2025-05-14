from dotenv import load_dotenv
import argparse
import json
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from typing import Dict, Any, Optional, Union

load_dotenv()

from .scripts import google
from .scripts import lookerstudio
from .libs import utils

def run_crawler(args: argparse.Namespace) -> None:
    print(f"Running crawler at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    if args.crawler == 'google':
        result = google.google_crawler(args.query)
        print(json.dumps(result, indent=2))
    
    elif args.crawler == 'lookerstudio':
        start_date = args.start_date
        end_date = args.end_date
        
        if args.date_range:
            start_date, end_date = utils.parse_date_range(args.date_range)
            if not start_date or not end_date:
                return
            print(f"Using date range: {start_date} to {end_date}")
        
        result = lookerstudio.looker_studio_crawler(start_date, end_date)
        print(json.dumps(result, indent=2))

def main() -> None:
    parser = argparse.ArgumentParser(description='Run web crawlers')
    parser.add_argument('--crawler', choices=['google', 'lookerstudio'], required=True,
                        help='Crawler to run: google or lookerstudio')
    parser.add_argument('--query', type=str, help='Search query for Google crawler')
    parser.add_argument('--start_date', type=str, help='Start date for Looker Studio crawler (YYYY-MM-DD)')
    parser.add_argument('--end_date', type=str, help='End date for Looker Studio crawler (YYYY-MM-DD)')
    parser.add_argument('--date_range', type=str, help='Date range (e.g., "last 7 days", "last 1 month") - overrides start_date and end_date')
    parser.add_argument('--run-every', type=str, help='Schedule the script to run at regular intervals (e.g., "7 days", "10 seconds")')
    
    args = parser.parse_args()

    run_crawler(args)
    
    if args.run_every:
        seconds = utils.parse_time_interval(args.run_every)
        if not seconds:
            return
            
        print(f"Setting up scheduled job to run every {args.run_every}")
        
        scheduler = BlockingScheduler()
        
        scheduler.add_job(
            lambda: run_crawler(args),
            IntervalTrigger(seconds=seconds),
            id='crawler_job',
            name='Crawler Job',
            replace_existing=True
        )
        
        print(f"Job scheduled to run every {args.run_every} (every {seconds} seconds)")
        print(f"Press Ctrl+C to exit")
        
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            print("Shutting down scheduler...")
            scheduler.shutdown()
            print("Scheduler shut down successfully")

if __name__ == "__main__":
    main()

