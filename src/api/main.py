"""FastAPI application for SAR ship detection."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime

from src.api.routes import detection, health
from src.utils.config import settings, ensure_directories
from src.core.gee_client import gee_client

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting SAR Ship Detection API")
    
    # Ensure data directories exist
    ensure_directories()
    logger.info("Data directories initialized")
    
    # Initialize Google Earth Engine with service account
    try:
        gee_client.initialize(use_service_account=True)
        logger.info("Google Earth Engine initialized successfully with service account")
    except Exception as e:
        logger.warning(f"GEE initialization failed at startup: {e}")
        logger.info("GEE will be initialized on first request")
    
    yield
    
    # Shutdown
    logger.info("Shutting down SAR Ship Detection API")


# Create FastAPI app
app = FastAPI(
    title="SAR Ship Detection API",
    description="""
    API for detecting ships in Sentinel-1 SAR imagery using CFAR algorithm.
    
    ## Features
    
    - **Data Access**: Fetch Sentinel-1 imagery from Google Earth Engine
    - **Preprocessing**: Speckle filtering and land masking
    - **Detection**: CFAR-based ship detection
    - **Async Processing**: Background job processing for large areas
    - **GeoJSON Output**: Standard GeoJSON format for easy integration
    
    ## Usage
    
    1. Submit detection request: `POST /detect-ships`
    2. Poll for results: `GET /detect-ships/{job_id}`
    3. Retrieve GeoJSON with ship locations and properties
    
    ## Detection Parameters
    
    - **bbox**: Area of interest [lon_min, lat_min, lon_max, lat_max]
    - **start_date/end_date**: Time range for imagery
    - **polarization**: SAR polarization (VV recommended for ocean)
    - **orbit**: Orbit direction (DESCENDING or ASCENDING)
    - **min_confidence**: Threshold for filtering weak detections
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )


# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(detection.router, tags=["Detection"])


# Middleware for logging requests
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all HTTP requests."""
    start_time = datetime.now()
    
    response = await call_next(request)
    
    duration = (datetime.now() - start_time).total_seconds()
    logger.info(
        f"{request.method} {request.url.path} - "
        f"Status: {response.status_code} - "
        f"Duration: {duration:.3f}s"
    )
    
    return response


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
        log_level=settings.log_level.lower()
    )
