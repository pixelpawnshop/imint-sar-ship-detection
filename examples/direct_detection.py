"""Example of direct (non-API) ship detection."""
import numpy as np
from pathlib import Path
import json

from src.core.gee_client import gee_client
from src.core.preprocessor import preprocessor
from src.core.cfar import cfar_detector
from src.core.postprocessor import postprocessor
from src.utils.config import ensure_directories


def direct_detection_example():
    """Example of using detection pipeline directly (without API)."""
    
    print("SAR Ship Detection - Direct Usage Example\n")
    print("=" * 60)
    
    # Ensure directories exist
    ensure_directories()
    
    # Initialize GEE
    print("\n1. Initializing Google Earth Engine...")
    try:
        gee_client.initialize()
        print("   ✓ GEE initialized successfully")
    except Exception as e:
        print(f"   ✗ GEE initialization failed: {e}")
        print("\n   Please run: earthengine authenticate")
        return
    
    # Define parameters
    bbox = (103.5, 1.0, 104.5, 1.5)  # Singapore Strait
    start_date = "2024-01-01"
    end_date = "2024-01-31"
    
    print(f"\n2. Fetching Sentinel-1 imagery...")
    print(f"   Bbox: {bbox}")
    print(f"   Date range: {start_date} to {end_date}")
    
    # Fetch imagery
    image = gee_client.fetch_sentinel1(
        bbox=bbox,
        start_date=start_date,
        end_date=end_date,
        polarization="VV",
        orbit="DESCENDING"
    )
    
    if image is None:
        print("   ✗ No imagery found")
        return
    
    print("   ✓ Image retrieved")
    
    # Preprocess
    print("\n3. Preprocessing SAR image...")
    import ee
    geometry = ee.Geometry.Rectangle(list(bbox))
    
    preprocessed = preprocessor.preprocess_gee_image(
        image,
        geometry,
        apply_land_mask=True
    )
    print("   ✓ Preprocessing complete")
    
    # Download
    print("\n4. Downloading image to local array...")
    image_array, transform = gee_client.get_image_array(
        preprocessed,
        bbox,
        scale=10
    )
    print(f"   ✓ Downloaded: {image_array.shape}")
    
    # Apply local filtering
    print("\n5. Applying speckle filter...")
    filtered = preprocessor.preprocess_array(image_array)
    print("   ✓ Filtering complete")
    
    # Detect ships
    print("\n6. Running CFAR detection...")
    detections, confidence = cfar_detector.detect_with_confidence(filtered)
    num_raw_detections = np.sum(detections)
    print(f"   ✓ Raw detections: {num_raw_detections} pixels")
    
    # Post-process
    print("\n7. Extracting ship features...")
    geojson = postprocessor.extract_ships(
        detection_mask=detections,
        image=filtered,
        transform=transform,
        confidence_map=confidence,
        metadata={
            "bbox": bbox,
            "date_range": f"{start_date} to {end_date}"
        }
    )
    
    num_ships = len(geojson["features"])
    print(f"   ✓ Detected {num_ships} ships")
    
    # Filter by confidence
    print("\n8. Filtering by confidence (threshold: 1.5)...")
    filtered_geojson = postprocessor.filter_by_confidence(geojson, min_confidence=1.5)
    final_ships = len(filtered_geojson["features"])
    print(f"   ✓ Final detections: {final_ships} ships")
    
    # Save results
    output_file = Path("data/results/ship_detections_direct.geojson")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, 'w') as f:
        json.dump(filtered_geojson, f, indent=2)
    
    print(f"\n9. Results saved to: {output_file}")
    
    # Print summary
    print("\n" + "=" * 60)
    print("DETECTION SUMMARY")
    print("=" * 60)
    print(f"Area: {bbox}")
    print(f"Date range: {start_date} to {end_date}")
    print(f"Raw detections: {num_raw_detections} pixels")
    print(f"Clustered detections: {num_ships} ships")
    print(f"Final (filtered): {final_ships} ships")
    
    if filtered_geojson["features"]:
        print("\nTop 3 detections:")
        # Sort by confidence
        sorted_features = sorted(
            filtered_geojson["features"],
            key=lambda f: f["properties"]["confidence"],
            reverse=True
        )[:3]
        
        for i, feature in enumerate(sorted_features, 1):
            props = feature["properties"]
            coords = feature["geometry"]["coordinates"]
            print(f"\n{i}. Ship at [{coords[0]:.4f}, {coords[1]:.4f}]")
            print(f"   Confidence: {props['confidence']:.2f}")
            print(f"   Backscatter: {props['backscatter_db']:.2f} dB")
            print(f"   Area: {props['area_sqm']:.1f} m²")
    
    print("\n" + "=" * 60)
    print("\nTo visualize results:")
    print("  - Open QGIS and add the GeoJSON file as a layer")
    print("  - Or visit: https://geojson.io and drag the file")
    print("=" * 60)


if __name__ == "__main__":
    direct_detection_example()
