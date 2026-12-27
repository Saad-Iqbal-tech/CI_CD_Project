"""Browser fixture and failure screenshots.

BASE_URL       address of the running frontend (default http://localhost:8080)
SCREENSHOT_DIR where screenshots of failed tests go (default reports/screenshots)
CHROME_BINARY / CHROMEDRIVER  optional paths; Selenium finds Chrome otherwise
"""
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

BASE_URL = os.getenv("BASE_URL", "http://localhost:8080").rstrip("/")
SCREENSHOTS = Path(os.getenv("SCREENSHOT_DIR", "reports/screenshots"))


@pytest.fixture(scope="session")
def base_url():
    """Wait up to 60 seconds for the application to start."""
    deadline = time.monotonic() + 60
    while True:
        try:
            with urllib.request.urlopen(f"{BASE_URL}/api/tasks/stats", timeout=3):
                return BASE_URL
        except (urllib.error.URLError, OSError) as error:
            if time.monotonic() > deadline:
                pytest.fail(f"TaskFlow did not start at {BASE_URL}: {error}")
            time.sleep(1)


@pytest.fixture
def browser(base_url):
    options = Options()
    for argument in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1366,900"):
        options.add_argument(argument)
    if os.getenv("CHROME_BINARY"):
        options.binary_location = os.environ["CHROME_BINARY"]
    driver = webdriver.Chrome(options=options, service=Service(os.getenv("CHROMEDRIVER") or None))
    driver.set_page_load_timeout(30)
    driver.get(base_url)
    yield driver
    driver.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    driver = item.funcargs.get("browser")
    if report.when == "call" and report.failed and driver:
        SCREENSHOTS.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"\W+", "_", item.name)
        driver.save_screenshot(str(SCREENSHOTS / f"{name}.png"))
