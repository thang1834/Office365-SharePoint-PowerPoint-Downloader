"""
Image comparison utilities.

Provides functions for comparing images using perceptual hash or pixel-based methods.
Perceptual hash is more accurate for detecting similar images with minor differences.
"""

from PIL import Image
from typing import Tuple, Optional
import logging

# Optional dependency for perceptual hashing
try:
    import imagehash
    IMAGEHASH_AVAILABLE = True
except ImportError:
    IMAGEHASH_AVAILABLE = False
    logging.warning("imagehash not available, using basic comparison")

logger = logging.getLogger(__name__)


def compare_images(
    img1: Image.Image,
    img2: Image.Image,
    threshold: float = 2.0,
    use_perceptual_hash: bool = True
) -> bool:
    """
    Compare two images to determine if they are similar.
    
    Uses perceptual hash if available, otherwise falls back to pixel comparison.
    Perceptual hash is better at detecting similar images even with minor differences.
    
    Args:
        img1: First image
        img2: Second image
        threshold: Percentage difference threshold (default: 2.0%)
        use_perceptual_hash: Use perceptual hash for comparison (default: True)
    
    Returns:
        True if images are similar, False otherwise
    """
    if img1.size != img2.size:
        return False
    
    if use_perceptual_hash and IMAGEHASH_AVAILABLE:
        return _compare_with_perceptual_hash(img1, img2)
    else:
        return _compare_with_pixels(img1, img2, threshold)


def _compare_with_perceptual_hash(img1: Image.Image, img2: Image.Image) -> bool:
    """
    Compare images using perceptual hash (more accurate for similar images).
    
    Perceptual hash creates a hash that represents the visual appearance of an image.
    Images with similar content will have similar hashes, even if pixels differ slightly.
    
    Args:
        img1: First image
        img2: Second image
    
    Returns:
        True if images are similar (hamming distance <= 5), False otherwise
    """
    try:
        hash1 = imagehash.average_hash(img1)
        hash2 = imagehash.average_hash(img2)
        
        hamming_distance = hash1 - hash2
        
        # Perceptual hash threshold: 5 means images are very similar
        # Lower threshold = stricter comparison
        # Hamming distance of 0-5 typically indicates very similar images
        return hamming_distance <= 5
    except Exception as e:
        logger.warning(f"Perceptual hash comparison failed: {e}, falling back to pixel comparison")
        return _compare_with_pixels(img1, img2, 2.0)


def _compare_with_pixels(img1: Image.Image, img2: Image.Image, threshold: float) -> bool:
    """
    Compare images using pixel difference (fallback method).
    
    Resizes images to half size and converts to grayscale for faster comparison.
    Calculates percentage of pixels that differ by more than 25 intensity levels.
    
    Args:
        img1: First image
        img2: Second image
        threshold: Percentage difference threshold
    
    Returns:
        True if images are similar (difference < threshold), False otherwise
    """
    # Resize to half size for faster comparison
    size = (img1.size[0] // 2, img1.size[1] // 2)
    img1_gray = img1.convert('L').resize(size)
    img2_gray = img2.convert('L').resize(size)
    
    # Get pixel data
    data1 = list(img1_gray.getdata())
    data2 = list(img2_gray.getdata())
    
    # Count different pixels (difference > 25 intensity levels)
    total_pixels = len(data1)
    diff_pixels = sum(1 for i in range(total_pixels) if abs(data1[i] - data2[i]) > 25)
    
    # Calculate difference percentage
    diff_percentage = (diff_pixels / total_pixels) * 100
    
    return diff_percentage < threshold


def calculate_image_similarity(img1: Image.Image, img2: Image.Image) -> float:
    """
    Calculate similarity percentage between two images.
    
    Returns a value between 0-100, where 100 means identical images.
    Uses perceptual hash if available, otherwise uses pixel comparison.
    
    Args:
        img1: First image
        img2: Second image
    
    Returns:
        Similarity percentage (0-100)
    """
    if img1.size != img2.size:
        return 0.0
    
    # Use perceptual hash if available
    if IMAGEHASH_AVAILABLE:
        try:
            hash1 = imagehash.average_hash(img1)
            hash2 = imagehash.average_hash(img2)
            hamming_distance = hash1 - hash2
            
            # Convert hamming distance to similarity percentage
            # Max hamming distance for average_hash is 64
            similarity = (1 - hamming_distance / 64) * 100
            return max(0.0, similarity)
        except Exception:
            pass
    
    # Fallback to pixel comparison
    size = (img1.size[0] // 2, img1.size[1] // 2)
    img1_gray = img1.convert('L').resize(size)
    img2_gray = img2.convert('L').resize(size)
    
    data1 = list(img1_gray.getdata())
    data2 = list(img2_gray.getdata())
    
    total_pixels = len(data1)
    diff_pixels = sum(1 for i in range(total_pixels) if abs(data1[i] - data2[i]) > 25)
    
    similarity = ((total_pixels - diff_pixels) / total_pixels) * 100
    return similarity
