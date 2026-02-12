"""Geospatial utility functions."""
import numpy as np
from typing import Tuple, List
from shapely.geometry import box, Polygon
import rasterio
from rasterio.transform import from_bounds


def create_bbox(coords: List[float]) -> Tuple[float, float, float, float]:
    """
    Create bounding box tuple from coordinate list.
    
    Args:
        coords: List of [lon_min, lat_min, lon_max, lat_max]
        
    Returns:
        Tuple of (lon_min, lat_min, lon_max, lat_max)
    """
    if len(coords) != 4:
        raise ValueError("Bbox must have 4 coordinates: [lon_min, lat_min, lon_max, lat_max]")
    
    lon_min, lat_min, lon_max, lat_max = coords
    
    if lon_min >= lon_max or lat_min >= lat_max:
        raise ValueError("Invalid bbox: min values must be less than max values")
    
    return (lon_min, lat_min, lon_max, lat_max)


def bbox_to_geometry(bbox: Tuple[float, float, float, float]) -> Polygon:
    """
    Convert bounding box to Shapely Polygon.
    
    Args:
        bbox: Tuple of (lon_min, lat_min, lon_max, lat_max)
        
    Returns:
        Shapely Polygon
    """
    return box(*bbox)


def pixel_to_coords(
    row: int,
    col: int,
    transform: rasterio.Affine
) -> Tuple[float, float]:
    """
    Convert pixel coordinates to geographic coordinates.
    
    Args:
        row: Pixel row
        col: Pixel column
        transform: Rasterio affine transform
        
    Returns:
        Tuple of (longitude, latitude)
    """
    lon, lat = transform * (col, row)
    return (lon, lat)


def coords_to_pixel(
    lon: float,
    lat: float,
    transform: rasterio.Affine
) -> Tuple[int, int]:
    """
    Convert geographic coordinates to pixel coordinates.
    
    Args:
        lon: Longitude
        lat: Latitude
        transform: Rasterio affine transform
        
    Returns:
        Tuple of (row, col)
    """
    inv_transform = ~transform
    col, row = inv_transform * (lon, lat)
    return (int(row), int(col))


def calculate_pixel_area(transform: rasterio.Affine) -> float:
    """
    Calculate pixel area in square meters (approximate).
    
    Args:
        transform: Rasterio affine transform
        
    Returns:
        Pixel area in m^2
    """
    # Approximate for small areas (assumes EPSG:4326)
    pixel_width = abs(transform.a)  # degrees
    pixel_height = abs(transform.e)  # degrees
    
    # Rough conversion: 1 degree ≈ 111 km at equator
    meters_per_degree = 111000
    area_m2 = (pixel_width * meters_per_degree) * (pixel_height * meters_per_degree)
    
    return area_m2


def create_transform(
    bbox: Tuple[float, float, float, float],
    width: int,
    height: int
) -> rasterio.Affine:
    """
    Create affine transform for raster with given bbox and dimensions.
    
    Args:
        bbox: Tuple of (lon_min, lat_min, lon_max, lat_max)
        width: Raster width in pixels
        height: Raster height in pixels
        
    Returns:
        Rasterio affine transform
    """
    return from_bounds(bbox[0], bbox[1], bbox[2], bbox[3], width, height)
