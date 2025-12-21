"""
Configuration management module.

Defines configuration classes for browser, capture, and PDF settings.
Supports loading from JSON files and environment variables.
"""

from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any
import os
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class BrowserConfig:
    """
    Browser configuration settings.
    
    Attributes:
        window_width: Browser window width in pixels
        window_height: Browser window height in pixels
        headless: Run browser in headless mode
        disable_infobars: Disable Chrome infobars
        disable_notifications: Disable browser notifications
        user_data_dir: Custom Chrome user data directory path
        use_existing_profile: Use existing Chrome profile for authentication
    """
    window_width: int = 1920
    window_height: int = 1080
    headless: bool = False
    disable_infobars: bool = True
    disable_notifications: bool = True
    user_data_dir: Optional[str] = None
    use_existing_profile: bool = False

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BrowserConfig":
        """
        Create BrowserConfig from dictionary.
        
        Filters out unknown keys and handles None values for Optional fields.
        
        Args:
            data: Dictionary with configuration values
            
        Returns:
            BrowserConfig instance
        """
        filtered_data = {}
        for k, v in data.items():
            if k in cls.__annotations__:
                if v is None and cls.__annotations__[k] == Optional[str]:
                    filtered_data[k] = None
                else:
                    filtered_data[k] = v
        return cls(**filtered_data)


@dataclass
class CaptureConfig:
    """
    Slide capture configuration settings.
    
    Attributes:
        max_attempts: Maximum retry attempts for operations
        wait_timeout: Timeout for element waits (seconds)
        page_load_timeout: Timeout for page loads (seconds)
        animation_wait: Default wait time for animations (seconds)
        consecutive_same_threshold: Number of duplicate slides before stopping
        image_diff_threshold: Image difference threshold for comparison (%)
        use_perceptual_hash: Use perceptual hash for image comparison
        post_present_wait: Wait time after entering presentation mode (seconds)
        page_stability_check_interval: Interval for checking page stability (seconds)
        duplicate_check_retry_delay: Delay between retry attempts (seconds)
        image_cache_size: Maximum number of images to cache in memory
        remove_first_n_images: Number of first images to remove before PDF
        remove_last_n_images: Number of last images to remove before PDF
        validate_images_before_pdf: Validate images before PDF creation
    """
    max_attempts: int = 3
    wait_timeout: int = 10
    page_load_timeout: int = 30
    animation_wait: float = 2.0
    consecutive_same_threshold: int = 10
    image_diff_threshold: float = 2.0
    use_perceptual_hash: bool = True
    post_present_wait: float = 2.0
    page_stability_check_interval: float = 0.5
    duplicate_check_retry_delay: float = 1.0
    image_cache_size: int = 5
    remove_first_n_images: int = 1
    remove_last_n_images: int = 2
    validate_images_before_pdf: bool = True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CaptureConfig":
        """
        Create CaptureConfig from dictionary.
        
        Args:
            data: Dictionary with configuration values
            
        Returns:
            CaptureConfig instance
        """
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


@dataclass
class PDFConfig:
    """
    PDF generation configuration settings.
    
    Attributes:
        resolution: PDF resolution in DPI
        output_format: Output file format (always "PDF")
    """
    resolution: float = 100.0
    output_format: str = "PDF"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PDFConfig":
        """
        Create PDFConfig from dictionary.
        
        Args:
            data: Dictionary with configuration values
            
        Returns:
            PDFConfig instance
        """
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


@dataclass
class Config:
    """
    Main configuration class containing all sub-configurations.
    
    Attributes:
        browser: Browser configuration
        capture: Capture configuration
        pdf: PDF configuration
        output_folder: Default output folder for screenshots and PDF
        debug: Enable debug logging
    """
    browser: BrowserConfig
    capture: CaptureConfig
    pdf: PDFConfig
    output_folder: str = "slides"
    debug: bool = False

    @classmethod
    def default(cls) -> "Config":
        """
        Create default configuration.
        
        Reads OUTPUT_FOLDER and DEBUG from environment variables if available.
        
        Returns:
            Config instance with default values
        """
        return cls(
            browser=BrowserConfig(),
            capture=CaptureConfig(),
            pdf=PDFConfig(),
            output_folder=os.getenv("OUTPUT_FOLDER", "slides"),
            debug=os.getenv("DEBUG", "false").lower() == "true"
        )

    @classmethod
    def from_file(cls, config_path: str) -> "Config":
        """
        Load configuration from JSON file.
        
        If file is not found or invalid, falls back to default configuration.
        
        Args:
            config_path: Path to JSON configuration file
        
        Returns:
            Config object loaded from file or default if loading fails
        """
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            browser_config = BrowserConfig.from_dict(data.get("browser", {}))
            capture_config = CaptureConfig.from_dict(data.get("capture", {}))
            pdf_config = PDFConfig.from_dict(data.get("pdf", {}))
            
            return cls(
                browser=browser_config,
                capture=capture_config,
                pdf=pdf_config,
                output_folder=data.get("output_folder", "slides"),
                debug=data.get("debug", False)
            )
        except FileNotFoundError:
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return cls.default()
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {e}, using defaults")
            return cls.default()
        except Exception as e:
            logger.error(f"Error loading config file: {e}, using defaults")
            return cls.default()

    def to_file(self, config_path: str) -> None:
        """
        Save configuration to JSON file.
        
        Args:
            config_path: Path to save JSON configuration file
        """
        try:
            config_dict = {
                "browser": asdict(self.browser),
                "capture": asdict(self.capture),
                "pdf": asdict(self.pdf),
                "output_folder": self.output_folder,
                "debug": self.debug
            }
            
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config_dict, f, indent=2)
            
            logger.info(f"Configuration saved to {config_path}")
        except Exception as e:
            logger.error(f"Error saving config file: {e}")
