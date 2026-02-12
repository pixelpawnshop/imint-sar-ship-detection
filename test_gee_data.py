"""Test GEE data availability."""
import ee
from src.core.gee_client import gee_client

# Initialize
gee_client.initialize(use_service_account=True)
print("GEE initialized successfully\n")

# Test query for Singapore Strait
geometry = ee.Geometry.Rectangle([103.5, 1.0, 104.5, 1.5])

# Try different date ranges
test_dates = [
    ('2025-12-01', '2025-12-31'),
    ('2025-06-01', '2025-06-30'),
    ('2025-01-01', '2025-01-31'),
    ('2024-12-01', '2024-12-31'),
]

for start, end in test_dates:
    collection = ee.ImageCollection('COPERNICUS/S1_GRD') \
        .filterBounds(geometry) \
        .filterDate(start, end)
    
    count = collection.size().getInfo()
    print(f'{start} to {end}: {count} images')
    
    if count > 0:
        first = collection.first()
        date = first.date().format('YYYY-MM-dd').getInfo()
        props = first.getInfo()['properties']
        print(f'  → First image: {date}')
        print(f'  → Polarizations: {props.get("transmitterReceiverPolarisation")}')
        print(f'  → Orbit: {props.get("orbitProperties_pass")}')
        print(f'  → Mode: {props.get("instrumentMode")}')
        break

print("\nTesting with full filters...")
# Test with all filters like in the code
collection_filtered = ee.ImageCollection('COPERNICUS/S1_GRD') \
    .filterBounds(geometry) \
    .filterDate('2025-01-01', '2025-01-31') \
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')) \
    .filter(ee.Filter.eq('instrumentMode', 'IW')) \
    .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))

count_filtered = collection_filtered.size().getInfo()
print(f'Filtered count (VV, IW, DESCENDING): {count_filtered}')
