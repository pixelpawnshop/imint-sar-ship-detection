"""Example script for detecting ships via API."""
import requests
import time
import json


def detect_ships_example():
    """Example of using the ship detection API."""
    
    # API base URL
    base_url = "http://localhost:8000"
    
    # Define detection request
    detection_request = {
        "bbox": [103.5, 1.0, 104.5, 1.5],  # Singapore Strait
        "start_date": "2024-01-01",
        "end_date": "2024-01-31",
        "polarization": "VV",
        "orbit": "DESCENDING",
        "apply_land_mask": True,
        "min_confidence": 1.5
    }
    
    print("Submitting detection request...")
    print(json.dumps(detection_request, indent=2))
    
    # Submit detection job
    response = requests.post(
        f"{base_url}/detect-ships",
        json=detection_request
    )
    
    if response.status_code != 200:
        print(f"Error: {response.status_code}")
        print(response.text)
        return
    
    job = response.json()
    job_id = job["job_id"]
    
    print(f"\nJob submitted: {job_id}")
    print(f"Status: {job['status']}")
    
    # Poll for results
    print("\nPolling for results...")
    
    max_attempts = 60  # 5 minutes
    for attempt in range(max_attempts):
        time.sleep(5)  # Wait 5 seconds between polls
        
        response = requests.get(f"{base_url}/detect-ships/{job_id}")
        
        if response.status_code != 200:
            print(f"Error: {response.status_code}")
            break
        
        result = response.json()
        status = result["status"]
        
        print(f"Attempt {attempt + 1}: Status = {status}")
        
        if status == "completed":
            print("\n✓ Detection completed!")
            print(f"Number of ships detected: {result['num_detections']}")
            print(f"Processing time: {result['processing_time_seconds']}s")
            
            # Save GeoJSON
            geojson = result["geojson"]
            output_file = "ship_detections.geojson"
            
            with open(output_file, 'w') as f:
                json.dump(geojson, f, indent=2)
            
            print(f"\nGeoJSON saved to: {output_file}")
            
            # Print first few detections
            if geojson["features"]:
                print("\nFirst detection:")
                feature = geojson["features"][0]
                props = feature["properties"]
                coords = feature["geometry"]["coordinates"]
                print(f"  Location: {coords}")
                print(f"  Confidence: {props['confidence']}")
                print(f"  Backscatter: {props['backscatter_db']} dB")
                print(f"  Area: {props['area_sqm']} m²")
            
            break
            
        elif status == "failed":
            print("\n✗ Detection failed!")
            print(f"Error: {result.get('metadata', {}).get('error', 'Unknown error')}")
            break
    
    else:
        print("\nTimeout waiting for results")


def health_check():
    """Check API health."""
    base_url = "http://localhost:8000"
    
    response = requests.get(f"{base_url}/health")
    
    if response.status_code == 200:
        health = response.json()
        print("API Health Check:")
        print(f"  Status: {health['status']}")
        print(f"  GEE Initialized: {health['gee_initialized']}")
        print(f"  Version: {health['version']}")
    else:
        print(f"Health check failed: {response.status_code}")


if __name__ == "__main__":
    print("SAR Ship Detection - Example Usage\n")
    print("=" * 50)
    
    # Check health
    print("\n1. Checking API health...")
    health_check()
    
    # Run detection
    print("\n" + "=" * 50)
    print("\n2. Running ship detection...")
    detect_ships_example()
