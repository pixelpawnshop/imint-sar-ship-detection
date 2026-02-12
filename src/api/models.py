"""Pydantic models for API request/response validation."""
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime


class BoundingBox(BaseModel):
    """Bounding box coordinates."""
    coordinates: List[float] = Field(
        ...,
        description="Bounding box as [lon_min, lat_min, lon_max, lat_max]",
        min_length=4,
        max_length=4
    )
    
    @field_validator('coordinates')
    @classmethod
    def validate_bbox(cls, v):
        """Validate bounding box coordinates."""
        if len(v) != 4:
            raise ValueError("Bbox must have exactly 4 coordinates")
        
        lon_min, lat_min, lon_max, lat_max = v
        
        if not (-180 <= lon_min <= 180) or not (-180 <= lon_max <= 180):
            raise ValueError("Longitude must be between -180 and 180")
        
        if not (-90 <= lat_min <= 90) or not (-90 <= lat_max <= 90):
            raise ValueError("Latitude must be between -90 and 90")
        
        if lon_min >= lon_max:
            raise ValueError("lon_min must be less than lon_max")
        
        if lat_min >= lat_max:
            raise ValueError("lat_min must be less than lat_max")
        
        return v


class DetectionRequest(BaseModel):
    """Request model for ship detection."""
    bbox: List[float] = Field(
        ...,
        description="Bounding box as [lon_min, lat_min, lon_max, lat_max]",
        example=[103.5, 1.0, 104.5, 1.5]
    )
    start_date: str = Field(
        ...,
        description="Start date in YYYY-MM-DD format",
        example="2024-01-01"
    )
    end_date: str = Field(
        ...,
        description="End date in YYYY-MM-DD format",
        example="2024-01-31"
    )
    polarization: str = Field(
        default="VV",
        description="SAR polarization (VV, VH, HH, HV)",
        example="VV"
    )
    orbit: str = Field(
        default="DESCENDING",
        description="Orbit direction (ASCENDING, DESCENDING)",
        example="DESCENDING"
    )
    apply_land_mask: bool = Field(
        default=True,
        description="Apply land masking to reduce false alarms"
    )
    min_confidence: Optional[float] = Field(
        default=1.5,
        description="Minimum confidence threshold for detections",
        ge=0.0
    )
    
    @field_validator('bbox')
    @classmethod
    def validate_bbox(cls, v):
        """Validate bounding box."""
        if len(v) != 4:
            raise ValueError("Bbox must have exactly 4 coordinates")
        lon_min, lat_min, lon_max, lat_max = v
        if lon_min >= lon_max or lat_min >= lat_max:
            raise ValueError("Invalid bbox: min must be less than max")
        return v
    
    @field_validator('start_date', 'end_date')
    @classmethod
    def validate_date(cls, v):
        """Validate date format."""
        try:
            datetime.strptime(v, '%Y-%m-%d')
        except ValueError:
            raise ValueError("Date must be in YYYY-MM-DD format")
        return v
    
    @field_validator('polarization')
    @classmethod
    def validate_polarization(cls, v):
        """Validate polarization."""
        valid = ['VV', 'VH', 'HH', 'HV']
        if v.upper() not in valid:
            raise ValueError(f"Polarization must be one of {valid}")
        return v.upper()
    
    @field_validator('orbit')
    @classmethod
    def validate_orbit(cls, v):
        """Validate orbit direction."""
        valid = ['ASCENDING', 'DESCENDING']
        if v.upper() not in valid:
            raise ValueError(f"Orbit must be one of {valid}")
        return v.upper()


class DetectionJob(BaseModel):
    """Job status model."""
    job_id: str = Field(..., description="Unique job identifier")
    status: str = Field(..., description="Job status: pending, processing, completed, failed")
    created_at: str = Field(..., description="Job creation timestamp")
    completed_at: Optional[str] = Field(None, description="Job completion timestamp")
    error: Optional[str] = Field(None, description="Error message if failed")


class DetectionResponse(BaseModel):
    """Response model for ship detection results."""
    job_id: str = Field(..., description="Job identifier")
    status: str = Field(..., description="Processing status")
    num_detections: Optional[int] = Field(None, description="Number of ships detected")
    geojson: Optional[Dict[str, Any]] = Field(None, description="GeoJSON FeatureCollection")
    processing_time_seconds: Optional[float] = Field(None, description="Processing time")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(..., description="Service status")
    timestamp: str = Field(..., description="Current timestamp")
    gee_initialized: bool = Field(..., description="Whether GEE is initialized")
    version: str = Field(default="1.0.0", description="API version")


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    timestamp: str = Field(..., description="Error timestamp")
