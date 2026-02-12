# SAR Ship Detection System

Detection of ships in Sentinel-1 SAR imagery using CFAR (Constant False Alarm Rate) algorithm, designed for identifying dark vessels engaged in illegal fishing activities.

## Features

- **Data Access**: Fetch Sentinel-1 SAR imagery via Google Earth Engine
- **Preprocessing**: Radiometric calibration, speckle filtering, land masking
- **Detection**: Cell-Averaging CFAR (CA-CFAR) algorithm for ship detection
- **Web API**: RESTful API for detection requests with GeoJSON output
- **Async Processing**: Background task handling for large area processing

## Project Structure

```
imint/
├── src/
│   ├── api/              # FastAPI web service
│   ├── core/             # Core detection algorithms
│   └── utils/            # Utility functions
├── data/                 # Data storage
├── config/               # Configuration files
├── tests/                # Unit tests
└── notebooks/            # Development notebooks
```

## Setup

### Prerequisites

- **Docker Desktop** (recommended) OR Python 3.9+
- Google Earth Engine account
- GEE project with API access enabled

### Quick Start with Docker (Recommended) 🐳

```bash
# 1. Setup environment
cp .env.example .env
# Edit .env and set GEE_PROJECT_ID

# 2. Build and start
docker-compose up -d

# 3. Check health
curl http://localhost:8000/health

# 4. View API docs
# Open: http://localhost:8000/docs
```

See [DOCKER_QUICKSTART.md](DOCKER_QUICKSTART.md) for detailed Docker instructions.

### Alternative: Local Python Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd imint
```

2. Create virtual environment:
```bash
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac
```

3. Install dependencies:
```bash
pip install -r requirements.txt
# Note: GDAL installation on Windows can be problematic
# Docker is strongly recommended for Windows users
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env with your GEE project details
```

5. Authenticate with Google Earth Engine:
```bash
earthengine authenticate
```

## Usage

### Docker (Recommended)

```bash
# Start services
docker-compose up -d

# Or use helper script (Windows)
.\docker-run.ps1 up

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Local Python

```bash
# Start API Server
uvicorn src.api.main:app --reload
```

Access API documentation at: http://localhost:8000/docs

### API Endpoints

**POST /detect-ships**
```json
{
  "bbox": [103.5, 1.0, 104.5, 1.5],
  "start_date": "2024-01-01",
  "end_date": "2024-01-31"
}
```

**GET /health**
Check service status

## Configuration

Key detection parameters in `.env`:

- `CFAR_GUARD_CELLS`: Guard cells around test pixel (default: 4)
- `CFAR_BACKGROUND_CELLS`: Background cells for threshold calculation (default: 30)
- `CFAR_FALSE_ALARM_RATE`: Target false alarm rate (default: 1e-5)
- `LAND_MASK_BUFFER_M`: Coastline buffer to reduce false alarms (default: 200m)

## Development

### Run Tests
```bash
pytest tests/
```

### Code Formatting
```bash
black src/
flake8 src/
```

## Algorithm Details

### CFAR Detection

The Cell-Averaging CFAR algorithm compares each pixel's intensity to the average of surrounding background pixels:

1. Define guard cells (exclude from background)
2. Calculate background mean from surrounding cells
3. Apply threshold: `threshold = mean × scaling_factor`
4. Detect pixels exceeding threshold

### Preprocessing Pipeline

1. **Radiometric Calibration**: Convert to sigma0 backscatter (dB)
2. **Speckle Filtering**: Lee filter to reduce SAR speckle noise
3. **Land Masking**: Exclude land areas using buffered coastline
4. **Normalization**: Prepare for CFAR processing

## Future Enhancements

- ML-based classification (dark vessel identification)
- AIS correlation for validation
- Multi-temporal analysis for vessel tracking
- Real-time processing with streaming data
- Advanced false alarm mitigation

## License

MIT License

## Contributing

Contributions welcome! Please open an issue or pull request.
