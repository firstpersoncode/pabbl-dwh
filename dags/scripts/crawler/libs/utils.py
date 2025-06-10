import time
import json
import re
import logging
from datetime import datetime, timedelta
from typing import Tuple, Optional, List, Dict, Any

MONTH_NAMES = {
    # Indonesian month names
    'JANUARI': 1, 'FEBRUARI': 2, 'MARET': 3, 'APRIL': 4,
    'MEI': 5, 'JUNI': 6, 'JULI': 7, 'AGUSTUS': 8, 'SEPTEMBER': 9,
    'OKTOBER': 10, 'NOVEMBER': 11, 'DESEMBER': 12,
    # Indonesian month names with 3 letters
    'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MEI': 5, 
    'JUN': 6, 'JUL': 7, 'AGU': 8, 'SEP': 9, 'OKT': 10, 
    'NOV': 11, 'DES': 12,
    # English versions
    'JANUARY': 1, 'FEBRUARY': 2, 'MARCH': 3, 'APRIL': 4,
    'MAY': 5, 'JUNE': 6, 'JULY': 7, 'AUGUST': 8, 'SEPTEMBER': 9,
    'OCTOBER': 10, 'DECEMBER': 12,
    # English versions with 3 letters
    'MAY': 5, 'AUG': 8, 'OCT': 10, 'DEC': 12,
    # dutch versions
    'MAART': 3, 'AUGUSTUS': 8,
    # dutch versions with 3 letters only
    'MRT': 3,
    # french versions
    'JANVIER': 1, 'FÉVRIER': 2, 'MARS': 3, 'AVRIL': 4,
    'MAI': 5, 'JUIN': 6, 'JUILLET': 7, 'AOÛT': 8, 'SEPTEMBRE': 9,
    'OCTOBRE': 10, 'NOVEMBRE': 11, 'DÉCEMBRE': 12,
    # french versions 3 letters
    'JANV': 1, 'FEV': 2, 'FÉV': 2, 'FEVR': 2, 'FÉVR': 2, 'MARS': 3, 'AVR': 4,
    'JUIN': 6, 'JUIL': 7, 'AOUT': 8, 'AOÛT': 8, 'SEPT': 9, 'DÉC': 12,
    # french versions 3 letters with dots
    'JANV.': 1, 'FEV.': 2, 'FÉV.': 2, 'FEVR.': 2, 'FÉVR.': 2, 'MARS.': 3, 'AVR.': 4, 'MAI.': 5,
    'JUIN.': 6, 'JUIL.': 7, 'AOUT.': 8, 'AOÛT.': 8, 'SEPT.': 9, 'OCT.': 10,
    'NOV.': 11, 'DEC.': 12, 'DÉC.': 12,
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
            month_name = match.group(2).upper()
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
            month_name = match.group(2).upper()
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
            month_name = match.group(1).upper()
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

def is_str_num(value: str) -> bool:
    if not value:
        return False
    try:
        return value.replace('.', '').replace(',', '').isdigit()
    except ValueError:
        return False

def parse_locale_number(value: str) -> Optional[float]:
    if not value or not isinstance(value, str):
        return None
    
    value = value.strip()
    
    is_negative = value.startswith('-')
    if is_negative:
        value = value[1:]
    
    dots = [i for i, char in enumerate(value) if char == '.']
    commas = [i for i, char in enumerate(value) if char == ',']
    
    try:
        if not dots and not commas:
            result = float(value)
            return -result if is_negative else result
        
        elif dots and not commas:
            if len(dots) == 1 and len(value) - dots[0] <= 3:
                result = float(value)
            else:
                result = float(value.replace('.', ''))
            return -result if is_negative else result
        
        elif commas and not dots:
            if len(commas) == 1 and len(value) - commas[0] <= 3:
                result = float(value.replace(',', '.'))
            else:
                result = float(value.replace(',', ''))
            return -result if is_negative else result
        
        else:
            last_dot = dots[-1] if dots else -1
            last_comma = commas[-1] if commas else -1
            
            if last_dot > last_comma:
                clean_value = value.replace(',', '')
                result = float(clean_value)
            else:
                clean_value = value.replace('.', '').replace(',', '.')
                result = float(clean_value)
            
            return -result if is_negative else result
    
    except (ValueError, TypeError):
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
                    if date_obj is not None:
                        processed_row[key] = date_obj.strftime('%Y-%m-%d')
                    else:
                        processed_row[key] = value
                
                elif value.startswith('$') and is_str_num(value.replace('$', '')):
                    currency_value = value.replace('$', '')
                    parsed_value = parse_locale_number(currency_value)
                    if parsed_value is not None:
                        processed_row[key] = parsed_value
                    else:
                        processed_row[key] = value
                
                elif value.endswith('%') and is_str_num(value.replace('%', '')):
                    percent_value = value.replace('%', '')
                    parsed_value = parse_locale_number(percent_value)
                    if parsed_value is not None:
                        processed_row[key] = parsed_value / 100
                    else: 
                        processed_row[key] = value

                elif is_str_num(value):
                    parsed_value = parse_locale_number(value)
                    if parsed_value is not None:
                        processed_row[key] = parsed_value
                    else:
                        processed_row[key] = value

        result.append(processed_row)
    
    return result