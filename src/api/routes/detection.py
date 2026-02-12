"""Ship detection endpoints."""
import logging
import time
import uuid
from datetime import datetime
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pathlib import Path

from src.api.models import DetectionRequest, DetectionResponse, DetectionJob
from src.core.gee_client import gee_client
from src.core.preprocessor import preprocessor
from src.core.cfar import cfar_detector
from src.core.postprocessor import postprocessor
from src.utils.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()

# Simple in-memory job storage (for production, use Redis or database)
jobs: Dict[str, Dict[str, Any]] = {}


@router.post("/detect-ships", response_model=DetectionJob)
async def detect_ships(
    request: DetectionRequest,
    background_tasks: BackgroundTasks
):
    """
    Submit a ship detection job.
    
    This endpoint initiates ship detection on Sentinel-1 SAR imagery
    for the specified area and time period. The job runs asynchronously.
    
    Args:
        request: Detection request with bbox, dates, and parameters
        background_tasks: FastAPI background tasks
        
    Returns:
        Job information with job_id for status polling
    """
    # Generate job ID
    job_id = str(uuid.uuid4())
    
    # Create job entry
    job = {
        "job_id": job_id,
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        "completed_at": None,
        "request": request.model_dump(),
        "result": None,
        "error": None
    }
    
    jobs[job_id] = job
    
    logger.info(f"Created detection job {job_id}")
    
    # Add to background tasks
    background_tasks.add_task(process_detection, job_id, request)
    
    return DetectionJob(
        job_id=job_id,
        status="pending",
        created_at=job["created_at"]
    )


@router.get("/detect-ships/{job_id}", response_model=DetectionResponse)
async def get_detection_result(job_id: str):
    """
    Get detection job status and results.
    
    Args:
        job_id: Job identifier returned by POST /detect-ships
        
    Returns:
        Detection results if completed, or job status
    """
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    
    job = jobs[job_id]
    
    response = {
        "job_id": job_id,
        "status": job["status"],
    }
    
    if job["status"] == "completed" and job["result"]:
        response.update({
            "num_detections": job["result"].get("num_detections", 0),
            "geojson": job["result"].get("geojson"),
            "processing_time_seconds": job["result"].get("processing_time"),
            "metadata": job["result"].get("metadata")
        })
    elif job["status"] == "failed":
        response["metadata"] = {"error": job.get("error")}
    
    return DetectionResponse(**response)


@router.delete("/detect-ships/{job_id}")
async def delete_job(job_id: str):
    """
    Delete a completed or failed job.
    
    Args:
        job_id: Job identifier
        
    Returns:
        Success message
    """
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    
    del jobs[job_id]
    logger.info(f"Deleted job {job_id}")
    
    return {"message": f"Job {job_id} deleted successfully"}


def process_detection(job_id: str, request: DetectionRequest):
    """
    Background task to process ship detection.
    
    Args:
        job_id: Job identifier
        request: Detection request parameters
    """
    start_time = time.time()
    
    try:
        logger.info(f"Processing job {job_id}")
        jobs[job_id]["status"] = "processing"
        
        # Initialize GEE if not already done
        if not gee_client.initialized:
            gee_client.initialize()
        
        # Extract parameters
        bbox = tuple(request.bbox)
        
        # Step 1: Fetch Sentinel-1 imagery
        logger.info(f"Fetching Sentinel-1 data for bbox={bbox}")
        image = gee_client.fetch_sentinel1(
            bbox=bbox,
            start_date=request.start_date,
            end_date=request.end_date,
            polarization=request.polarization,
            orbit=request.orbit
        )
        
        if image is None:
            raise ValueError("No imagery found for specified parameters")
        
        # Step 2: Preprocess (server-side in GEE)
        logger.info("Preprocessing SAR image")
        import ee
        import numpy as np
        geometry = ee.Geometry.Rectangle(list(bbox))
        
        # Download RAW Sentinel-1 for visualization
        # NOTE: Sentinel-1 GRD from  GEE is ALREADY in dB scale!
        logger.info("Downloading RAW Sentinel-1 SAR (dB)")
        raw_db_array, transform_raw = gee_client.get_image_array(
            image.clip(geometry),
            bbox,
            scale=10
        )
        
        # Log statistics
        valid_sar = raw_db_array[np.isfinite(raw_db_array)]
        if len(valid_sar) > 0:
            logger.info(f"RAW Sentinel-1 dB stats:")
            logger.info(f"  Range: {valid_sar.min():.2f} to {valid_sar.max():.2f} dB")
            logger.info(f"  Mean: {valid_sar.mean():.2f} dB, Median: {np.median(valid_sar):.2f} dB")
            logger.info(f"  Percentiles [1,25,50,75,99]: {np.percentile(valid_sar, [1,25,50,75,99])}")

        
        # Preprocess with land mask for detection
        preprocessed = preprocessor.preprocess_gee_image(
            image,
            geometry,
            apply_land_mask=request.apply_land_mask
        )
        
        # Step 3: Download preprocessed image for detection
        logger.info("Downloading preprocessed image")
        image_array, transform = gee_client.get_image_array(
            preprocessed,
            bbox,
            scale=10
        )
        
        # Use transform_raw for raw image (should be same as transform)
        if transform_raw is None:
            transform_raw = transform
        
        # Step 4: Apply additional local preprocessing
        logger.info("Applying local speckle filtering")
        filtered_array = preprocessor.preprocess_array(image_array)
        
        # Step 5: CFAR detection
        logger.info("Running CFAR ship detection")
        detections, confidence = cfar_detector.detect_with_confidence(filtered_array)
        
        # Step 6: Post-process and extract ships
        logger.info("Extracting ship features")
        geojson = postprocessor.extract_ships(
            detection_mask=detections,
            image=filtered_array,
            transform=transform,
            confidence_map=confidence,
            metadata={
                "bbox": bbox,
                "start_date": request.start_date,
                "end_date": request.end_date,
                "polarization": request.polarization,
                "orbit": request.orbit
            }
        )
        
        # Step 7: Filter by confidence if specified
        if request.min_confidence is not None:
            geojson = postprocessor.filter_by_confidence(
                geojson,
                min_confidence=request.min_confidence
            )
        
        # Step 8: Save outputs to files for visualization
        logger.info("Saving results to files")
        import json
        import rasterio as rio
        from rasterio.crs import CRS
        
        results_dir = Path(settings.results_dir)
        results_dir.mkdir(parents=True, exist_ok=True)
        
        # Save GeoJSON
        geojson_path = results_dir / f"detection_{job_id}.geojson"
        with open(geojson_path, 'w') as f:
            json.dump(geojson, f, indent=2)
        
        # Save RAW SAR GeoTIFF (linear converted to dB, no land mask) for visualization
        sar_tif_path = results_dir / f"sar_image_{job_id}.tif"
        with rio.open(
            sar_tif_path, 'w',
            driver='GTiff',
            height=raw_db_array.shape[0],
            width=raw_db_array.shape[1],
            count=1,
            dtype=raw_db_array.dtype,
            crs=CRS.from_epsg(4326),
            transform=transform_raw,
            compress='lzw',
            nodata=np.nan
        ) as dst:
            dst.write(raw_db_array, 1)
            dst.set_band_description(1, f"SAR {request.polarization} (dB) - Raw Unmasked")
        
        # Save detection mask as GeoTIFF
        detection_mask_path = results_dir / f"detections_{job_id}.tif"
        with rio.open(
            detection_mask_path, 'w',
            driver='GTiff',
            height=detections.shape[0],
            width=detections.shape[1],
            count=1,
            dtype='uint8',
            crs=CRS.from_epsg(4326),
            transform=transform,
            compress='lzw'
        ) as dst:
            dst.write(detections.astype('uint8') * 255, 1)
            dst.set_band_description(1, "Ship detections (binary)")
        
        logger.info(f"Saved outputs: {geojson_path.name}, {sar_tif_path.name}, {detection_mask_path.name}")
        
        # Step 9: Generate HTML viewer
        from src.utils.viewer import create_html_viewer
        html_viewer_path = results_dir / f"viewer_{job_id}.html"
        create_html_viewer(
            job_id=job_id,
            geojson_path=geojson_path,
            sar_tif_path=sar_tif_path,
            bbox=bbox,
            output_path=html_viewer_path
        )
        logger.info(f"Generated HTML viewer: {html_viewer_path.name}")
        
        # Calculate processing time
        processing_time = time.time() - start_time
        
        # Store result
        result = {
            "num_detections": len(geojson["features"]),
            "geojson": geojson,
            "processing_time": round(processing_time, 2),
            "metadata": geojson.get("metadata", {}),
            "files": {
                "geojson": str(geojson_path.name),
                "sar_image": str(sar_tif_path.name),
                "detection_mask": str(detection_mask_path.name),
                "html_viewer": str(html_viewer_path.name)
            }
        }
        
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["completed_at"] = datetime.now().isoformat()
        jobs[job_id]["result"] = result
        
        logger.info(
            f"Job {job_id} completed: {result['num_detections']} ships "
            f"in {processing_time:.2f}s"
        )
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}", exc_info=True)
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["completed_at"] = datetime.now().isoformat()
        jobs[job_id]["error"] = str(e)
