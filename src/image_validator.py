"""
Image validation module.

Provides functions to validate image files before PDF creation.
Checks for file existence, corruption, and valid dimensions.
"""

from PIL import Image
from typing import List
import logging
import os

logger = logging.getLogger(__name__)


def validate_image(image_path: str) -> bool:
    """
    Validate that an image file is readable and not corrupted.
    
    Checks:
    - File exists
    - File can be opened and verified
    - Image has valid dimensions (not 0x0)
    
    Args:
        image_path: Path to image file
    
    Returns:
        True if image is valid, False otherwise
    """
    if not os.path.exists(image_path):
        logger.warning(f"Image file does not exist: {image_path}")
        return False
    
    try:
        # Verify image integrity
        with Image.open(image_path) as img:
            img.verify()
        
        # Check dimensions (verify() closes the file, so reopen)
        with Image.open(image_path) as img:
            if img.size[0] == 0 or img.size[1] == 0:
                logger.warning(f"Image has invalid dimensions: {image_path}")
                return False
        
        return True
    except Exception as e:
        logger.warning(f"Invalid or corrupted image {image_path}: {str(e)}")
        return False


def validate_images(image_paths: List[str]) -> List[str]:
    """
    Validate a list of image files and return only valid ones.
    
    Filters out invalid or corrupted images before PDF creation.
    Logs warnings for invalid images.
    
    Args:
        image_paths: List of image file paths
    
    Returns:
        List of valid image file paths
    """
    valid_images = []
    invalid_count = 0
    
    for img_path in image_paths:
        if validate_image(img_path):
            valid_images.append(img_path)
        else:
            invalid_count += 1
    
    if invalid_count > 0:
        logger.warning(f"Found {invalid_count} invalid image(s), removed from PDF")
    
    return valid_images
