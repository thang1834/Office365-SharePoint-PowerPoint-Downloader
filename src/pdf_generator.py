"""
PDF generation module.

Handles combining multiple images into a single PDF file.
Uses lazy loading to reduce memory usage during PDF creation.
"""

from PIL import Image
from typing import List
import logging
import os

from .config import PDFConfig
from .image_validator import validate_images
from .exceptions import PDFGenerationError, classify_error

logger = logging.getLogger(__name__)


class PDFGenerator:
    """
    Generates PDF files from image files.
    
    Uses lazy loading to open images only when needed, reducing memory usage.
    Properly closes all image files after PDF creation.
    """
    
    def __init__(self, config: PDFConfig):
        """
        Initialize PDFGenerator with configuration.
        
        Args:
            config: PDF configuration settings
        """
        self.config = config

    def create_pdf(
        self,
        image_files: List[str],
        output_file: str,
        validate: bool = True
    ) -> bool:
        """
        Combine images into a single PDF file.
        
        Opens images lazily and ensures all files are properly closed after creation.
        Optionally validates images before PDF creation.
        
        Args:
            image_files: List of image file paths
            output_file: Output PDF file path
            validate: Whether to validate images before creating PDF
        
        Returns:
            True if successful, False otherwise
        """
        if not image_files:
            logger.warning("No images to convert to PDF")
            return False
        
        # Validate images if requested
        if validate:
            logger.info("Validating images before PDF creation...")
            image_files = validate_images(image_files)
            if not image_files:
                logger.error("No valid images to convert to PDF")
                return False
        
        try:
            logger.info(f"Generating PDF from {len(image_files)} images...")
            
            # Open first image (required for PIL PDF creation)
            first_image = Image.open(image_files[0])
            remaining_images = []
            
            try:
                # Lazy load remaining images
                for img_path in image_files[1:]:
                    remaining_images.append(Image.open(img_path))
                
                # Save as PDF with all images
                first_image.save(
                    output_file,
                    "PDF",
                    resolution=self.config.resolution,
                    save_all=True,
                    append_images=remaining_images
                )
                
                logger.info(f"PDF saved to {output_file}")
                return True
            finally:
                # Always close all images to free memory
                first_image.close()
                for img in remaining_images:
                    img.close()
                    
        except Exception as e:
            # Classify and handle errors with suggestions
            classified_error = classify_error(e)
            logger.error(f"Failed to create PDF: {classified_error.message}")
            if classified_error.suggestion:
                logger.info(classified_error.suggestion)
            return False
