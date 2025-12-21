"""
Image cache module.

Implements LRU (Least Recently Used) cache for PIL Image objects.
Reduces file I/O and memory usage by caching recently accessed images.
"""

from PIL import Image
from typing import Optional, Dict
import logging
from collections import OrderedDict

logger = logging.getLogger(__name__)


class ImageCache:
    """
    LRU cache for images to reduce file I/O and memory usage.
    
    Automatically evicts least recently used images when cache is full.
    Properly closes images when they are evicted or cache is cleared.
    """
    
    def __init__(self, max_size: int = 5):
        """
        Initialize image cache.
        
        Args:
            max_size: Maximum number of images to keep in cache
        """
        self.cache: OrderedDict[str, Image.Image] = OrderedDict()
        self.max_size = max_size
    
    def get(self, path: str) -> Image.Image:
        """
        Get image from cache or load it.
        
        If image is in cache, moves it to end (most recently used).
        If not in cache, loads it and adds to cache.
        Evicts oldest image if cache is full.
        
        Args:
            path: Path to image file
        
        Returns:
            PIL Image object
        """
        if path in self.cache:
            # Move to end (most recently used)
            self.cache.move_to_end(path)
            return self.cache[path]
        
        # Cache is full, evict oldest
        if len(self.cache) >= self.max_size:
            oldest_path, oldest_img = self.cache.popitem(last=False)
            oldest_img.close()
            logger.debug(f"Removed {oldest_path} from cache")
        
        # Load and cache new image
        img = Image.open(path)
        self.cache[path] = img
        return img
    
    def clear(self) -> None:
        """
        Clear all cached images and close them.
        
        Ensures all image files are properly closed to free memory.
        """
        for path, img in self.cache.items():
            try:
                img.close()
            except Exception as e:
                logger.warning(f"Error closing image {path}: {e}")
        self.cache.clear()
    
    def __del__(self):
        """
        Cleanup on deletion.
        
        Ensures cache is cleared when object is destroyed.
        """
        self.clear()
