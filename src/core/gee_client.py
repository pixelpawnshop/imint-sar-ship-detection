"""Google Earth Engine client for Sentinel-1 data access."""
import ee
import geemap
import logging
from typing import Tuple, Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_bounds

from src.utils.config import settings

logger = logging.getLogger(__name__)


class GEEClient:
    """Client for accessing Sentinel-1 SAR imagery via Google Earth Engine."""
    
    def __init__(self):
        """Initialize GEE client."""
        self.initialized = False
        
    def initialize(self, use_service_account: bool = False):
        """
        Initialize Earth Engine API.
        
        Args:
            use_service_account: If True, use service account authentication
        """
        try:
            if use_service_account and settings.gee_service_account_email:
                credentials = ee.ServiceAccountCredentials(
                    settings.gee_service_account_email,
                    settings.gee_service_account_key_path
                )
                ee.Initialize(credentials, project=settings.gee_project_id)
                logger.info("GEE initialized with service account")
            else:
                # For interactive use
                ee.Initialize(project=settings.gee_project_id)
                logger.info("GEE initialized with user credentials")
                
            self.initialized = True
        except Exception as e:
            logger.error(f"Failed to initialize GEE: {e}")
            raise
    
    def fetch_sentinel1(
        self,
        bbox: Tuple[float, float, float, float],
        start_date: str,
        end_date: str,
        polarization: str = "VV",
        orbit: str = "DESCENDING"
    ) -> Optional[ee.Image]:
        """
        Fetch Sentinel-1 imagery for specified region and time period.
        
        Args:
            bbox: Bounding box (lon_min, lat_min, lon_max, lat_max)
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            polarization: Polarization mode (VV, VH, HH, HV)
            orbit: Orbit direction (ASCENDING, DESCENDING)
            
        Returns:
            Earth Engine Image or None if no imagery found
        """
        if not self.initialized:
            self.initialize()
        
        try:
            # Create geometry from bbox
            geometry = ee.Geometry.Rectangle(list(bbox))
            
            # Query Sentinel-1 GRD collection
            collection = ee.ImageCollection('COPERNICUS/S1_GRD') \
                .filterBounds(geometry) \
                .filterDate(start_date, end_date) \
                .filter(ee.Filter.listContains(
                    'transmitterReceiverPolarisation',
                    polarization
                )) \
                .filter(ee.Filter.eq('instrumentMode', 'IW')) \
                .filter(ee.Filter.eq('orbitProperties_pass', orbit))
            
            # Get collection size
            count = collection.size().getInfo()
            logger.info(f"Found {count} Sentinel-1 images")
            
            if count == 0:
                logger.warning("No imagery found for specified parameters")
                return None
            
            # Get most recent image or create mosaic
            if count == 1:
                image = collection.first()
            else:
                # For multiple images, take the most recent
                image = collection.sort('system:time_start', False).first()
                # Alternatively, create mosaic: image = collection.mosaic()
            
            # Select polarization band
            image = image.select(polarization)
            
            # Clip to geometry
            image = image.clip(geometry)
            
            # Add metadata
            image = image.set({
                'fetch_date': datetime.now().isoformat(),
                'bbox': bbox,
                'polarization': polarization
            })
            
            logger.info(f"Successfully retrieved Sentinel-1 {polarization} image")
            return image
            
        except Exception as e:
            logger.error(f"Error fetching Sentinel-1 data: {e}")
            raise
    
    def download_image(
        self,
        image: ee.Image,
        bbox: Tuple[float, float, float, float],
        output_path: str,
        scale: int = 10
    ) -> Dict[str, Any]:
        """
        Download Earth Engine image to local file.
        
        Args:
            image: Earth Engine Image
            bbox: Bounding box for download
            output_path: Path to save GeoTIFF
            scale: Pixel resolution in meters (default: 10m for Sentinel-1)
            
        Returns:
            Dictionary with download metadata
        """
        try:
            # Create geometry
            geometry = ee.Geometry.Rectangle(list(bbox))
            
            # Download using geemap with WGS84 projection
            logger.info(f"Downloading image to {output_path}")
            
            geemap.ee_export_image(
                image,
                filename=output_path,
                scale=scale,
                region=geometry,
                file_per_band=False,
                crs='EPSG:4326'  # Ensure lon/lat coordinates
            )
            
            # Verify file was created
            if not Path(output_path).exists():
                raise RuntimeError(
                    f"Image download failed - file not created. "
                    f"Area may be too large (max ~40MB). "
                    f"Try reducing bbox or increasing scale parameter."
                )
            
            file_size = Path(output_path).stat().st_size
            logger.info(f"Image downloaded successfully to {output_path} ({file_size} bytes)")
            
            # Return metadata
            return {
                'file_path': output_path,
                'bbox': bbox,
                'scale': scale,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error downloading image: {e}")
            raise
    
    def get_image_array(
        self,
        image: ee.Image,
        bbox: Tuple[float, float, float, float],
        scale: int = 10
    ) -> Tuple[np.ndarray, rasterio.Affine]:
        """
        Get image as numpy array with geotransform.
        
        Args:
            image: Earth Engine Image
            bbox: Bounding box
            scale: Pixel resolution in meters
            
        Returns:
            Tuple of (numpy array, affine transform)
        """
        # Download to temporary file
        temp_path = Path(settings.cache_dir) / f"temp_{datetime.now().timestamp()}.tif"
        temp_path.parent.mkdir(parents=True, exist_ok=True)
        
        self.download_image(image, bbox, str(temp_path), scale)
        
        # Read with rasterio
        with rasterio.open(temp_path) as src:
            array = src.read(1)  # Read first band
            transform = src.transform
        
        # Clean up temp file
        temp_path.unlink()
        
        return array, transform
    
    def create_land_mask(
        self,
        geometry: ee.Geometry,
        buffer_m: int = 200
    ) -> ee.Image:
        """
        Create land mask with buffer to exclude coastal areas.
        
        Args:
            geometry: Area of interest
            buffer_m: Buffer distance in meters from coastline
            
        Returns:
            Binary mask (1=ocean, 0=land)
        """
        try:
            # Use GSW (Global Surface Water) or SRTM water bodies
            # Alternative: Use Ocean shapefile
            # For simplicity, we'll use a basic approach
            
            # Load land/sea dataset
            # Using Copernicus Global Land Service Water Bodies
            water = ee.Image('JRC/GSW1_3/GlobalSurfaceWater').select('max_extent')
            
            # Create ocean mask (water = 1, land = 0)
            ocean_mask = water.gt(0)
            
            # If buffer needed, erode the ocean mask
            if buffer_m > 0:
                # Convert buffer to pixels (approximately)
                buffer_pixels = int(buffer_m / 10)  # Assuming ~10m resolution
                ocean_mask = ocean_mask.focal_min(
                    radius=buffer_pixels,
                    kernelType='circle',
                    units='pixels'
                )
            
            # Clip to geometry
            ocean_mask = ocean_mask.clip(geometry)
            
            logger.info(f"Created land mask with {buffer_m}m buffer")
            return ocean_mask
            
        except Exception as e:
            logger.warning(f"Error creating land mask: {e}. Proceeding without mask.")
            # Return an all-ones mask (no masking)
            return ee.Image.constant(1).clip(geometry)


# Global client instance
gee_client = GEEClient()
