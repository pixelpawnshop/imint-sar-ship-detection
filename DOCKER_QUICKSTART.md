# Docker Quick Start Guide

## Prerequisites

- Docker Desktop installed on Windows
- Google Earth Engine project ID
- GEE authenticated (see below)

## Getting Started

### 1. Setup Environment

```bash
# Create .env file
cp .env.example .env

# Edit .env and add your GEE project ID
# GEE_PROJECT_ID=your-actual-project-id
```

### 2. Authenticate with Google Earth Engine

**Option A: Use your existing authentication**
```bash
# On your host machine (Windows), authenticate first
earthengine authenticate

# Copy credentials into Docker volume
# Windows: Copy from C:\Users\YourUser\.config\earthengine\credentials
# Create config directory and mount it
```

**Option B: Use service account (recommended for Docker)**
```bash
# Download service account JSON from Google Cloud Console
# Place it in: config/gee-credentials.json
# Update .env:
# GEE_SERVICE_ACCOUNT_EMAIL=your-sa@your-project.iam.gserviceaccount.com
# GEE_SERVICE_ACCOUNT_KEY_PATH=config/gee-credentials.json
```

### 3. Build and Run

**Production mode:**
```bash
# Build the image
docker-compose build

# Start the service
docker-compose up -d

# Check logs
docker-compose logs -f

# Access API at: http://localhost:8000/docs
```

**Development mode (with hot reload):**
```bash
# Use development compose file
docker-compose -f docker-compose.dev.yml up

# Code changes will auto-reload
```

### 4. Test Detection

**From your host machine:**
```bash
# Health check
curl http://localhost:8000/health

# Submit detection request
curl -X POST http://localhost:8000/detect-ships \
  -H "Content-Type: application/json" \
  -d "{\"bbox\": [103.5, 1.0, 104.5, 1.5], \"start_date\": \"2024-01-01\", \"end_date\": \"2024-01-31\"}"

# Get results (replace JOB_ID)
curl http://localhost:8000/detect-ships/JOB_ID
```

**From inside container:**
```bash
# Enter container
docker exec -it sar-ship-detection bash

# Run example
python examples/direct_detection.py

# Run tests
pytest tests/ -v
```

## Docker Commands Cheat Sheet

```bash
# Build
docker-compose build

# Start services
docker-compose up -d

# Stop services
docker-compose down

# View logs
docker-compose logs -f ship-detection-api

# Restart service
docker-compose restart

# Enter container shell
docker exec -it sar-ship-detection bash

# Remove everything (including volumes)
docker-compose down -v

# Rebuild from scratch
docker-compose build --no-cache
```

## Volumes and Data Persistence

Your data is preserved in these mounted directories:
- `./data` - All detection results and cache
- `./config` - GEE credentials

These are mounted as volumes, so data persists even if you remove containers.

## Troubleshooting

**"GEE authentication failed"**
```bash
# Check if GEE_PROJECT_ID is set in .env
docker exec sar-ship-detection env | grep GEE

# For service account, verify file exists
docker exec sar-ship-detection ls -la /app/config/

# Check credentials are valid
docker exec sar-ship-detection python -c "import ee; ee.Initialize(project='YOUR_PROJECT_ID')"
```

**"Port 8000 already in use"**
```yaml
# Edit docker-compose.yml and change port mapping:
ports:
  - "8080:8000"  # Map to different host port
```

**"Container exits immediately"**
```bash
# Check logs
docker-compose logs ship-detection-api

# Run interactively to debug
docker run -it --rm sar-ship-detection bash
```

**"Out of memory errors"**
```bash
# Increase Docker Desktop memory
# Settings → Resources → Memory (allocate 4GB+)
```

## Production Deployment

For production deployment:

1. **Use service account** for GEE authentication
2. **Set up reverse proxy** (nginx) for SSL/HTTPS
3. **Add monitoring** (Prometheus, Grafana)
4. **Configure logging** (ELK stack or cloud logging)
5. **Set resource limits** in docker-compose.yml:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 4G
   ```

## Next Steps

1. Customize CFAR parameters in `.env`
2. Add ML-based classification (phase 2)
3. Integrate with AIS data for validation
4. Set up automated detection jobs
5. Deploy to cloud (AWS ECS, GCP Cloud Run, Azure Container Instances)

## Benefits of Docker Approach

✅ **No GDAL installation issues** - everything pre-configured
✅ **Consistent environment** - works same everywhere
✅ **Easy deployment** - just `docker-compose up`
✅ **Isolation** - doesn't conflict with other Python projects
✅ **Scalable** - can easily deploy multiple instances
✅ **Reproducible** - exact same environment every time
