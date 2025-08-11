from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

import time


class YouTubeChannelScraper:
    def __init__(self, headless=True):
        """Initialize the scraper with Chrome options."""
        self.options = Options()
        self.options.add_argument("--start-maximized")

        # Enable headless mode if specified
        if headless:
            self.options.add_argument("--headless")

        self.options.add_experimental_option("useAutomationExtension", False)
        self.options.add_experimental_option("excludeSwitches", ["enable-automation"])

        self.xpath = """//*[@id="page-header"]/yt-page-header-renderer/yt-page-header-view-model/div/div[1]/
        yt-decorated-avatar-view-model/yt-avatar-shape/div/div/div/img"""
        # Setup the WebDriver
        self.driver = webdriver.Chrome(options=self.options)
        self.wait = WebDriverWait(self.driver, 10)

    def scrape_channel_image(self, url) -> str:
        """Scrape the channel image from the given YouTube URL."""
        self.driver.get(url)
        time.sleep(3)  # Allow time for the page to load

        try:
            # Locate the profile picture using a more flexible selector
            self.wait.until(EC.presence_of_element_located((By.XPATH, self.xpath)))
            element = self.driver.find_element(
                By.XPATH,
                self.xpath,
            )
            pic_url = element.get_attribute("src")
            return pic_url
        except NoSuchElementException:
            print("Error: Profile picture not found.")
            return None

    def close(self):
        """Close the WebDriver."""
        self.driver.quit()
