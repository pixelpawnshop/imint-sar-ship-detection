"""Unit tests for preprocessing."""
import pytest
import numpy as np

from src.core.preprocessor import SARPreprocessor


def test_preprocessor_initialization():
    """Test preprocessor initialization."""
    preprocessor = SARPreprocessor(speckle_filter_size=7, land_mask_buffer_m=200)
    
    assert preprocessor.speckle_filter_size == 7
    assert preprocessor.land_mask_buffer_m == 200


def test_linear_to_db_conversion():
    """Test linear to dB conversion."""
    preprocessor = SARPreprocessor()
    
    linear = np.array([1.0, 10.0, 100.0, 1000.0])
    db = preprocessor.linear_to_db_array(linear)
    
    expected = np.array([0.0, 10.0, 20.0, 30.0])
    np.testing.assert_array_almost_equal(db, expected, decimal=5)


def test_db_to_linear_conversion():
    """Test dB to linear conversion."""
    preprocessor = SARPreprocessor()
    
    db = np.array([0.0, 10.0, 20.0, 30.0])
    linear = preprocessor.db_to_linear_array(db)
    
    expected = np.array([1.0, 10.0, 100.0, 1000.0])
    np.testing.assert_array_almost_equal(linear, expected, decimal=5)


def test_lee_filter():
    """Test Lee speckle filter."""
    preprocessor = SARPreprocessor()
    
    # Create noisy image in dB
    np.random.seed(42)
    image = np.random.normal(-20, 5, (100, 100))
    
    # Apply filter
    filtered = preprocessor.lee_filter(image, window_size=7)
    
    # Filtered image should have lower variance
    assert np.var(filtered) < np.var(image), "Filtering should reduce variance"
    assert filtered.shape == image.shape


def test_preprocess_array():
    """Test full array preprocessing pipeline."""
    preprocessor = SARPreprocessor()
    
    # Create synthetic linear scale image
    linear_image = np.random.gamma(2, 0.1, (100, 100))
    
    # Preprocess
    result = preprocessor.preprocess_array(linear_image)
    
    # Result should be in dB and filtered
    assert result.shape == linear_image.shape
    assert np.median(result) < 0, "dB values should typically be negative"


def test_land_mask_application():
    """Test land mask application."""
    preprocessor = SARPreprocessor()
    
    image = np.random.normal(-20, 3, (100, 100))
    
    # Create land mask (half ocean, half land)
    land_mask = np.ones((100, 100))
    land_mask[:, 50:] = 0  # Right half is land
    
    # Apply preprocessing with mask
    result = preprocessor.preprocess_array(image, land_mask=land_mask)
    
    # Land areas should be NaN
    assert np.all(np.isnan(result[:, 50:])), "Land areas should be masked out"
    assert not np.all(np.isnan(result[:, :50])), "Ocean areas should remain"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
