# Project Crawler

## Overview
The Looker Studio Crawler will be a web automation tool designed to extract data from Google's Looker Studio reports through an API interface, allowing authentication via browser profile and extraction of report data within specified date ranges.

##### Output Data
The scraping results will be stored in JSON format following this organization:
- Format: JSON data files
- Root location: Inside the `crawler/.output/lookerstudio` directory
- Organization: Data is stored in folders named after the date range being scraped
- Folder naming convention: Uses format YYYY-MM-DD_YYYY-MM-DD (e.g., `crawler/.output/lookerstudio/{report-name}/2024-04-01_2024-05-01`)
- Content: Each date range folder contains the JSON files with the extracted data from the scraping process

---

## Getting Started
Create virtual environment:
```bash
python3 -m venv .venv
```
Activate the virtual environment:
```bash
source .venv/bin/activate
```
Install requirements:
```bash
pip3 install -r requirements.txt
```
Create `.env` file:
```bash
cp .env.sample .env
```

##### Prepare Browser Profile
The Firefox browser profiles path is typically found in locations like:

- On macOS: `~/Library/Application Support/Firefox/Profiles`
- On Linux: `~/.mozilla/firefox`
- On Windows: `%APPDATA%\Mozilla\Firefox\Profiles`

##### Copy profile folder to server
Copy your Firefox profile folder from your local system into server and paste it inside your prooject directory `~/path/to/this-project/crawler/.profiles`:
> Create `crawler/.profiles` folder first inside the server as it is ignored by `.gitignore` file for security reason.

**Example**
```bash
# macOS
scp -i /path/to/private-key.pem -r ~/Library/Application Support/Firefox/Profiles/[profile-id] azureuser@<azure-vm-ip>:~/path/to/this-project/crawler/.profiles

# Linux
scp -i /path/to/private-key.pem -r ~/.mozilla/firefox/[profile-id] azureuser@<azure-vm-ip>:~/path/to/this-project/crawler/.profiles

# Windows
scp -i C:\path\to\private-key.pem -r "$env:APPDATA\Mozilla\Firefox\Profiles\[profile-id]" azureuser@<azure-vm-ip>:~/path/to/this-project/crawler/.profiles
```

Then update your `.env` file to use the correct profile folder
```bash
# .env
SELENIUM_BROWSER_PROFILE_ID=default # replace with your profile folder name
```

##### Parameters
Run the crawlers using the `crawler/script.py` file with appropriate arguments:
`--crawler`: (Required) Name of the crawler script. eg: *lookerstudio*.
`--start_date`: (Optional) Start date in YYYY-MM-DD format.
`--end_date`: (Optional) End date in YYYY-MM-DD format.
`--date_range`: (Optional) Date range in natural language (e.g., "last 7 days", "last 1 month"). Note: This will override `--start_date` and `--end_date` if specified.
`--run-every`: (Optional) Schedule the script to run at regular intervals (e.g., "7 days", "1 hour", "10 seconds"). The script will keep running until manually stopped.

##### Using Date Range Parameters
The crawler scripts support flexible date range filtering through several parameters. These options allow you to specify the time period for which you want to collect data.

**Available Date Parameters:**
- `--start_date`: Specific start date in YYYY-MM-DD format
- `--end_date`: Specific end date in YYYY-MM-DD format
- `--date_range`: Natural language date range (overrides start_date and end_date)

##### Using the `--start_date` and `--end_date` Parameters
To specify exact date ranges for your crawler, you can use the `--start_date` and `--end_date` parameters together. This gives you precise control over the data collection period.

**Example**
```bash
# Run with fixed date range
python -m crawler.script --crawler lookerstudio --start_date 2023-01-01 --end_date 2023-01-31
```

##### Using the `--date_range` Parameter
The `--date_range` parameter accepts natural language expressions that make it easier to specify common time periods:

- `"last X days"` - From X days ago until today
- `"last X weeks"` - From X weeks ago until today
- `"last X months"` - From X months ago until today
- `"last X years"` - From X years ago until today

**Example**
```bash
# Run with date range instead of fixed dates
python -m crawler.script --crawler lookerstudio --date_range "last 1 month"
```
---

## Scheduling Crawler
The crawler script includes a scheduler that allows you to run the crawler at regular intervals using `--run-every` parameter. This is particularly useful for continuous data collection.

> The scheduler can only run 1 crawler per interval.

##### Using the `--run-every` Parameter
The `--run-every` parameter accepts various time interval formats:
- `X seconds` - Run every X seconds
- `X minutes` - Run every X minutes
- `X hours` - Run every X hours
- `X days` - Run every X days
- `X weeks` - Run every X weeks

When you use this parameter, the script will:
1. Run the crawler immediately
2. Schedule subsequent runs at the specified interval
3. Keep running until you manually stop it (Ctrl+C)

**Example**
```bash
# Run the lookerstudio crawler every week
python -m crawler.script --crawler lookerstudio --date_range "last 1 week" --run-every "1 week"
```

##### Running in Background
For long-running scheduled jobs, you might want to run the script in the background, especially on remote servers:

**Example**
```bash
# Using nohup to keep the script running after you log out
nohup python -m crawler.script --crawler lookerstudio --date_range "last 3 days" --run-every "3 days" > crawler_log.txt 2>&1 &

# Check if the scheduler is running
ps aux | grep crawler.script

# Kill the scheduler if needed
kill <process_id>
```

> Note: For production environments, consider using a more robust solution like systemd services or Docker containers for managing long-running scheduled tasks.

---