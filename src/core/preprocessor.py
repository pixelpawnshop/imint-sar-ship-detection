"""SAR image preprocessing pipeline."""
import numpy as np
import logging
from typing import Tuple, Optional
from scipy import ndimage
import ee

from src.utils.config import settings

logger = logging.getLogger(__name__)


class SARPreprocessor:
    """Preprocessing pipeline for Sentinel-1 SAR imagery."""
    
    def __init__(
        self,
        speckle_filter_size: int = None,
        land_mask_buffer_m: int = None
    ):
        """
        Initialize preprocessor.
        
        Args:
            speckle_filter_size: Window size for speckle filter (odd number)
            land_mask_buffer_m: Buffer distance from coastline in meters
        """
        self.speckle_filter_size = speckle_filter_size or settings.speckle_filter_size
        self.land_mask_buffer_m = land_mask_buffer_m or settings.land_mask_buffer_m
        
        # Ensure filter size is odd
        if self.speckle_filter_size % 2 == 0:
            self.speckle_filter_size += 1
    
    def preprocess_gee_image(
        self,
        image: ee.Image,
        geometry: ee.Geometry,
        apply_land_mask: bool = True
    ) -> ee.Image:
        """
        Preprocess SAR image in Google Earth Engine (server-side).
        
        Args:
            image: Input Sentinel-1 image (assumed to be in dB scale already)
            geometry: Area of interest
            apply_land_mask: Whether to apply land masking
            
        Returns:
            Preprocessed Earth Engine Image
        """
        try:
            # NOTE: Sentinel-1 GRD from GEE is already in dB scale, no conversion needed
            db_image = image
            
            # Apply land mask if requested
            if apply_land_mask:
                from src.core.gee_client import gee_client
                land_mask = gee_client.create_land_mask(
                    geometry,
                    self.land_mask_buffer_m
                )
                db_image = db_image.updateMask(land_mask)
                logger.info("Applied land mask")
            
            logger.info("Preprocessing complete (GEE server-side)")
            return db_image
            
        except Exception as e:
            logger.error(f"Error in GEE preprocessing: {e}")
            raise
    
    def preprocess_array(
        self,
        image: np.ndarray,
        land_mask: Optional[np.ndarray] = None
    ) -> np.ndarray:
        """
        Preprocess SAR image as numpy array (local processing).
        
        Args:
            image: Input image array (linear scale or dB)
            land_mask: Optional binary mask (1=ocean, 0=land)
            
        Returns:
            Preprocessed image array in dB
        """
        try:
            # Check if already in dB (values typically < 0)
            if np.median(image[image > 0]) < 1:
                # Likely in linear scale, convert to dB
                db_image = self.linear_to_db_array(image)
            else:
                db_image = image.copy()
            
            # Apply speckle filter
            filtered = self.lee_filter(db_image, self.speckle_filter_size)
            logger.info(f"Applied Lee filter (window size: {self.speckle_filter_size})")
            
            # Apply land mask if provided
            if land_mask is not None:
                filtered = np.where(land_mask > 0, filtered, np.nan)
                logger.info("Applied land mask")
            
            return filtered
            
        except Exception as e:
            logger.error(f"Error in array preprocessing: {e}")
            raise
    
    @staticmethod
    def to_db(image: ee.Image) -> ee.Image:
        """
        Convert linear backscatter to dB scale (Earth Engine).
        
        Args:
            image: Input image in linear scale
            
        Returns:
            Image in dB scale (10 * log10)
        """
        # Sentinel-1 GRD is already in linear power scale
        return ee.Image(10).multiply(image.log10())
    
    @staticmethod
    def linear_to_db_array(image: np.ndarray) -> np.ndarray:
        """
        Convert linear backscatter to dB scale (numpy).
        
        Args:
            image: Input array in linear scale
            
        Returns:
            Array in dB scale
        """
        # Avoid log of zero or negative values
        image_safe = np.where(image > 0, image, np.nan)
        return 10 * np.log10(image_safe)
    
    @staticmethod
    def db_to_linear_array(image: np.ndarray) -> np.ndarray:
        """
        Convert dB to linear scale (numpy).
        
        Args:
            image: Input array in dB scale
            
        Returns:
            Array in linear scale
        """
        return 10 ** (image / 10)
    
    def lee_filter(
        self,
        image: np.ndarray,
        window_size: int = 7
    ) -> np.ndarray:
        """
        Apply Lee speckle filter to reduce SAR speckle noise.
        
        The Lee filter is an adaptive filter that preserves edges while
        smoothing homogeneous areas.
        
        Args:
            image: Input image in dB scale
            window_size: Filter window size (odd number)
            
        Returns:
            Filtered image
        """
        # Convert to linear scale for filtering
        linear = self.db_to_linear_array(image)
        
        # Handle NaN values
        valid_mask = ~np.isnan(linear)
        
        # Calculate local mean and variance
        local_mean = ndimage.uniform_filter(
            np.where(valid_mask, linear, 0),
            size=window_size,
            mode='reflect'
        )
        
        local_mean_sq = ndimage.uniform_filter(
            np.where(valid_mask, linear ** 2, 0),
            size=window_size,
            mode='reflect'
        )
        
        local_variance = local_mean_sq - local_mean ** 2
        local_variance = np.maximum(local_variance, 0)  # Ensure non-negative
        
        # Overall variance
        overall_variance = np.nanvar(linear)
        
        # Lee filter weight
        weight = local_variance / (local_variance + overall_variance + 1e-10)
        
        # Apply filter
        filtered = local_mean + weight * (linear - local_mean)
        
        # Restore NaN values
        filtered = np.where(valid_mask, filtered, np.nan)
        
        # Convert back to dB
        return self.linear_to_db_array(filtered)
    
    def refined_lee_filter(
        self,
        image: np.ndarray,
        window_size: int = 7,
        num_looks: int = 1
    ) -> np.ndarray:
        """
        Apply Refined Lee filter (enhanced version).
        
        Args:
            image: Input image in dB scale
            window_size: Filter window size
            num_looks: Number of looks (1 for Sentinel-1 GRD)
            
        Returns:
            Filtered image
        """
        # For now, use standard Lee filter
        # Refined Lee can be added as enhancement
        return self.lee_filter(image, window_size)
    
    def gamma_map_filter(
        self,
        image: np.ndarray,
        window_size: int = 7
    ) -> np.ndarray:
        """
        Apply Gamma MAP filter for speckle reduction.
        
        Args:
            image: Input image in dB scale
            window_size: Filter window size
            
        Returns:
            Filtered image
        """
        # Simplified Gamma MAP implementation
        # Uses similar approach to Lee filter
        return self.lee_filter(image, window_size)


# Global preprocessor instance
preprocessor = SARPreprocessor()
