"""Unit tests for CFAR detection."""
import pytest
import numpy as np

from src.core.cfar import CFARDetector


def test_cfar_initialization():
    """Test CFAR detector initialization."""
    detector = CFARDetector(guard_cells=4, background_cells=30, false_alarm_rate=1e-5)
    
    assert detector.guard_cells == 4
    assert detector.background_cells == 30
    assert detector.pfa == 1e-5
    assert detector.scaling_factor > 0


def test_synthetic_detection():
    """Test CFAR on synthetic image with known target."""
    # Create synthetic SAR image (dB scale)
    image = np.random.normal(-20, 3, (200, 200))  # Background clutter
    
    # Add bright target (ship)
    image[100:105, 100:105] = -5  # High backscatter
    
    # Run CFAR
    detector = CFARDetector(guard_cells=3, background_cells=20)
    detections = detector.detect(image, method="ca")
    
    # Check that target region has detections
    target_detected = np.any(detections[100:105, 100:105])
    assert target_detected, "Failed to detect bright target"
    
    # Check that most background is not detected
    background_false_alarms = np.sum(detections) / detections.size
    assert background_false_alarms < 0.1, "Too many false alarms"


def test_confidence_scores():
    """Test detection with confidence scores."""
    image = np.random.normal(-20, 3, (100, 100))
    image[50:55, 50:55] = -5
    
    detector = CFARDetector()
    detections, confidence = detector.detect_with_confidence(image)
    
    assert detections.shape == image.shape
    assert confidence.shape == image.shape
    assert confidence[52, 52] > 1.0, "Confidence at target should be > 1"


def test_no_detections_homogeneous():
    """Test that homogeneous image produces no detections."""
    # Perfectly uniform image
    image = np.ones((100, 100)) * -20
    
    detector = CFARDetector()
    detections = detector.detect(image)
    
    # Should have zero or very few detections
    assert np.sum(detections) < 10, "Homogeneous image should not trigger detections"


def test_edge_handling():
    """Test CFAR behavior at image edges."""
    image = np.random.normal(-20, 3, (50, 50))
    
    detector = CFARDetector(guard_cells=2, background_cells=10)
    detections = detector.detect(image)
    
    # Should not crash and return same shape
    assert detections.shape == image.shape


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
