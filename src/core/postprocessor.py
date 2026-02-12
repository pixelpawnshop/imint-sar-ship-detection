"""Post-processing for ship detection results."""
import numpy as np
import logging
from typing import List, Dict, Tuple, Any
from scipy import ndimage
from datetime import datetime
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape, Point
import uuid

from src.utils.config import settings
from src.utils.geospatial import pixel_to_coords, calculate_pixel_area

logger = logging.getLogger(__name__)


class DetectionPostprocessor:
    """Post-processing pipeline for CFAR detection results."""
    
    def __init__(self, min_ship_size_pixels: int = None):
        """
        Initialize post-processor.
        
        Args:
            min_ship_size_pixels: Minimum size to keep (smaller objects removed)
        """
        self.min_ship_size = min_ship_size_pixels or settings.min_ship_size_pixels
    
    def extract_ships(
        self,
        detection_mask: np.ndarray,
        image: np.ndarray,
        transform: rasterio.Affine,
        confidence_map: np.ndarray = None,
        metadata: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Extract ship detections and convert to GeoJSON format.
        
        Args:
            detection_mask: Binary detection mask from CFAR
            image: Original image in dB scale
            transform: Rasterio affine transform for georeferencing
            confidence_map: Optional confidence scores per pixel
            metadata: Optional metadata (timestamp, satellite, etc.)
            
        Returns:
            GeoJSON FeatureCollection with ship detections
        """
        logger.info("Extracting ship detections")
        
        # Remove small objects (likely false alarms)
        cleaned_mask = self.remove_small_objects(detection_mask, self.min_ship_size)
        
        # Label connected components (each ship gets unique ID)
        labeled, num_ships = ndimage.label(cleaned_mask)
        
        logger.info(f"Found {num_ships} potential ships after filtering")
        
        # Extract features for each ship
        features = []
        for ship_id in range(1, num_ships + 1):
            ship_mask = labeled == ship_id
            feature = self._extract_ship_feature(
                ship_mask,
                image,
                transform,
                confidence_map,
                ship_id
            )
            if feature:
                features.append(feature)
        
        # Create GeoJSON FeatureCollection
        geojson = {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "num_detections": len(features),
                "processing_date": datetime.now().isoformat(),
                "algorithm": "CFAR",
                **(metadata or {})
            }
        }
        
        logger.info(f"Extracted {len(features)} ship detections as GeoJSON")
        return geojson
    
    def _extract_ship_feature(
        self,
        ship_mask: np.ndarray,
        image: np.ndarray,
        transform: rasterio.Affine,
        confidence_map: np.ndarray,
        ship_id: int
    ) -> Dict[str, Any]:
        """
        Extract feature information for a single ship detection.
        
        Args:
            ship_mask: Binary mask for this ship
            image: Original image in dB scale
            transform: Affine transform
            confidence_map: Optional confidence scores
            ship_id: Unique identifier for this detection
            
        Returns:
            GeoJSON Feature dict
        """
        # Get pixels belonging to this ship
        rows, cols = np.where(ship_mask)
        
        if len(rows) == 0:
            return None
        
        # Calculate centroid
        centroid_row = np.mean(rows)
        centroid_col = np.mean(cols)
        lon, lat = pixel_to_coords(centroid_row, centroid_col, transform)
        
        # Calculate bounding box
        min_row, max_row = rows.min(), rows.max()
        min_col, max_col = cols.min(), cols.max()
        
        bbox_coords = [
            pixel_to_coords(min_row, min_col, transform),  # top-left
            pixel_to_coords(min_row, max_col, transform),  # top-right
            pixel_to_coords(max_row, max_col, transform),  # bottom-right
            pixel_to_coords(max_row, min_col, transform),  # bottom-left
        ]
        
        # Calculate area
        num_pixels = len(rows)
        pixel_area = calculate_pixel_area(transform)
        area_m2 = num_pixels * pixel_area
        
        # Calculate mean backscatter
        ship_pixels = image[ship_mask]
        mean_backscatter = np.nanmean(ship_pixels)
        max_backscatter = np.nanmax(ship_pixels)
        
        # Calculate confidence
        if confidence_map is not None:
            confidence_pixels = confidence_map[ship_mask]
            mean_confidence = float(np.nanmean(confidence_pixels))
            max_confidence = float(np.nanmax(confidence_pixels))
        else:
            mean_confidence = 1.0
            max_confidence = 1.0
        
        # Create feature
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [lon, lat]
            },
            "properties": {
                "detection_id": str(uuid.uuid4()),
                "ship_id": int(ship_id),
                "confidence": round(mean_confidence, 3),
                "max_confidence": round(max_confidence, 3),
                "backscatter_db": round(float(mean_backscatter), 2),
                "max_backscatter_db": round(float(max_backscatter), 2),
                "area_sqm": round(area_m2, 2),
                "num_pixels": int(num_pixels),
                "bbox": bbox_coords,
                "centroid": [lon, lat]
            }
        }
        
        return feature
    
    @staticmethod
    def remove_small_objects(
        binary_mask: np.ndarray,
        min_size: int
    ) -> np.ndarray:
        """
        Remove objects smaller than minimum size.
        
        Args:
            binary_mask: Binary detection mask
            min_size: Minimum object size in pixels
            
        Returns:
            Cleaned binary mask
        """
        # Label connected components
        labeled, num_features = ndimage.label(binary_mask)
        
        # Calculate sizes
        sizes = ndimage.sum(binary_mask, labeled, range(1, num_features + 1))
        
        # Create mask of objects to keep
        mask_sizes = sizes >= min_size
        mask_indices = np.arange(1, num_features + 1)[mask_sizes]
        
        # Create cleaned mask
        cleaned = np.isin(labeled, mask_indices)
        
        removed = num_features - len(mask_indices)
        logger.debug(f"Removed {removed} small objects (< {min_size} pixels)")
        
        return cleaned.astype(np.uint8)
    
    def morphological_cleanup(
        self,
        binary_mask: np.ndarray,
        iterations: int = 1
    ) -> np.ndarray:
        """
        Apply morphological operations to clean up detection mask.
        
        Args:
            binary_mask: Binary detection mask
            iterations: Number of iterations for morphological operations
            
        Returns:
            Cleaned binary mask
        """
        # Binary closing to fill small holes
        struct = ndimage.generate_binary_structure(2, 1)
        closed = ndimage.binary_closing(binary_mask, structure=struct, iterations=iterations)
        
        # Binary opening to remove small protrusions
        opened = ndimage.binary_opening(closed, structure=struct, iterations=iterations)
        
        logger.debug(f"Applied morphological cleanup ({iterations} iterations)")
        return opened.astype(np.uint8)
    
    def cluster_detections(
        self,
        geojson: Dict[str, Any],
        distance_threshold: float = 0.01
    ) -> Dict[str, Any]:
        """
        Cluster nearby detections (potentially same ship detected multiple times).
        
        Args:
            geojson: Input GeoJSON FeatureCollection
            distance_threshold: Distance threshold in degrees
            
        Returns:
            GeoJSON with clustered detections
        """
        features = geojson["features"]
        
        if len(features) == 0:
            return geojson
        
        # Extract coordinates
        coords = np.array([f["geometry"]["coordinates"] for f in features])
        
        # Simple distance-based clustering
        # For production, use DBSCAN or similar
        clusters = []
        used = set()
        
        for i, coord in enumerate(coords):
            if i in used:
                continue
            
            # Find nearby points
            distances = np.sqrt(np.sum((coords - coord) ** 2, axis=1))
            cluster_indices = np.where(distances < distance_threshold)[0]
            
            # Mark as used
            used.update(cluster_indices)
            
            # Average properties
            cluster_features = [features[j] for j in cluster_indices]
            clustered_feature = self._merge_features(cluster_features)
            clusters.append(clustered_feature)
        
        logger.info(f"Clustered {len(features)} detections into {len(clusters)} groups")
        
        geojson["features"] = clusters
        geojson["metadata"]["num_detections"] = len(clusters)
        geojson["metadata"]["clustered"] = True
        
        return geojson
    
    @staticmethod
    def _merge_features(features: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Merge multiple features into one (average properties).
        
        Args:
            features: List of GeoJSON features to merge
            
        Returns:
            Merged feature
        """
        # Average coordinates
        coords = np.array([f["geometry"]["coordinates"] for f in features])
        avg_coords = coords.mean(axis=0).tolist()
        
        # Average properties
        properties = {
            "detection_id": str(uuid.uuid4()),
            "num_merged": len(features),
            "confidence": np.mean([f["properties"]["confidence"] for f in features]),
            "backscatter_db": np.mean([f["properties"]["backscatter_db"] for f in features]),
            "area_sqm": np.sum([f["properties"]["area_sqm"] for f in features]),
            "centroid": avg_coords
        }
        
        return {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": avg_coords
            },
            "properties": properties
        }
    
    def filter_by_confidence(
        self,
        geojson: Dict[str, Any],
        min_confidence: float = 1.5
    ) -> Dict[str, Any]:
        """
        Filter detections by minimum confidence threshold.
        
        Args:
            geojson: Input GeoJSON FeatureCollection
            min_confidence: Minimum confidence score
            
        Returns:
            Filtered GeoJSON
        """
        features = geojson["features"]
        filtered = [
            f for f in features
            if f["properties"]["confidence"] >= min_confidence
        ]
        
        removed = len(features) - len(filtered)
        logger.info(f"Filtered by confidence: kept {len(filtered)}, removed {removed}")
        
        geojson["features"] = filtered
        geojson["metadata"]["num_detections"] = len(filtered)
        geojson["metadata"]["min_confidence"] = min_confidence
        
        return geojson


# Global postprocessor instance
postprocessor = DetectionPostprocessor()
