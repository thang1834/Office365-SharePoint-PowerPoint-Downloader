"""
Slide capture module for PowerPoint presentations.

This module handles the entire process of capturing slides from SharePoint
PowerPoint presentations, including navigation, screenshot capture, duplicate
detection, and PDF generation.
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    StaleElementReferenceException,
    ElementClickInterceptedException
)
from typing import Optional, List, Any, Tuple
import os
import logging
import time

# Optional dependency for progress bars
try:
    from tqdm import tqdm  # type: ignore
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    tqdm = None  # type: ignore

from .config import CaptureConfig, PDFConfig
from .image_utils import compare_images
from .pdf_generator import PDFGenerator
from .image_cache import ImageCache
from .exceptions import (
    PowerPointCaptureError,
    BrowserError,
    NavigationError,
    CaptureError,
    NetworkError,
    AuthenticationError,
    classify_error
)

logger = logging.getLogger(__name__)


class SlideCapture:
    """
    Main class for capturing slides from PowerPoint presentations.
    
    Handles the complete workflow:
    1. Loading the presentation URL
    2. Entering presentation mode
    3. Capturing screenshots of each slide
    4. Detecting duplicates and last slide
    5. Generating PDF from captured images
    """
    
    def __init__(self, capture_config: CaptureConfig, pdf_config: PDFConfig):
        """
        Initialize SlideCapture with configuration.
        
        Args:
            capture_config: Configuration for capture behavior
            pdf_config: Configuration for PDF generation
        """
        self.capture_config = capture_config
        self.pdf_generator = PDFGenerator(pdf_config)
        # LRU cache to reduce memory usage during image comparison
        self.image_cache = ImageCache(max_size=capture_config.image_cache_size)

    def find_and_click_present_button(self, driver: webdriver.Chrome) -> bool:
        """
        Find and click the Present button in the current frame.
        
        This method attempts to locate and click the Present button multiple
        times with retry logic. It also handles overlays and scrolls the
        button into view before clicking.
        
        Args:
            driver: Chrome WebDriver instance
            
        Returns:
            True if Present button was clicked successfully, False otherwise
        """
        for attempt in range(self.capture_config.max_attempts):
            try:
                # Wait for Present button to appear
                present_button = WebDriverWait(driver, self.capture_config.wait_timeout).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '[aria-label="Present"]'))
                )
                
                # Remove any overlays that might block the button
                driver.execute_script("""
                    const overlays = document.querySelectorAll('[role="dialog"], [class*="overlay"], [class*="modal"]');
                    overlays.forEach(overlay => overlay.remove());
                """)
                
                # Scroll button into view
                driver.execute_script(
                    "arguments[0].scrollIntoView({behavior: 'instant', block: 'center'});",
                    present_button
                )
                
                # Wait for button to be clickable
                WebDriverWait(driver, 2).until(EC.element_to_be_clickable(present_button))
                
                # Try clicking, fallback to JavaScript click if intercepted
                try:
                    present_button.click()
                except ElementClickInterceptedException:
                    driver.execute_script("arguments[0].click();", present_button)
                
                # Verify we entered presentation mode
                WebDriverWait(driver, 3).until(
                    lambda d: "view=present" in d.current_url.lower() or self._is_fullscreen(d)
                )
                
                return True
                
            except StaleElementReferenceException:
                # Element became stale, retry
                if attempt < self.capture_config.max_attempts - 1:
                    time.sleep(self.capture_config.duplicate_check_retry_delay)
                    continue
                logger.warning(f"Stale element on attempt {attempt + 1}")
            except TimeoutException:
                # Timeout waiting for button, retry
                if attempt < self.capture_config.max_attempts - 1:
                    time.sleep(self.capture_config.duplicate_check_retry_delay)
                    continue
                logger.warning(f"Timeout on attempt {attempt + 1}")
            except Exception as e:
                # Other errors, retry
                logger.warning(f"Click attempt {attempt + 1} failed: {str(e)}")
                if attempt < self.capture_config.max_attempts - 1:
                    time.sleep(self.capture_config.duplicate_check_retry_delay)
                    continue
        
        return False

    def _is_fullscreen(self, driver: webdriver.Chrome) -> bool:
        """
        Check if browser is in fullscreen mode.
        
        Checks multiple browser-specific fullscreen properties to determine
        if the page is in fullscreen mode.
        
        Args:
            driver: Chrome WebDriver instance
            
        Returns:
            True if in fullscreen mode, False otherwise
        """
        try:
            return driver.execute_script("""
                return document.fullscreenElement !== null || 
                       document.webkitFullscreenElement !== null ||
                       document.mozFullScreenElement !== null ||
                       document.msFullscreenElement !== null;
            """)
        except Exception:
            return False

    def try_click_present_button(self, driver: webdriver.Chrome) -> bool:
        """
        Try to click the Present button in main page and all iframes.
        
        PowerPoint presentations are often embedded in iframes, so this method
        searches both the main page and all iframes for the Present button.
        
        Args:
            driver: Chrome WebDriver instance
            
        Returns:
            True if Present button was found and clicked, False otherwise
        """
        try:
            logger.info("Looking for Present button in main page...")
            if self.find_and_click_present_button(driver):
                return True
            
            # Search in iframes if not found in main page
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            if not iframes:
                logger.info("No iframes found")
                return False
            
            for i, iframe in enumerate(iframes):
                try:
                    logger.info(f"Switching to iframe {i + 1}/{len(iframes)}...")
                    driver.switch_to.frame(iframe)
                    
                    if self.find_and_click_present_button(driver):
                        return True
                    
                except Exception as e:
                    logger.warning(f"Error processing iframe {i + 1}: {str(e)}")
                finally:
                    # Always return to default content
                    driver.switch_to.default_content()
            
            logger.error("Could not find clickable Present button in any location")
            return False
            
        except Exception as e:
            logger.error(f"Failed to click Present button: {str(e)}")
            return False

    def navigate_to_next_slide(self, driver: webdriver.Chrome) -> bool:
        """
        Navigate to the next slide using arrow key.
        
        Sends the right arrow key to advance to the next slide. Falls back
        to JavaScript event simulation if Selenium action fails.
        
        Args:
            driver: Chrome WebDriver instance
            
        Returns:
            True if navigation succeeded, False otherwise
        """
        try:
            # Use ActionChains to send arrow key
            actions = ActionChains(driver)
            actions.send_keys(Keys.ARROW_RIGHT)
            actions.pause(0.5)
            actions.perform()
            
            # Wait for page to be ready
            WebDriverWait(driver, 2).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            return True
        except Exception as e:
            logger.warning(f"Failed to send right arrow key: {str(e)}")
            # Fallback to JavaScript event
            try:
                driver.execute_script("""
                    var event = new KeyboardEvent('keydown', {
                        'key': 'ArrowRight',
                        'code': 'ArrowRight',
                        'keyCode': 39,
                        'which': 39,
                        'bubbles': true
                    });
                    document.dispatchEvent(event);
                """)
                WebDriverWait(driver, 2).until(
                    lambda d: d.execute_script('return document.readyState') == 'complete'
                )
                return True
            except Exception as e2:
                logger.error(f"Failed to simulate keypress: {str(e2)}")
                return False

    def wait_for_animation(self, driver: webdriver.Chrome) -> None:
        """
        Wait for page animations to complete using smart detection.
        
        Instead of fixed delays, this method monitors page source changes
        to detect when animations have finished. This makes capture faster
        and more reliable.
        
        Args:
            driver: Chrome WebDriver instance
        """
        try:
            old_source = driver.page_source
            time.sleep(self.capture_config.page_stability_check_interval)
            
            # If page source changed, wait for it to stabilize
            if old_source != driver.page_source:
                new_source = driver.page_source
                max_wait = 2.0
                waited = 0.0
                check_interval = 0.2
                
                # Keep checking until page source stabilizes
                while waited < max_wait:
                    time.sleep(check_interval)
                    waited += check_interval
                    current_source = driver.page_source
                    if current_source == new_source:
                        break
                    new_source = current_source
            else:
                # No changes detected, use default wait
                time.sleep(self.capture_config.animation_wait)
        except Exception as e:
            logger.debug(f"Animation wait interrupted: {e}, using default wait")
            time.sleep(self.capture_config.animation_wait)

    def _setup_capture(self, output_folder: str) -> None:
        """
        Setup output folder for capture.
        
        Creates the output directory if it doesn't exist.
        
        Args:
            output_folder: Path to output folder
        """
        if not os.path.exists(output_folder):
            os.makedirs(output_folder)
    
    def _load_presentation(self, driver: webdriver.Chrome, url: str) -> None:
        """
        Load PowerPoint presentation URL.
        
        Navigates to the URL and waits for page to load. Handles network
        errors and timeouts with appropriate error messages.
        
        Args:
            driver: Chrome WebDriver instance
            url: PowerPoint presentation URL
            
        Raises:
            NetworkError: If page load fails due to network issues
            BrowserError: If other browser errors occur
        """
        logger.info(f"Accessing PowerPoint page: {url}")
        try:
            driver.get(url)
            logger.info("Page loaded, waiting for ready state...")
        except TimeoutException as e:
            error = classify_error(e)
            logger.error(f"Network timeout: {error.message}")
            if error.suggestion:
                logger.info(error.suggestion)
            raise NetworkError("Page load timeout", error.suggestion) from e
        except Exception as e:
            classified_error = classify_error(e)
            logger.error(f"Failed to load URL: {classified_error.message}")
            if classified_error.suggestion:
                logger.info(classified_error.suggestion)
            raise classified_error from e
        
        # Wait for page to be fully loaded
        try:
            WebDriverWait(driver, self.capture_config.page_load_timeout).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            logger.info("Page ready state complete")
        except TimeoutException:
            logger.warning("Page load timeout, continuing anyway...")
    
    def _enter_presentation_mode(self, driver: webdriver.Chrome, output_folder: str) -> None:
        """
        Enter presentation mode by clicking Present button.
        
        Attempts to find and click the Present button. If unsuccessful,
        saves page source for debugging and raises an error.
        
        Args:
            driver: Chrome WebDriver instance
            output_folder: Output folder for saving debug files
            
        Raises:
            NavigationError: If Present button cannot be found or clicked
        """
        if not self.try_click_present_button(driver):
            # Save page source for debugging
            page_source_path = os.path.join(output_folder, 'page_source.html')
            with open(page_source_path, 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            logger.error(f"Page source saved to {page_source_path}")
            
            suggestion = (
                "Could not find or click Present button. Try:\n"
                "  - Verify the URL is a PowerPoint presentation\n"
                "  - Check if you have view permissions\n"
                "  - Try opening the presentation manually in browser first\n"
                "  - Check page_source.html for debugging"
            )
            raise NavigationError("Could not enter presentation mode", suggestion)
        
        # Wait a bit after entering presentation mode
        time.sleep(self.capture_config.post_present_wait)
    
    def _process_screenshot(
        self,
        screenshot_path: str,
        last_screenshot: Optional[str],
        consecutive_same_count: int,
        pbar: Optional[Any]
    ) -> Tuple[bool, bool, int]:
        """
        Process a single screenshot and compare with previous.
        
        Compares the current screenshot with the last one to detect duplicates.
        Uses image comparison to determine if we've reached the last slide.
        
        Args:
            screenshot_path: Path to current screenshot
            last_screenshot: Path to previous screenshot (None for first slide)
            consecutive_same_count: Current count of consecutive duplicate slides
            pbar: Progress bar instance (optional)
        
        Returns:
            Tuple of (is_duplicate, should_break, new_consecutive_count):
            - is_duplicate: True if current slide is duplicate of previous
            - should_break: True if we should stop capturing (last slide reached)
            - new_consecutive_count: Updated count of consecutive duplicates
        """
        if not last_screenshot:
            return False, False, 0
        
        # Get images from cache (reduces file I/O)
        current_img = self.image_cache.get(screenshot_path)
        last_img = self.image_cache.get(last_screenshot)
        
        # Compare images using configured method
        if compare_images(
            current_img,
            last_img,
            self.capture_config.image_diff_threshold,
            self.capture_config.use_perceptual_hash
        ):
            new_count = consecutive_same_count + 1
            if pbar:
                pbar.set_postfix({
                    'status': f'duplicate ({new_count}/{self.capture_config.consecutive_same_threshold})'
                })
            logger.info(
                f"Detected identical screenshot ({new_count}/"
                f"{self.capture_config.consecutive_same_threshold}), trying next slide..."
            )
            
            # If we've seen enough consecutive duplicates, we've reached the end
            if new_count >= self.capture_config.consecutive_same_threshold:
                logger.info("Confirmed last slide reached")
                return True, True, new_count
            
            return True, False, new_count
        
        return False, False, 0
    
    def _capture_all_slides(
        self,
        driver: webdriver.Chrome,
        output_folder: str
    ) -> List[str]:
        """
        Capture all slides in presentation.
        
        Main capture loop that:
        1. Captures screenshot of current slide
        2. Compares with previous slide to detect duplicates
        3. Navigates to next slide
        4. Stops when last slide is detected or navigation fails
        
        Args:
            driver: Chrome WebDriver instance
            output_folder: Output folder for screenshots
            
        Returns:
            List of screenshot file paths
        """
        slide_count = 0
        last_screenshot: Optional[str] = None
        screenshots: List[str] = []
        consecutive_same_count = 0
        max_consecutive_failures = 3
        consecutive_failures = 0
        
        logger.info("Starting slide capture...")
        
        # Initialize progress bar if available
        if TQDM_AVAILABLE:
            pbar = tqdm(desc="Capturing slides", unit="slide", dynamic_ncols=True)
        else:
            pbar = None
        
        try:
            while True:
                # Wait for page to be ready
                try:
                    WebDriverWait(driver, 5).until(
                        lambda d: d.execute_script('return document.readyState') == 'complete'
                    )
                except TimeoutException:
                    logger.warning("Page load timeout, continuing...")
                
                # Capture screenshot
                try:
                    screenshot_path = os.path.join(output_folder, f'slide_{slide_count:03d}.png')
                    self.wait_for_animation(driver)
                    driver.save_screenshot(screenshot_path)
                    consecutive_failures = 0  # Reset failure count on success
                except Exception as e:
                    consecutive_failures += 1
                    classified_error = classify_error(e)
                    logger.warning(f"Failed to capture slide {slide_count + 1}: {classified_error.message}")
                    
                    # Handle different error types
                    if isinstance(classified_error, NetworkError):
                        logger.info("Network issue detected, will retry...")
                    elif isinstance(classified_error, BrowserError):
                        logger.error("Browser error detected, stopping capture")
                        break
                    
                    # Stop if too many consecutive failures
                    if consecutive_failures >= max_consecutive_failures:
                        suggestion = (
                            f"Too many consecutive failures ({consecutive_failures}). "
                            "This might indicate:\n"
                            "  - Network connectivity issues\n"
                            "  - Browser problems\n"
                            "  - Presentation access issues\n"
                            "Try running with --debug for more details"
                        )
                        raise CaptureError(
                            f"Too many consecutive failures ({consecutive_failures})",
                            suggestion
                        )
                    continue
                
                # Compare with previous slide if not first slide
                if last_screenshot:
                    is_duplicate, should_break, new_count = self._process_screenshot(
                        screenshot_path, last_screenshot, consecutive_same_count, pbar
                    )
                    
                    # Stop if we've confirmed last slide
                    if should_break:
                        os.remove(screenshot_path)
                        break
                    
                    # If duplicate, remove it and try next slide
                    if is_duplicate:
                        consecutive_same_count = new_count
                        os.remove(screenshot_path)
                        
                        # Try to navigate to next slide
                        if not self.navigate_to_next_slide(driver):
                            break
                        continue
                    else:
                        consecutive_same_count = 0  # Reset count if not duplicate
                
                # Valid slide captured
                logger.info(f"Captured slide {slide_count + 1}")
                if pbar:
                    pbar.update(1)
                    pbar.set_postfix({'slides': slide_count + 1})
                last_screenshot = screenshot_path
                screenshots.append(screenshot_path)
                slide_count += 1
                
                # Navigate to next slide
                if not self.navigate_to_next_slide(driver):
                    break
        finally:
            if pbar:
                pbar.close()
        
        return screenshots
    
    def _create_pdf_with_filtering(self, screenshots: List[str], output_folder: str) -> None:
        """
        Create PDF after filtering out configured number of images.
        
        Removes the first N and last M images before creating PDF, as these
        are often title slides or blank slides that aren't needed.
        
        Args:
            screenshots: List of screenshot file paths
            output_folder: Output folder for PDF
        """
        if not screenshots:
            return
        
        pdf_screenshots = screenshots.copy()
        remove_first = self.capture_config.remove_first_n_images
        remove_last = self.capture_config.remove_last_n_images
        min_images = remove_first + remove_last
        
        # Only remove images if we have enough slides
        if len(pdf_screenshots) > min_images:
            images_to_remove = []
            
            # Remove first N images
            if remove_first > 0:
                first_images = pdf_screenshots[:remove_first]
                images_to_remove.extend(first_images)
                logger.info(f"Removing first {remove_first} image(s):")
                for img in first_images:
                    logger.info(f"  - {os.path.basename(img)}")
            
            # Remove last M images
            if remove_last > 0:
                last_images = pdf_screenshots[-remove_last:]
                images_to_remove.extend(last_images)
                logger.info(f"Removing last {remove_last} image(s):")
                for img in last_images:
                    logger.info(f"  - {os.path.basename(img)}")
            
            # Delete removed images from disk
            try:
                for img_path in images_to_remove:
                    os.remove(img_path)
            except Exception as e:
                logger.warning(f"Failed to remove some images: {str(e)}")
            
            # Update list for PDF creation
            pdf_screenshots = pdf_screenshots[remove_first:-remove_last if remove_last > 0 else None]
            logger.info(f"Creating PDF from {len(pdf_screenshots)} images (removed {len(images_to_remove)} total)")
        elif len(pdf_screenshots) > 0:
            logger.info(f"Not enough images to remove (total: {len(pdf_screenshots)}, need {min_images + 1}), creating PDF with all images")
        
        # Generate PDF from remaining images
        if pdf_screenshots:
            logger.info("Generating PDF...")
            if TQDM_AVAILABLE:
                pdf_pbar = tqdm(total=1, desc="Creating PDF", unit="file")
            pdf_path = os.path.join(output_folder, 'presentation.pdf')
            self.pdf_generator.create_pdf(
                pdf_screenshots,
                pdf_path,
                validate=self.capture_config.validate_images_before_pdf
            )
            if TQDM_AVAILABLE:
                pdf_pbar.update(1)
                pdf_pbar.close()
            logger.info(f"Presentation saved as PDF: {pdf_path}")
        else:
            logger.warning("No images remaining after removal, skipping PDF creation")
    
    def capture_slides(
        self,
        driver: webdriver.Chrome,
        url: str,
        output_folder: str
    ) -> List[str]:
        """
        Capture all slides from PowerPoint presentation.
        
        Main entry point for slide capture. Orchestrates the entire process:
        1. Setup output folder
        2. Load presentation URL
        3. Enter presentation mode
        4. Capture all slides
        5. Generate PDF
        
        Args:
            driver: Chrome WebDriver instance
            url: PowerPoint presentation URL
            output_folder: Output folder for screenshots and PDF
        
        Returns:
            List of screenshot file paths
        
        Raises:
            NetworkError: If network issues occur
            BrowserError: If browser errors occur
            NavigationError: If navigation fails
            CaptureError: If capture process fails
        """
        try:
            self._setup_capture(output_folder)
            self._load_presentation(driver, url)
            self._enter_presentation_mode(driver, output_folder)
            screenshots = self._capture_all_slides(driver, output_folder)
            self._create_pdf_with_filtering(screenshots, output_folder)
            
            logger.info(f"Total slides captured: {len(screenshots)}")
            return screenshots
        except (NetworkError, BrowserError, NavigationError) as e:
            logger.error(f"Critical error: {e.message}")
            if e.suggestion:
                logger.info(e.suggestion)
            raise
        except CaptureError as e:
            logger.error(f"Capture error: {e.message}")
            if e.suggestion:
                logger.info(e.suggestion)
            raise
        finally:
            # Always clear cache to free memory
            self.image_cache.clear()
