# Quick Start Guide

## Getting Started in 5 Minutes

### 1. Prerequisites
- Python 3.9+
- Google Earth Engine account
- GEE Cloud project

### 2. Installation

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
.\venv\Scripts\activate

# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure

```bash
# Copy environment template
cp .env.example .env

# Edit .env and set your GEE project ID
# GEE_PROJECT_ID=your-project-id
```

### 4. Authenticate with Google Earth Engine

```bash
earthengine authenticate
```

Follow the browser prompts to authenticate.

### 5. Start the API

```bash
python -m uvicorn src.api.main:app --reload
```

API will be available at: http://localhost:8000

Interactive docs at: http://localhost:8000/docs

### 6. Test Detection

**Option A: Using the API**

```python
# See examples/detect_ships_example.py
python examples/detect_ships_example.py
```

**Option B: Direct Python**

```python
# See examples/direct_detection.py
python examples/direct_detection.py
```

**Option C: cURL**

```bash
# Submit detection request
curl -X POST http://localhost:8000/detect-ships \
  -H "Content-Type: application/json" \
  -d '{
    "bbox": [103.5, 1.0, 104.5, 1.5],
    "start_date": "2024-01-01",
    "end_date": "2024-01-31",
    "polarization": "VV",
    "min_confidence": 1.5
  }'

# Get results (replace JOB_ID with actual job ID)
curl http://localhost:8000/detect-ships/JOB_ID
```

## Test Areas

Good areas for testing (known ship traffic):

1. **Singapore Strait**: `[103.5, 1.0, 104.5, 1.5]`
2. **English Channel**: `[-1.5, 50.5, 1.5, 51.0]`
3. **Suez Canal**: `[32.2, 29.8, 32.5, 30.8]`
4. **Panama Canal**: `[-80.0, 8.8, -79.5, 9.5]`
5. **Port of Rotterdam**: `[3.8, 51.8, 4.5, 52.0]`

## Troubleshooting

**GEE Authentication Issues**
```bash
# Re-authenticate
earthengine authenticate

# Or use service account
# Place JSON key in config/gee-credentials.json
# Update .env with service account details
```

**No Imagery Found**
- Check date range (Sentinel-1 launched in 2014)
- Try larger time window
- Verify bbox coordinates

**Too Many False Alarms**
- Increase `min_confidence` (try 2.0 or 3.0)
- Enable land masking: `apply_land_mask: true`
- Adjust CFAR parameters in .env

**Processing Takes Too Long**
- Reduce bbox size (try < 1° x 1°)
- Use smaller date range
- Check GEE quota limits

## Next Steps

1. **Tune Parameters**: Adjust CFAR settings in `.env` for your use case
2. **Add Validation**: Compare with AIS data for validation
3. **Enhance Detection**: Add ML-based classification for dark vessels
4. **Scale Up**: Process larger areas with tiling
5. **Automate**: Set up scheduled detection runs

## Useful Commands

```bash
# Run tests
pytest tests/ -v

# Format code
black src/

# Start API with custom port
uvicorn src.api.main:app --host 0.0.0.0 --port 8080

# Check logs
# Logs are printed to console by default
```

## Visualizing Results

**QGIS**:
1. Open QGIS
2. Layer → Add Layer → Add Vector Layer
3. Select the GeoJSON file
4. Add OpenStreetMap as basemap

**Online**:
1. Visit https://geojson.io
2. Drag and drop your GeoJSON file

**Python**:
```python
import geopandas as gpd
import matplotlib.pyplot as plt

gdf = gpd.read_file('ship_detections.geojson')
gdf.plot()
plt.show()
```

## Support

For issues or questions:
- Check the full README.md
- Review API documentation at /docs
- Check example scripts in examples/
