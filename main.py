"""
Main entry point for PowerPoint capture application.

Handles command-line argument parsing, configuration loading,
and orchestrates the capture process.
"""

import argparse
import logging
import sys
from urllib.parse import urlparse

from src.browser import BrowserManager
from src.capture import SlideCapture
from src.config import Config, BrowserConfig, CaptureConfig, PDFConfig
from src.exceptions import (
    PowerPointCaptureError,
    BrowserError,
    NavigationError,
    CaptureError,
    NetworkError,
    AuthenticationError
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('powerpoint_capture.log')
    ]
)

logger = logging.getLogger(__name__)


def validate_url(url: str) -> bool:
    """
    Validate if URL is properly formatted.
    
    Checks that URL has both scheme (http/https) and netloc (domain).
    
    Args:
        url: URL string to validate
    
    Returns:
        True if URL is valid, False otherwise
    """
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def main():
    """
    Main function to run the PowerPoint capture application.
    
    Parses command-line arguments, loads configuration, and runs capture process.
    Handles all errors with appropriate logging and user-friendly messages.
    """
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Capture PowerPoint presentations from SharePoint and convert to PDF'
    )
    parser.add_argument(
        'url',
        type=str,
        nargs='?',
        default=None,
        help='SharePoint PowerPoint page URL (optional, will prompt if not provided)'
    )
    parser.add_argument(
        '-o', '--output',
        type=str,
        default='slides',
        help='Output folder name (default: slides)'
    )
    parser.add_argument(
        '--headless',
        action='store_true',
        help='Run browser in headless mode'
    )
    parser.add_argument(
        '--no-profile',
        action='store_true',
        help='Do not use existing Chrome profile (will need to login each time)'
    )
    parser.add_argument(
        '--user-data-dir',
        type=str,
        default=None,
        help='Custom Chrome user data directory path'
    )
    parser.add_argument(
        '--window-width',
        type=int,
        default=1920,
        help='Browser window width (default: 1920)'
    )
    parser.add_argument(
        '--window-height',
        type=int,
        default=1080,
        help='Browser window height (default: 1080)'
    )
    parser.add_argument(
        '--wait-timeout',
        type=int,
        default=10,
        help='Wait timeout in seconds (default: 10)'
    )
    parser.add_argument(
        '--animation-wait',
        type=float,
        default=2.0,
        help='Animation wait time in seconds (default: 2.0)'
    )
    parser.add_argument(
        '--pdf-resolution',
        type=float,
        default=100.0,
        help='PDF resolution (default: 100.0)'
    )
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug mode'
    )
    parser.add_argument(
        '-c', '--config',
        type=str,
        default=None,
        help='Path to JSON configuration file'
    )
    parser.add_argument(
        '--save-config',
        type=str,
        default=None,
        metavar='PATH',
        help='Save current configuration to JSON file'
    )
    
    args = parser.parse_args()
    
    # Enable debug logging if requested
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Get URL from argument or prompt
    url = args.url
    if not url:
        url = input("Enter SharePoint PowerPoint page URL: ").strip()
        if not url:
            logger.error("URL cannot be empty")
            sys.exit(1)
    
    # Validate URL format
    if not validate_url(url):
        logger.error(f"Invalid URL: {url}")
        sys.exit(1)
    
    # Load configuration
    if args.config:
        config = Config.from_file(args.config)
        logger.info(f"Loaded configuration from {args.config}")
    else:
        config = Config.default()
    
    # Save config if requested (and exit)
    if args.save_config:
        config.to_file(args.save_config)
        logger.info(f"Configuration saved to {args.save_config}")
        return
    
    # Apply CLI argument overrides to config
    config.browser.window_width = args.window_width
    config.browser.window_height = args.window_height
    config.browser.headless = args.headless
    if args.no_profile:
        config.browser.use_existing_profile = False
    if args.user_data_dir:
        config.browser.user_data_dir = args.user_data_dir
    config.capture.wait_timeout = args.wait_timeout
    config.capture.animation_wait = args.animation_wait
    config.pdf.resolution = args.pdf_resolution
    config.output_folder = args.output
    config.debug = args.debug
    
    # Run capture process
    try:
        logger.info(f"Starting capture for URL: {url}")
        logger.info(f"Output folder: {config.output_folder}")
        logger.info(f"Browser config: headless={config.browser.headless}, use_existing_profile={config.browser.use_existing_profile}")
        
        # Use context manager to ensure browser cleanup
        with BrowserManager(config.browser) as driver:
            capture = SlideCapture(config.capture, config.pdf)
            screenshots = capture.capture_slides(driver, url, config.output_folder)
            
            if screenshots:
                logger.info(f"Successfully captured {len(screenshots)} slides")
            else:
                logger.warning("No slides were captured")
                sys.exit(1)
                
    except KeyboardInterrupt:
        logger.info("\nProgram interrupted by user")
        sys.exit(0)
    except (BrowserError, NavigationError, NetworkError, AuthenticationError) as e:
        # Critical errors with suggestions
        logger.error(f"Error: {e.message}")
        if e.suggestion:
            logger.info(e.suggestion)
        if args.debug and e.context:
            logger.debug(f"Error context: {e.context}")
        sys.exit(1)
    except CaptureError as e:
        # Capture-specific errors
        logger.error(f"Capture error: {e.message}")
        if e.suggestion:
            logger.info(e.suggestion)
        sys.exit(1)
    except PowerPointCaptureError as e:
        # Generic PowerPoint errors
        logger.error(f"Error: {e.message}")
        if e.suggestion:
            logger.info(e.suggestion)
        sys.exit(1)
    except Exception as e:
        # Unexpected errors
        logger.error(f"Unexpected error: {str(e)}", exc_info=args.debug)
        logger.info("Run with --debug for more details")
        sys.exit(1)


if __name__ == "__main__":
    main()
