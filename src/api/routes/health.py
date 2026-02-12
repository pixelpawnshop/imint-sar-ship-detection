"""Health check endpoint."""
from fastapi import APIRouter
from datetime import datetime

from src.api.models import HealthResponse
from src.core.gee_client import gee_client

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    
    Returns service status and Google Earth Engine initialization state.
    """
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        gee_initialized=gee_client.initialized,
        version="1.0.0"
    )


@router.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "service": "SAR Ship Detection API",
        "version": "1.0.0",
        "description": "Detect ships in Sentinel-1 SAR imagery using CFAR algorithm",
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "detect": "POST /detect-ships",
            "status": "GET /detect-ships/{job_id}"
        }
    }
