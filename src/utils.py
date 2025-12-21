"""
General utility functions.

Provides retry mechanisms with exponential backoff for robust error handling.
"""

from typing import Callable, TypeVar, Optional
import time
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')


def retry_with_backoff(
    func: Callable[[], T],
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 10.0,
    backoff_factor: float = 2.0
) -> T:
    """
    Retry a function with exponential backoff.
    
    Useful for handling transient errors like network timeouts.
    Delay increases exponentially: base_delay, base_delay*2, base_delay*4, etc.
    
    Args:
        func: Function to retry (must be callable with no arguments)
        max_attempts: Maximum number of attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds (caps exponential growth)
        backoff_factor: Multiplier for delay on each retry
    
    Returns:
        Result of function call
    
    Raises:
        Last exception if all attempts fail
    """
    last_exception: Optional[Exception] = None
    
    for attempt in range(max_attempts):
        try:
            return func()
        except Exception as e:
            last_exception = e
            if attempt < max_attempts - 1:
                # Calculate delay with exponential backoff
                delay = min(base_delay * (backoff_factor ** attempt), max_delay)
                logger.debug(f"Attempt {attempt + 1} failed: {e}, retrying in {delay:.2f}s...")
                time.sleep(delay)
            else:
                logger.error(f"All {max_attempts} attempts failed")
    
    if last_exception:
        raise last_exception
    raise RuntimeError("Retry failed with unknown error")
