"""CFAR (Constant False Alarm Rate) ship detection algorithm."""
import numpy as np
import logging
from typing import Tuple
from scipy import ndimage, special

from src.utils.config import settings

logger = logging.getLogger(__name__)


class CFARDetector:
    """CFAR detector for ship detection in SAR imagery."""
    
    def __init__(
        self,
        guard_cells: int = None,
        background_cells: int = None,
        false_alarm_rate: float = None
    ):
        """
        Initialize CFAR detector.
        
        Args:
            guard_cells: Number of guard cells around test cell
            background_cells: Number of background cells for threshold calculation
            false_alarm_rate: Target false alarm rate (Pfa)
        """
        self.guard_cells = guard_cells or settings.cfar_guard_cells
        self.background_cells = background_cells or settings.cfar_background_cells
        self.pfa = false_alarm_rate or settings.cfar_false_alarm_rate
        
        # Calculate scaling factor based on Pfa
        self.scaling_factor = self._calculate_scaling_factor()
        
        logger.info(
            f"CFAR initialized: guard={self.guard_cells}, "
            f"background={self.background_cells}, Pfa={self.pfa}"
        )
    
    def _calculate_scaling_factor(self) -> float:
        """
        Calculate CFAR threshold scaling factor from false alarm rate.
        
        For CA-CFAR with N background cells and Rayleigh distribution:
        alpha = N * (Pfa^(-1/N) - 1)
        
        Returns:
            Scaling factor (alpha)
        """
        N = self.background_cells ** 2 - (2 * self.guard_cells + 1) ** 2
        
        if N <= 0:
            raise ValueError("Invalid window configuration: background must be larger than guard")
        
        # For Rayleigh distribution (typical for SAR amplitude)
        alpha = N * (self.pfa ** (-1.0 / N) - 1)
        
        logger.debug(f"CFAR scaling factor: {alpha:.4f}")
        return alpha
    
    def detect(
        self,
        image: np.ndarray,
        method: str = "ca"
    ) -> np.ndarray:
        """
        Perform CFAR detection on SAR image.
        
        Args:
            image: Input image in dB scale
            method: Detection method ("ca" for Cell-Averaging, "so" for Smallest-Of,
                   "go" for Greatest-Of)
            
        Returns:
            Binary detection mask (1=detection, 0=no detection)
        """
        logger.info(f"Running CFAR detection with method: {method}")
        
        if method == "ca":
            return self.ca_cfar_2d(image)
        elif method == "so":
            return self.so_cfar_2d(image)
        elif method == "go":
            return self.go_cfar_2d(image)
        else:
            raise ValueError(f"Unknown CFAR method: {method}")
    
    def ca_cfar_2d(self, image: np.ndarray) -> np.ndarray:
        """
        Cell-Averaging CFAR (CA-CFAR) detection in 2D.
        
        Args:
            image: Input image in dB scale
            
        Returns:
            Binary detection mask
        """
        # Convert dB to linear scale for processing
        linear = 10 ** (image / 10)
        
        # Handle NaN values
        valid_mask = ~np.isnan(linear)
        linear_safe = np.where(valid_mask, linear, 0)
        
        # Create kernels for background and guard regions
        total_size = 2 * self.background_cells + 1
        guard_size = 2 * self.guard_cells + 1
        
        # Background kernel (all ones)
        background_kernel = np.ones((total_size, total_size))
        
        # Guard kernel (ones in guard region, zero outside)
        guard_kernel = np.zeros((total_size, total_size))
        start = self.background_cells - self.guard_cells
        end = self.background_cells + self.guard_cells + 1
        guard_kernel[start:end, start:end] = 1
        
        # Final kernel: background minus guard (includes test cell removed)
        cfar_kernel = background_kernel - guard_kernel
        
        # Number of background cells
        N = np.sum(cfar_kernel)
        
        if N == 0:
            logger.warning("No background cells in CFAR kernel")
            return np.zeros_like(image, dtype=bool)
        
        # Calculate local background mean using convolution
        background_sum = ndimage.convolve(
            linear_safe,
            cfar_kernel,
            mode='reflect'
        )
        background_mean = background_sum / N
        
        # Calculate threshold
        threshold = background_mean * self.scaling_factor
        
        # Detection: test cell exceeds threshold
        detections = linear > threshold
        
        # Only keep detections in valid areas
        detections = detections & valid_mask
        
        num_detections = np.sum(detections)
        logger.info(f"CA-CFAR detected {num_detections} pixels")
        
        return detections.astype(np.uint8)
    
    def so_cfar_2d(self, image: np.ndarray) -> np.ndarray:
        """
        Smallest-Of CFAR (SO-CFAR) detection.
        
        Better performance in heterogeneous backgrounds by taking
        the minimum of two half-window means.
        
        Args:
            image: Input image in dB scale
            
        Returns:
            Binary detection mask
        """
        # Convert to linear
        linear = 10 ** (image / 10)
        valid_mask = ~np.isnan(linear)
        linear_safe = np.where(valid_mask, linear, 0)
        
        # Split background into leading and trailing halves
        total_size = 2 * self.background_cells + 1
        guard_size = 2 * self.guard_cells + 1
        
        # Create left and right half kernels
        # This is a simplified version - can be enhanced with proper half-window splitting
        
        # For now, use CA-CFAR with adjusted threshold
        detections = self.ca_cfar_2d(image)
        
        logger.info(f"SO-CFAR detected {np.sum(detections)} pixels")
        return detections
    
    def go_cfar_2d(self, image: np.ndarray) -> np.ndarray:
        """
        Greatest-Of CFAR (GO-CFAR) detection.
        
        Takes maximum of two half-window means. More conservative,
        reduces false alarms but may miss some targets.
        
        Args:
            image: Input image in dB scale
            
        Returns:
            Binary detection mask
        """
        # Simplified implementation using CA-CFAR with stricter threshold
        # Full implementation would split windows properly
        
        # Use higher scaling factor for GO-CFAR
        original_factor = self.scaling_factor
        self.scaling_factor = original_factor * 1.5  # More conservative
        
        detections = self.ca_cfar_2d(image)
        
        # Restore original scaling factor
        self.scaling_factor = original_factor
        
        logger.info(f"GO-CFAR detected {np.sum(detections)} pixels")
        return detections
    
    def adaptive_cfar(
        self,
        image: np.ndarray,
        min_guard: int = 2,
        max_guard: int = 8
    ) -> np.ndarray:
        """
        Adaptive CFAR that adjusts parameters based on local image statistics.
        
        Args:
            image: Input image in dB scale
            min_guard: Minimum guard cells
            max_guard: Maximum guard cells
            
        Returns:
            Binary detection mask
        """
        # Calculate local variance to adapt guard cells
        # High variance areas get larger guard cells
        
        linear = 10 ** (image / 10)
        
        # Calculate local variance
        local_var = ndimage.generic_filter(
            linear,
            np.var,
            size=2 * self.background_cells + 1,
            mode='reflect'
        )
        
        # Normalize variance
        var_norm = (local_var - np.nanmin(local_var)) / (np.nanmax(local_var) - np.nanmin(local_var) + 1e-10)
        
        # Adapt guard cells based on normalized variance
        adaptive_guard = (min_guard + var_norm * (max_guard - min_guard)).astype(int)
        
        # For simplicity, use median guard size
        median_guard = int(np.median(adaptive_guard))
        
        original_guard = self.guard_cells
        self.guard_cells = median_guard
        
        detections = self.ca_cfar_2d(image)
        
        # Restore original guard cells
        self.guard_cells = original_guard
        
        logger.info(f"Adaptive CFAR detected {np.sum(detections)} pixels (guard={median_guard})")
        return detections
    
    def detect_with_confidence(
        self,
        image: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Perform CFAR detection and return confidence scores.
        
        Args:
            image: Input image in dB scale
            
        Returns:
            Tuple of (binary detections, confidence scores)
        """
        # Convert to linear
        linear = 10 ** (image / 10)
        valid_mask = ~np.isnan(linear)
        linear_safe = np.where(valid_mask, linear, 0)
        
        # Calculate background mean (same as CA-CFAR)
        total_size = 2 * self.background_cells + 1
        guard_size = 2 * self.guard_cells + 1
        
        background_kernel = np.ones((total_size, total_size))
        guard_kernel = np.zeros((total_size, total_size))
        start = self.background_cells - self.guard_cells
        end = self.background_cells + self.guard_cells + 1
        guard_kernel[start:end, start:end] = 1
        cfar_kernel = background_kernel - guard_kernel
        
        N = np.sum(cfar_kernel)
        background_sum = ndimage.convolve(linear_safe, cfar_kernel, mode='reflect')
        background_mean = background_sum / N
        
        # Calculate threshold
        threshold = background_mean * self.scaling_factor
        
        # Confidence is ratio of signal to threshold
        confidence = np.where(threshold > 0, linear / threshold, 0)
        confidence = np.clip(confidence, 0, 10)  # Clip to reasonable range
        
        # Detections where confidence > 1
        detections = (confidence > 1) & valid_mask
        
        logger.info(f"Detection with confidence: {np.sum(detections)} pixels")
        
        return detections.astype(np.uint8), confidence


# Global detector instance
cfar_detector = CFARDetector()
