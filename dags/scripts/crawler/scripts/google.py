from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
import base64
import os
import datetime
from typing import Dict, Any, Optional, Union

from ..libs import selenium
from ..libs import utils
from .. import config as cfg

def google_crawler(search_query: Optional[str] = None) -> Dict[str, Any]:
    driver = None
    try:
        print('Starting to crawl Google...')
        if search_query is None:
            search_query = "web crawling with selenium webdriver"
        
        driver =  selenium.init_driver()
        print('WebDriver initialized')

        driver.get('https://www.google.com')
        print('Navigated to Google')

        search_box =  selenium.get_element(driver, (By.CSS_SELECTOR, 'input[name="q"], textarea[name="q"]'))
        search_box.send_keys(search_query)
        search_box.send_keys(Keys.RETURN)
        print('Typed search query and pressed Enter')

        utils.wait(2000)
        
        # Take a screenshot
        dirname = f"{cfg.config['script_path']}/.output/google"
        os.makedirs(dirname, exist_ok=True)
        screenshot_data = driver.get_screenshot_as_base64()
        screenshot_bytes = base64.b64decode(screenshot_data)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'{dirname}/{timestamp}_search-results.png'
        with open(filename, 'wb') as f:
            f.write(screenshot_bytes)
        print('Took screenshot of search results page')

        return {
            "success": True,
            "message": "Crawl completed successfully"
        }
    except Exception as error:
        print(f'Error occurred during crawling: {error}')
        return {
            "success": False,
            "message": "An error occurred during crawling",
            "error": str(error)
        }
    finally:
        if driver:
            driver.quit()
            print('WebDriver closed')

if __name__ == "__main__":
    # Example usage
    sample_query = "Python Selenium tutorial"
    # asyncio.run(google_crawler(sample_query))
