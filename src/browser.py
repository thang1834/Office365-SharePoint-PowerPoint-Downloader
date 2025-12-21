"""
Browser management module.

This module handles Chrome WebDriver initialization, configuration, and cleanup.
Supports using existing Chrome profiles for authentication persistence.
"""

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException, WebDriverException
from typing import Optional, Any, Type
import logging

from .config import BrowserConfig
from .exceptions import BrowserError, classify_error

logger = logging.getLogger(__name__)


class BrowserManager:
    """
    Manages Chrome WebDriver lifecycle.
    
    Provides context manager support for automatic browser cleanup.
    Handles Chrome profile configuration for authentication persistence.
    """
    
    def __init__(self, config: BrowserConfig):
        """
        Initialize BrowserManager with configuration.
        
        Args:
            config: Browser configuration settings
        """
        self.config = config
        self.driver: Optional[webdriver.Chrome] = None

    def create_driver(self) -> webdriver.Chrome:
        """
        Create and configure Chrome WebDriver instance.
        
        Sets up Chrome options including:
        - Window size and headless mode
        - User profile for authentication
        - Disable automation flags
        - Notification and infobar settings
        
        Returns:
            Configured Chrome WebDriver instance
            
        Raises:
            BrowserError: If driver creation fails
        """
        chrome_options = Options()
        
        logger.debug(f"Creating Chrome driver with use_existing_profile={self.config.use_existing_profile}")
        
        # Headless mode configuration
        if self.config.headless:
            chrome_options.add_argument('--headless')
        
        # Window size configuration
        chrome_options.add_argument(f'--window-size={self.config.window_width},{self.config.window_height}')
        chrome_options.add_argument('--start-maximized')
        
        # UI customization
        if self.config.disable_infobars:
            chrome_options.add_argument('--disable-infobars')
        
        if self.config.disable_notifications:
            chrome_options.add_argument('--disable-notifications')
        
        # Chrome profile configuration for authentication
        if self.config.use_existing_profile:
            if self.config.user_data_dir:
                # Use custom profile directory
                chrome_options.add_argument(f'--user-data-dir={self.config.user_data_dir}')
            else:
                # Use default Chrome profile based on OS
                import os
                import platform
                if platform.system() == "Windows":
                    default_profile = os.path.expanduser(r"~\AppData\Local\Google\Chrome\User Data")
                elif platform.system() == "Darwin":
                    default_profile = os.path.expanduser("~/Library/Application Support/Google/Chrome")
                else:
                    default_profile = os.path.expanduser("~/.config/google-chrome")
                
                if os.path.exists(default_profile):
                    chrome_options.add_argument(f'--user-data-dir={default_profile}')
                    chrome_options.add_argument('--profile-directory=Default')
                    logger.info("Using existing Chrome profile for authentication")
                    logger.warning("IMPORTANT: Close all Chrome windows before running, otherwise profile will be locked!")
                else:
                    logger.warning("Chrome profile not found, will need to login")
        
        # Disable automation detection
        chrome_options.add_experimental_option('excludeSwitches', ['enable-automation'])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # Create driver with error handling
        try:
            logger.info("Initializing Chrome WebDriver...")
            driver = webdriver.Chrome(options=chrome_options)
            logger.info("Chrome WebDriver initialized successfully")
            driver.maximize_window()
            return driver
        except WebDriverException as e:
            # Classify and handle WebDriver-specific errors
            classified_error = classify_error(e)
            logger.error(f"Failed to create Chrome driver: {classified_error.message}")
            if classified_error.suggestion:
                logger.info(classified_error.suggestion)
            raise BrowserError(
                f"Failed to create Chrome driver: {str(e)}",
                classified_error.suggestion or "Make sure Chrome browser is installed and ChromeDriver is available"
            ) from e
        except Exception as e:
            # Handle unexpected errors
            classified_error = classify_error(e)
            logger.error(f"Unexpected error creating Chrome driver: {classified_error.message}")
            if classified_error.suggestion:
                logger.info(classified_error.suggestion)
            raise BrowserError(
                f"Unexpected error creating Chrome driver: {str(e)}",
                classified_error.suggestion
            ) from e

    def __enter__(self):
        """
        Context manager entry.
        
        Creates and returns the WebDriver instance.
        
        Returns:
            Chrome WebDriver instance
        """
        self.driver = self.create_driver()
        return self.driver

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_val: Optional[BaseException],
        exc_tb: Optional[Any]
    ) -> bool:
        """
        Context manager exit.
        
        Ensures browser is properly closed even if errors occur.
        
        Args:
            exc_type: Exception type (if any)
            exc_val: Exception value (if any)
            exc_tb: Exception traceback (if any)
            
        Returns:
            False to allow exceptions to propagate
        """
        if self.driver:
            try:
                self.driver.quit()
            except Exception as e:
                logger.warning(f"Error closing browser: {str(e)}")
        return False
