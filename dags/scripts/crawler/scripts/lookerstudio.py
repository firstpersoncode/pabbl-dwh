import os
import json
import datetime
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from typing import Dict, Any, Optional, List
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement

from ..libs import selenium
from ..libs import utils
from .. import config as cfg

def looker_studio_crawler(start_date: Optional[str] = None, end_date: Optional[str] = None, driver: Optional[WebDriver] = None, refresh_count: Optional[int] = 0) -> Dict[str, Any]:
    today = datetime.datetime.now().date()
    
    if end_date is None:
        end_date = today.isoformat()
    if start_date is None:
        start_date = end_date
        
    # Validate dates
    date_regex = re.compile(r'^\d{4}-\d{2}-\d{2}$')
    if not date_regex.match(start_date) or not date_regex.match(end_date):
        return {
            "success": False,
            "message": "Invalid date format. Use YYYY-MM-DD."
        }
    
    start_date_obj = datetime.datetime.strptime(start_date, "%Y-%m-%d").date()
    end_date_obj = datetime.datetime.strptime(end_date, "%Y-%m-%d").date()
    
    if start_date_obj > end_date_obj:
        return {
            "success": False,
            "message": "Start date must be before end date."
        }
    
    if start_date_obj > today or end_date_obj > today:
        return {
            "success": False,
            "message": "Start date and end date must be in the past."
        }
    
    try:
        if driver is None:
            print(f"Initializing driver with Firefox profile...")
            driver = selenium.init_driver()

        print('Navigating to report page...')
        driver.get(cfg.config["looker_studio"]["url"])
            
        WebDriverWait(driver, 60).until(EC.presence_of_element_located((By.CSS_SELECTOR, 'body')))
        print('Successfully authenticated using Firefox profile')
        
        # item_list = selenium.get_element(driver, (By.CSS_SELECTOR, '.item-list'))
        # report_nav = selenium.get_element(
        #     driver, 
        #     (By.XPATH, f"//*[contains(text(), '{cfg.config['looker_studio']['report_name']}')]"), 
        #     item_list
        # )
        
        # selenium.click_element(driver, report_nav)
        # print('Navigating to report page...')

        wait_until_page_render(driver)
        print('Navigated to report page successfully')
        
        set_date_range(driver, start_date, end_date)
        data = extract_report(driver)
        result = utils.clean_up_data(data)

        dirname = f"{cfg.config['script_path']}/.output/lookerstudio/{cfg.config['looker_studio']['report_name']}"
        os.makedirs(dirname, exist_ok=True)
        dirdatename = f"{dirname}/{start_date}_{end_date}"
        os.makedirs(dirdatename, exist_ok=True)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{dirdatename}/{timestamp}.json"
        with open(filename, 'w') as f:
            json.dump(result, f, indent=2)
        print(f"Data saved to {filename}")
        
        return {
            "success": True,
            "message": "Looker Studio crawler completed successfully",
            "total_rows": len(result)
        }
    except Exception as error:
        print(f"Error in Looker Studio crawler: {error}")

        if refresh_count < cfg.config["looker_studio"]["max_retry"]["page_refresh"]:
            print('Refreshing page...')
            refresh_count += 1
            return looker_studio_crawler(start_date, end_date, driver, refresh_count)
        
        return {
            "success": False,
            "error": str(error)
        }
    finally:
        if driver:
            driver.quit()
            print('WebDriver closed')

def wait_until_page_render(driver: WebDriver, retry_count: int = 0) -> None:
    max_retries = cfg.config["looker_studio"]["max_retry"]["report"]
    if retry_count > max_retries:
        raise Exception(f"Max retries ({max_retries}) to check page rendered reached")
    
    try:
        print('Checking if page is rendered...')
        
        body = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, 'div#body.ng2-reporting-view-body')
        )
        
        body_classes = body.get_attribute('class')
        is_rendered = 'page-rendered' in body_classes
        
        if not is_rendered:
            utils.wait(3000)
            raise Exception('Page not rendered yet, waiting for 3 seconds and retry checking...')
        
        print('Page rendered successfully!')
    except Exception as error:
        print(f'Error checking if page is rendered: {error}')
        print('Retrying to check if page is rendered...')
        retry_count += 1
        
        return wait_until_page_render(driver, retry_count)

def set_date_range(driver: WebDriver, start_date: str, end_date: str, retry_count: int = 0) -> None:
    max_retries = cfg.config["looker_studio"]["max_retry"]["date_range"]
    if retry_count > max_retries:
        raise Exception(f"Max retries ({max_retries}) to set date range reached")
    
    try:
        print(f'Set date range... {start_date}, {end_date}')
        date_range_button = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.simple-daterangepicker .component .ng2-date-input button')
        )
        selenium.click_element(driver, date_range_button)
        utils.wait(1000)
        
        date_range_input_wrapper = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.cdk-overlay-container .canvas-date-picker-dialog')
        )
        
        date_range_input = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.date-range-body'),
            date_range_input_wrapper
        )
        
        start_year = start_date.split('-')[0]
        start_month = start_date.split('-')[1].lstrip('0')
        start_day = start_date.split('-')[2].lstrip('0')
        
        start_date_input = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.start-date-picker'),
            date_range_input
        )

        start_month_year_switcher = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, 'button.mat-calendar-period-button'),
            start_date_input
        )
        
        selenium.click_element(driver, start_month_year_switcher)
        start_year_button = get_year_button(
            driver,
            start_year,
            start_date_input
        )
        selenium.click_element(driver, start_year_button)
        selenium.click_element(driver, start_month_year_switcher)
        start_date_button = get_date_button(
            driver,
            start_day,
            start_month,
            start_date_input
        )
        
        selenium.click_element(driver, start_date_button)
        
        end_year = end_date.split('-')[0]
        end_month = end_date.split('-')[1].lstrip('0')
        end_day = end_date.split('-')[2].lstrip('0')
        
        end_date_input = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.end-date-picker'),
            date_range_input
        )
        end_month_year_switcher = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, 'button.mat-calendar-period-button'),
            end_date_input
        )
        selenium.click_element(driver, end_month_year_switcher)
        end_year_button = get_year_button(driver, end_year, end_date_input)
        selenium.click_element(driver, end_year_button)
        selenium.click_element(driver, end_month_year_switcher)
        end_date_button = get_date_button(
            driver,
            end_day,
            end_month,
            end_date_input
        )
        selenium.click_element(driver, end_date_button)
        apply_button = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, 'button.apply-button'),
            date_range_input_wrapper
        )
        selenium.click_element(driver, apply_button)
        print('Date range selected successfully')
        
        wait_until_page_render(driver)
    except Exception as error:
        print(f'Error setting date range: {error}')
        print('Retrying to set date range...')
        retry_count += 1
        
        return set_date_range(driver, start_date, end_date, retry_count)

def get_year_button(driver: WebDriver, year: str, date_input: WebElement, retry_count: int = 0) -> WebElement:
    max_retries = cfg.config["looker_studio"]["max_retry"]["year"]
    if retry_count > max_retries:
        raise Exception(f"Max retries ({max_retries}) to find year reached")
    
    try:
        print('Finding year button...')
        
        year_input_buttons = selenium.get_elements(
            driver,
            (By.CSS_SELECTOR, '.mat-calendar-body-cell-container button'),
            date_input
        )
        
        current_start_year = year_input_buttons[0].text
        current_end_year = year_input_buttons[-1].text
        
        if int(year) < int(current_start_year):
            previous_button = selenium.get_element(
                driver,
                (By.CSS_SELECTOR, '.mat-calendar-previous-button'),
                date_input
            )
            selenium.click_element(driver, previous_button)
            return get_year_button(driver, year, date_input, retry_count)
        
        if int(year) > int(current_end_year):
            next_button = selenium.get_element(
                driver,
                (By.CSS_SELECTOR, '.mat-calendar-next-button'),
                date_input
            )
            selenium.click_element(driver, next_button)
            return get_year_button(driver, year, date_input, retry_count)
        
        year_button = None
        
        for button in year_input_buttons:
            button_text = button.text
            if button_text.strip() == year:
                year_button = button
                break
        
        if year_button:
            return year_button
        else:
            raise Exception('year button not found')
    except Exception as error:
        print(f'Error finding year button: {error}')
        print('Retrying to find year button...')
        retry_count += 1
        
        return get_year_button(driver, year, date_input, retry_count)

def get_date_button(driver: WebDriver, day: str, month: str, date_input: WebElement, retry_count: int = 0) -> WebElement:
    max_retries = cfg.config["looker_studio"]["max_retry"]["date_button"]
    if retry_count > max_retries:
        raise Exception(f"Max retries ({max_retries}) to find date reached")
    
    try:
        print('Finding date button...')
        input_current_month = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.mat-calendar-body-label'),
            date_input
        )

        # January: janvier (janv.)
        # February: février (fév.)
        # March: mars
        # April: avril (avr.)
        # May: mai
        # June: juin
        # July: juillet (juil.)
        # August: août
        # September: septembre (sept.)
        # October: octobre (oct.)
        # November: novembre (nov.)
        # December: décembre (déc.)
        
        map_months = {
            'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MEI': 5, 
            'JUN': 6, 'JUL': 7, 'AGU': 8, 'SEP': 9, 'OKT': 10, 
            'NOV': 11, 'DES': 12,
            # English versions
            'MAY': 5, 'AUG': 8, 'OCT': 10, 'DEC': 12,
            # dutch versions with 3 letters only
            'MAA': 3, 'MAART': 3, 'MRT': 3,
            # french versions 3 letters
            'JANV': 1, 'FEV': 2, 'FÉV': 2, 'MARS': 3, 'AVR': 4, 'MAI': 5,
            'JUIN': 6, 'JUIL': 7, 'AOUT': 8, 'AOÛT': 8, 'SEPT': 9, 'DÉC': 12,
        }
        
        input_current_month_text = input_current_month.text
        current_month = map_months[input_current_month_text.upper()]
        
        if current_month != int(month):
            month_diff = int(month) - current_month
            if month_diff > 0:
                next_button = selenium.get_element(
                    driver,
                    (By.CSS_SELECTOR, '.mat-calendar-next-button'),
                    date_input
                )
                selenium.click_element(driver, next_button)
                return get_date_button(driver, day, month, date_input, retry_count)
            else:
                previous_button = selenium.get_element(
                    driver,
                    (By.CSS_SELECTOR, '.mat-calendar-previous-button'),
                    date_input
                )
                selenium.click_element(driver, previous_button)
                return get_date_button(driver, day, month, date_input, retry_count)
        
        date_buttons = selenium.get_elements(
            driver,
            (By.CSS_SELECTOR, '.mat-calendar-body-cell-container button'),
            date_input
        )
        
        date_button = None
        
        for button in date_buttons:
            button_text = button.text
            if button_text.strip() == day:
                date_button = button
                break
        
        if date_button:
            return date_button
        else:
            raise Exception('date button not found')
    except Exception as error:
        print(f'Error finding date button: {error}')
        print('Retrying to find date button...')
        retry_count += 1
        
        return get_date_button(driver, day, month, date_input, retry_count)

def extract_report(driver: WebDriver, retry_count: int = 0) -> List[Dict[str, str]]:
    max_retries = cfg.config["looker_studio"]["max_retry"]["extract_report"]
    if retry_count > max_retries:
        raise Exception(f"Max retries ({max_retries}) to extract report reached")
    
    try:
        print('Extract report table...')
        
        report_table_wrapper = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, 'div.mainBlock .reportArea .lego-component-repeat')
        )
        
        report_table = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, 'div.lego-component.simple-table .component div.table'),
            report_table_wrapper
        )
        
        table_header = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.headerRow'),
            report_table
        )
        
        header_cells = selenium.get_elements(
            driver,
            (By.CSS_SELECTOR, '.headerCell'),
            table_header
        )
        
        headers = []
        
        for cell in header_cells:
            col_name = selenium.get_element(driver, (By.CSS_SELECTOR, '.colName'), cell)
            header_text = col_name.text
            headers.append(header_text)
        
        table_body = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.tableBody'),
            report_table
        )
        
        return get_data(driver, headers, table_body)
    except Exception as error:
        print(f'Error extracting report table: {error}')
        print('Retrying to extract report table...')
        retry_count += 1
        
        return extract_report(driver, retry_count)

def get_data(driver: WebDriver, headers: List[str], table_body: WebElement, curr_data: Optional[List[Dict[str, str]]] = None, retry_count: int = 0) -> List[Dict[str, str]]:
    if curr_data is None:
        curr_data = []
        
    max_retries = cfg.config["looker_studio"]["max_retry"]["get_data"]
    if retry_count > max_retries:
        raise Exception(f"Max retries ({max_retries}) to get report data reached")
    
    try:
        print('Get report table rows...')
        
        container = selenium.get_element(
            driver,
            (By.CSS_SELECTOR, '.centerColsContainer'),
            table_body
        )
        
        rows = selenium.get_elements(driver, (By.CSS_SELECTOR, '.row'), container)
        
        data = []
        
        for row in rows:
            cells = selenium.get_elements(driver, (By.CSS_SELECTOR, '.cell'), row)
            if not cells:
                continue
            
            row_data = {}
            for i, cell in enumerate(cells):
                cell_text = cell.text
                key = headers[i]
                row_data[key] = cell_text
            
            data.append(row_data)
        
        curr_data.extend(data)
        
        scroll_height = driver.execute_script('return arguments[0].scrollHeight', container)
        client_height = driver.execute_script('return arguments[0].clientHeight', container)
        scroll_top = driver.execute_script('return arguments[0].scrollTop', container)
        
        if scroll_top + client_height >= scroll_height:
            print('Reached the bottom of the report table, proceed to next page...')
            next_button = selenium.get_element(
                driver,
                (By.CSS_SELECTOR, '.pageControl .pageForward')
            )
            next_button_class = next_button.get_attribute('class')
            is_disabled = 'disabled' in next_button_class
            
            if is_disabled:
                print('Reached the last page of the report table')
                print('Returning data...')
                return curr_data
            else:
                selenium.click_element(driver, next_button)
                wait_until_page_render(driver)
                driver.execute_script('arguments[0].scrollTop = 0', container)
                utils.wait(1000)
                return get_data(driver, headers, table_body, curr_data)
        else:
            driver.execute_script(f'arguments[0].scrollTop += {client_height}', container)
            utils.wait(1000)
            return get_data(driver, headers, table_body, curr_data, retry_count)
    except Exception as error:
        print(f'Error get report table rows: {error}')
        print('Retrying to find report table rows...')
        retry_count += 1
        
        return get_data(driver, headers, table_body, curr_data, retry_count)

if __name__ == "__main__":
    # Example usage with dates
    start_date = "2023-01-01"
    end_date = "2023-01-31"
    # asyncio.run(looker_studio_crawler(start_date, end_date))