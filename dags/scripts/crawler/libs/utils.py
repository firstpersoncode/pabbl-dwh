import time
import json
import re
import logging
from datetime import datetime, timedelta
from typing import Tuple, Optional, List, Dict, Any

# Month name mappings (both Indonesian and English)
MONTH_NAMES = {
    # Indonesian month names
    'jan': 1, 'januari': 1,
    'feb': 2, 'februari': 2,
    'mar': 3, 'maret': 3,
    'apr': 4, 'april': 4,
    'mei': 5, 'may': 5,
    'jun': 6, 'juni': 6,
    'jul': 7, 'juli': 7,
    'agu': 8, 'agustus': 8,
    'sep': 9, 'sept': 9, 'september': 9,
    'okt': 10, 'oktober': 10,
    'nov': 11, 'november': 11,
    'des': 12, 'desember': 12,
    
    # English month names
    'january': 1,
    'february': 2,
    'march': 3,
    'april': 4,
    'june': 6,
    'july': 7,
    'august': 8,
    'september': 9,
    'october': 10,
    'november': 11,
    'december': 12,

    # Dutch month names
    'maart': 3, 'maa': 3, 'mrt': 3,
    'mai': 5,
    'augustus': 8,
}

def parse_date_string(date_str: str) -> Optional[datetime]:
    if not date_str or not isinstance(date_str, str):
        return None
    
    date_str = date_str.strip()
    
    # List of date formats to try with strptime
    standard_formats = [
        '%Y-%m-%d',      # ISO format: 2025-05-02
        '%d-%m-%Y',      # DD-MM-YYYY: 02-05-2025
        '%d/%m/%Y',      # DD/MM/YYYY: 02/05/2025
        '%m/%d/%Y',      # MM/DD/YYYY: 05/02/2025
        '%d.%m.%Y',      # DD.MM.YYYY: 02.05.2025
        '%Y/%m/%d',      # YYYY/MM/DD: 2025/05/02
    ]
    
    # Try standard formats first
    for fmt in standard_formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    
    # Handle formats with month names (D MMM YYYY, etc.)
    # Pattern for formats like "2 Mei 2025", "2 May 2025", etc.
    pattern_with_month_name = r'(\d{1,2})[\s.\-/]*([A-Za-z]+)[\s.\-/]*(\d{4})'
    match = re.match(pattern_with_month_name, date_str)
    if match:
        try:
            day = int(match.group(1))
            month_name = match.group(2).lower()
            year = int(match.group(3))
            
            if month_name in MONTH_NAMES:
                month_num = MONTH_NAMES[month_name]
                return datetime(year, month_num, day)
        except (ValueError, KeyError) as e:
            logging.debug(f"Failed to parse date with month name: {date_str}, error: {e}")
    
    # Pattern for year first with month name: "2025 Mei 2", "2025 May 2"
    pattern_year_first = r'(\d{4})[\s.\-/]*([A-Za-z]+)[\s.\-/]*(\d{1,2})'
    match = re.match(pattern_year_first, date_str)
    if match:
        try:
            year = int(match.group(1))
            month_name = match.group(2).lower()
            day = int(match.group(3))
            
            if month_name in MONTH_NAMES:
                month_num = MONTH_NAMES[month_name]
                return datetime(year, month_num, day)
        except (ValueError, KeyError) as e:
            logging.debug(f"Failed to parse date with year first: {date_str}, error: {e}")
            
    # Pattern for month name first: "Mei 2, 2025", "May 2, 2025"
    pattern_month_first = r'([A-Za-z]+)[\s.\-/]*(\d{1,2})[\s,.\-/]*(\d{4})'
    match = re.match(pattern_month_first, date_str)
    if match:
        try:
            month_name = match.group(1).lower()
            day = int(match.group(2))
            year = int(match.group(3))
            
            if month_name in MONTH_NAMES:
                month_num = MONTH_NAMES[month_name]
                return datetime(year, month_num, day)
        except (ValueError, KeyError) as e:
            logging.debug(f"Failed to parse date with month first: {date_str}, error: {e}")
    
    return None

def wait(ms: int) -> None:
    time.sleep(ms / 1000)

def parse_date_range(date_range_str: str) -> Tuple[Optional[str], Optional[str]]:
    if not date_range_str:
        return None, None
        
    pattern = r'last\s+(\d+)\s+(day|days|week|weeks|month|months|year|years)'
    match = re.match(pattern, date_range_str.lower())
    
    if not match:
        print(f"Error: Invalid date range format '{date_range_str}'. Use format like 'last 7 days'.")
        return None, None
        
    amount = int(match.group(1))
    unit = match.group(2)
    
    end_date = datetime.now()
    
    if unit in ['day', 'days']:
        start_date = end_date - timedelta(days=amount)
    elif unit in ['week', 'weeks']:
        start_date = end_date - timedelta(weeks=amount)
    elif unit in ['month', 'months']:
        start_date = end_date - timedelta(days=30 * amount)
    elif unit in ['year', 'years']:
        start_date = end_date - timedelta(days=365 * amount)
    
    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')

def parse_time_interval(interval_str: str) -> Optional[int]:
    if not interval_str:
        return None
        
    pattern = r'(\d+)\s+(second|seconds|minute|minutes|hour|hours|day|days|week|weeks|month|months)'
    match = re.match(pattern, interval_str.lower())
    
    if not match:
        print(f"Error: Invalid interval format '{interval_str}'. Use format like '7 days' or '10 seconds'.")
        return None
        
    amount = int(match.group(1))
    unit = match.group(2)
    
    if unit in ['second', 'seconds']:
        return amount
    elif unit in ['minute', 'minutes']:
        return amount * 60
    elif unit in ['hour', 'hours']:
        return amount * 3600
    elif unit in ['day', 'days']:
        return amount * 86400
    elif unit in ['week', 'weeks']:
        return amount * 604800
    elif unit in ['month', 'months']:
        return amount * 2592000
    
    return None

def clean_up_data(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cleaned_data = [row for row in data if all(value for value in row.values())]
    
    seen = set()
    unique_data = []
    for row in cleaned_data:
        row_str = json.dumps(row, sort_keys=True)
        if row_str not in seen:
            seen.add(row_str)
            unique_data.append(row)
    
    result = []
    for row in unique_data:
        processed_row = {}
        
        
        for key, value in row.items():
            processed_row[key] = value
                
            if isinstance(value, str):
                value = value.strip()

                if key.lower() == 'date':
                    date_obj = parse_date_string(value)
                    if date_obj:
                        processed_row[key] = date_obj.strftime('%Y-%m-%d')
                    else:
                        processed_row[key] = value
                
                elif value.startswith('$') and value.replace('$', '').replace('.', '').replace(',', '').isdigit():
                    processed_row[key] = float(value.replace('$', '').replace('.', '').replace(',', '.'))
                
                elif value.endswith('%') and value[:-1].replace('.', '').replace(',', '').isdigit():
                    processed_row[key] = float(value[:-1].replace('.', '').replace(',', '.')) / 100
                
                elif value.replace('.', '').replace(',', '').isdigit():
                    processed_row[key] = float(value.replace('.', '').replace(',', '.'))
                
        result.append(processed_row)
    
    return result