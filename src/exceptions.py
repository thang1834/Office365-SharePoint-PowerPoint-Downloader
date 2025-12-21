"""
Custom exception classes for better error handling.

Provides specific exception types with helpful suggestions for users.
Automatically classifies errors and provides context-aware solutions.
"""

from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class PowerPointCaptureError(Exception):
    """
    Base exception for PowerPoint capture errors.
    
    All custom exceptions inherit from this class.
    Includes message, suggestion, and context for better error handling.
    """
    
    def __init__(self, message: str, suggestion: Optional[str] = None, context: Optional[Dict[str, Any]] = None):
        """
        Initialize exception with message and optional suggestion.
        
        Args:
            message: Error message
            suggestion: Helpful suggestion for resolving the error
            context: Additional context information
        """
        super().__init__(message)
        self.message = message
        self.suggestion = suggestion
        self.context = context or {}
    
    def __str__(self) -> str:
        """Format exception with suggestion if available."""
        result = self.message
        if self.suggestion:
            result += f"\nSuggestion: {self.suggestion}"
        return result


class BrowserError(PowerPointCaptureError):
    """Browser-related errors (WebDriver, Chrome, etc.)."""
    pass


class NavigationError(PowerPointCaptureError):
    """Navigation-related errors (URL loading, page navigation, etc.)."""
    pass


class CaptureError(PowerPointCaptureError):
    """Slide capture errors (screenshot, duplicate detection, etc.)."""
    pass


class PDFGenerationError(PowerPointCaptureError):
    """PDF generation errors (image processing, file writing, etc.)."""
    pass


class NetworkError(PowerPointCaptureError):
    """Network-related errors (timeouts, connection issues, etc.)."""
    pass


class AuthenticationError(PowerPointCaptureError):
    """Authentication errors (login failures, session expiry, etc.)."""
    pass


def classify_error(error: Exception) -> PowerPointCaptureError:
    """
    Classify and wrap an exception with appropriate error type.
    
    Analyzes error message and type to determine the most appropriate
    exception class and provides helpful suggestions.
    
    Args:
        error: Original exception
    
    Returns:
        Classified PowerPointCaptureError with suggestion
    """
    error_str = str(error).lower()
    error_type = type(error).__name__
    
    # Network errors
    if "network" in error_str or "connection" in error_str or "timeout" in error_str:
        suggestion = (
            "Check your internet connection. "
            "If the issue persists, try:\n"
            "  - Verify the URL is accessible\n"
            "  - Check firewall/proxy settings\n"
            "  - Increase wait_timeout in config"
        )
        return NetworkError(str(error), suggestion)
    
    # Authentication errors
    if "authentication" in error_str or "login" in error_str or "unauthorized" in error_str:
        suggestion = (
            "Authentication failed. Try:\n"
            "  - Ensure you're logged into Office365 in Chrome\n"
            "  - Close Chrome and run with --no-profile to login fresh\n"
            "  - Check if your session has expired"
        )
        return AuthenticationError(str(error), suggestion)
    
    # Browser errors
    if "webdriver" in error_str or "chrome" in error_str or "browser" in error_str:
        suggestion = (
            "Browser error. Try:\n"
            "  - Ensure Chrome is installed\n"
            "  - Close all Chrome windows before running\n"
            "  - Check ChromeDriver compatibility"
        )
        return BrowserError(str(error), suggestion)
    
    # Navigation errors
    if "present" in error_str or "button" in error_str or "click" in error_str:
        suggestion = (
            "Could not enter presentation mode. Try:\n"
            "  - Verify the URL is a PowerPoint presentation\n"
            "  - Check if you have view permissions\n"
            "  - Try opening the presentation manually first"
        )
        return NavigationError(str(error), suggestion)
    
    # PDF generation errors
    if "pdf" in error_str or "image" in error_str:
        suggestion = (
            "PDF generation error. Try:\n"
            "  - Check if images are valid\n"
            "  - Ensure sufficient disk space\n"
            "  - Verify image file permissions"
        )
        return PDFGenerationError(str(error), suggestion)
    
    # Default error
    suggestion = (
        "Unexpected error occurred. Try:\n"
        "  - Run with --debug for detailed logs\n"
        "  - Check powerpoint_capture.log for details\n"
        "  - Verify all dependencies are installed"
    )
    return CaptureError(str(error), suggestion)
