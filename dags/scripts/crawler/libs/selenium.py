from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.firefox_profile import FirefoxProfile
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from typing import Tuple, Optional, List, Union, Any

import os
from . import utils
from .. import config as cfg

def init_driver() -> WebDriver:
    options = Options()
    
    if cfg.config["selenium"]["headless"]:
        options.add_argument("--headless")
    
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    browser_profile_id = cfg.config["selenium"]["browser_profile_id"]
    firefox_profile_path = f"{cfg.config['script_path']}/.profiles/{browser_profile_id}"

    if not os.path.exists(firefox_profile_path):
        raise Exception(f"Firefox profile not found at {firefox_profile_path}. Please create it first.")

    print(f"Using Firefox profile from: {firefox_profile_path}")
    fp = FirefoxProfile(firefox_profile_path)
    options.profile = fp

    # service = FirefoxService(GeckoDriverManager().install())
    # driver = webdriver.Firefox(service=service, options=options)
    driver = webdriver.Firefox(options=options)
    driver.set_window_size(
        width=cfg.config["selenium"]["window_width"],
        height=cfg.config["selenium"]["window_height"]
    )
    return driver

def get_element(driver: WebDriver, locator: Tuple[str, str], parent: Optional[WebElement] = None, retry_count: int = 0) -> WebElement:
    if retry_count > cfg.config["selenium"]["max_retry_count"]:
        raise Exception(f"Max retries ({cfg.config['selenium']['max_retry_count']}) to find element reached")

    try:
        if parent:
            element = parent.find_element(locator[0], locator[1])
        else:
            element = driver.find_element(locator[0], locator[1])
        
        WebDriverWait(driver, cfg.config["selenium"]["element_timeout"] / 1000).until(
            EC.visibility_of(element)
        )
        
        return element
    except Exception as error:
        print(f"Error finding element with selector {locator}: {error}")
        print("Retrying to find element...")
        retry_count += 1
        utils.wait(1000)
        return get_element(driver, locator, parent, retry_count)

def get_elements(driver: WebDriver, locator: Tuple[str, str], parent: Optional[WebElement] = None, retry_count: int = 0) -> List[WebElement]:
    if retry_count > cfg.config["selenium"]["max_retry_count"]:
        raise Exception(f"Max retries ({cfg.config['selenium']['max_retry_count']}) to find elements reached")

    try:
        if parent:
            elements = parent.find_elements(locator[0], locator[1])
        else:
            elements = driver.find_elements(locator[0], locator[1])
        
        return elements
    except Exception as error:
        print(f"Error finding elements with selector {locator}: {error}")
        print("Retrying to find elements...")
        retry_count += 1
        utils.wait(1000)
        return get_elements(driver, locator, parent, retry_count)

def click_element(driver: WebDriver, element: WebElement) -> None:
    try:
        element.click()
    except Exception as error:
        print("Error clicking element, trying again with executeScript")
        driver.execute_script("arguments[0].click();", element)