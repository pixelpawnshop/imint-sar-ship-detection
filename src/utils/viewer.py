"""Generate HTML viewer for SAR imagery and detections."""
import json
from pathlib import Path
from typing import Dict, Any
import numpy as np
import rasterio
from PIL import Image
import base64
import io


def create_html_viewer(
    job_id: str,
    geojson_path: Path,
    sar_tif_path: Path,
    bbox: tuple,
    output_path: Path
) -> str:
    """
    Create an HTML viewer with Leaflet showing SAR imagery and detections.
    
    Args:
        job_id: Job identifier
        geojson_path: Path to GeoJSON file
        sar_tif_path: Path to SAR GeoTIFF
        bbox: Bounding box (lon_min, lat_min, lon_max, lat_max)
        output_path: Where to save HTML file
        
    Returns:
        Path to HTML file
    """
    # Load GeoJSON
    with open(geojson_path) as f:
        geojson = json.load(f)
    
    # Convert SAR GeoTIFF to PNG with proper visualization
    with rasterio.open(sar_tif_path) as src:
        sar_data = src.read(1)
        
        # Sentinel-1 backscatter in dB typically ranges from -30 to +10 dB
        # Values at or near 0 dB are VALID (e.g., rough surfaces, urban)
        # Invalid pixels are NaN, Inf, or extreme outliers
        
        # Handle invalid values
        valid_mask = np.isfinite(sar_data) & (sar_data > -50) & (sar_data < 50)
        valid_data = sar_data[valid_mask]
        
        # Debug: check data distribution
        if len(valid_data) > 0:
            actual_min, actual_max = valid_data.min(), valid_data.max()
            actual_mean = valid_data.mean()
            actual_median = np.median(valid_data)
            print(f"SAR data statistics:")
            print(f"  Valid pixels: {len(valid_data)}/{sar_data.size} ({100*len(valid_data)/sar_data.size:.1f}%)")
            print(f"  Range: {actual_min:.2f} to {actual_max:.2f} dB")
            print(f"  Mean: {actual_mean:.2f} dB, Median: {actual_median:.2f} dB")
            print(f"  Percentiles [1, 10, 25, 50, 75, 90, 99]: {np.percentile(valid_data, [1, 10, 25, 50, 75, 90, 99])}")
            
            # Count near-zero values
            near_zero = np.sum(np.abs(valid_data) < 0.1)
            print(f"  Near-zero pixels (|x| < 0.1 dB): {near_zero} ({100*near_zero/len(valid_data):.1f}%)")
        
        # Use FIXED dB range typical for marine SAR to preserve true intensity relationships
        # This is more scientifically accurate than adaptive percentiles
        db_min = -25.0  # Dark calm water
        db_max = 10.0   # Bright ships/structures
        
        print(f"Using fixed dB range: {db_min} to {db_max} dB")
        
        # Normalize
        sar_normalized = np.clip((sar_data - db_min) / (db_max - db_min), 0, 1)
        sar_normalized[~valid_mask] = 0  # Invalid pixels = black
        
        # Apply gamma correction to enhance mid-tones
        gamma = 0.6
        sar_normalized = np.power(sar_normalized, gamma)
        
        # Convert to 0-255
        sar_uint8 = (sar_normalized * 255).astype(np.uint8)
        
        # Create grayscale image (inverted: dark water, bright ships)
        img_gray = Image.fromarray(sar_uint8, mode='L')
        
        # Create false-color image for better visualization
        # Use a blue-cyan-yellow-white colormap
        h, w = sar_uint8.shape
        rgb_array = np.zeros((h, w, 3), dtype=np.uint8)
        
        # Apply smooth gradient colormap
        # 0-85 (0-33%): Dark blue to cyan (water)
        # 85-170 (33-66%): Cyan to yellow (medium returns)  
        # 170-255 (66-100%): Yellow to white (bright ships)
        
        for intensity in range(256):
            mask = sar_uint8 == intensity
            if not np.any(mask):
                continue
                
            if intensity < 85:
                # Dark blue to cyan (water)
                t = intensity / 85.0
                r = int(t * 50)
                g = int(50 + t * 150)
                b = int(100 + t * 155)
            elif intensity < 170:
                # Cyan to yellow (medium)
                t = (intensity - 85) / 85.0
                r = int(50 + t * 205)
                g = int(200 + t * 55)
                b = int(255 - t * 155)
            else:
                # Yellow to white (ships)
                t = (intensity - 170) / 85.0
                r = 255
                g = 255
                b = int(100 + t * 155)
            
            rgb_array[mask] = [r, g, b]
        
        # Create colored image
        img_colored = Image.fromarray(rgb_array, mode='RGB')
        
        # Save both versions
        png_path = output_path.parent / f"sar_overlay_{job_id}.png"
        img_colored.save(png_path, 'PNG', optimize=True)
        
        png_gray_path = output_path.parent / f"sar_gray_{job_id}.png"
        img_gray.save(png_gray_path, 'PNG', optimize=True)
    
    # Get center and bounds
    lon_min, lat_min, lon_max, lat_max = bbox
    center_lat = (lat_min + lat_max) / 2
    center_lon = (lon_min + lon_max) / 2
    
    # Create HTML
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SAR Ship Detection - {job_id}</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        body {{ margin: 0; padding: 0; font-family: Arial, sans-serif; }}
        #map {{ height: 100vh; width: 100%; }}
        .info-panel {{
            position: absolute;
            top: 10px;
            right: 10px;
            background: white;
            padding: 15px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.3);
            z-index: 1000;
            max-width: 300px;
        }}
        .info-panel h3 {{ margin-top: 0; color: #2c3e50; }}
        .info-panel p {{ margin: 5px 0; font-size: 14px; }}
        .legend {{
            position: absolute;
            bottom: 30px;
            left: 10px;
            background: white;
            padding: 10px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.3);
            z-index: 1000;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            margin: 5px 0;
        }}
        .legend-color {{
            width: 20px;
            height: 20px;
            margin-right: 8px;
            border: 1px solid #333;
        }}
        .opacity-slider {{
            position: absolute;
            top: 100px;
            right: 10px;
            background: white;
            padding: 10px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.3);
            z-index: 1000;
        }}
        .opacity-slider input {{
            width: 100%;
        }}
    </style>
</head>
<body>
    <div id="map"></div>
    
    <div class="info-panel">
        <h3>🛰️ SAR Ship Detection</h3>
        <p><strong>Job ID:</strong> {job_id}</p>
        <p><strong>Detections:</strong> {len(geojson['features'])} ships</p>
        <p><strong>Area:</strong> {bbox}</p>
        <p><strong>Polarization:</strong> {geojson['metadata'].get('polarization', 'N/A')}</p>
        <p><strong>Date Range:</strong><br>{geojson['metadata'].get('start_date')} to {geojson['metadata'].get('end_date')}</p>
    </div>
    
    <div class="opacity-slider">
        <strong>SAR Overlay Opacity</strong><br>
        <input type="range" id="sarOpacity" min="0" max="100" value="70" />
        <span id="opacityValue">70%</span>
    </div>
    
    <div class="legend">
        <strong>Legend</strong>
        <div class="legend-item">
            <div class="legend-color" style="background: red;"></div>
            <span>Ship Detection</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: blue;"></div>
            <span>Water (low backscatter)</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: yellow;"></div>
            <span>Ships (high backscatter)</span>
        </div>
    </div>

    <script>
        // Initialize map
        var map = L.map('map').setView([{center_lat}, {center_lon}], 13);
        
        // Add base layers
        var osm = L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '© OpenStreetMap contributors'
        }});
        
        var satellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
            attribution: 'Esri, DigitalGlobe, GeoEye, Earthstar Geographics'
        }});
        
        satellite.addTo(map);
        
        // Add SAR image overlays (both grayscale and colored)
        var sarBounds = [[{lat_min}, {lon_min}], [{lat_max}, {lon_max}]];
        
        var sarGrayscale = L.imageOverlay('sar_gray_{job_id}.png', sarBounds, {{
            opacity: 0.7,
            interactive: false
        }}).addTo(map);
        
        var sarColored = L.imageOverlay('sar_overlay_{job_id}.png', sarBounds, {{
            opacity: 0.7,
            interactive: false
        }});
        
        // Track active SAR overlay
        var activeSarOverlay = sarGrayscale;
        
        // Add layer control
        var baseMaps = {{
            "Satellite": satellite,
            "OpenStreetMap": osm
        }};
        
        var sarOverlays = {{
            "SAR Grayscale (Original)": sarGrayscale,
            "SAR False Color": sarColored
        }};
        
        // Add detection area rectangle
        var bounds = [[{lat_min}, {lon_min}], [{lat_max}, {lon_max}]];
        L.rectangle(bounds, {{
            color: 'yellow',
            weight: 2,
            fillOpacity: 0,
            dashArray: '10, 5'
        }}).addTo(map);
        
        // Add ship detections
        var geojsonData = {json.dumps(geojson)};
        
        var shipLayer = L.geoJSON(geojsonData, {{
            pointToLayer: function(feature, latlng) {{
                return L.circleMarker(latlng, {{
                    radius: 8,
                    fillColor: '#ff0000',
                    color: '#fff',
                    weight: 2,
                    opacity: 1,
                    fillOpacity: 0.8
                }});
            }},
            onEachFeature: function(feature, layer) {{
                var props = feature.properties;
                var popup = `
                    <strong>Ship #${{props.ship_id}}</strong><br>
                    <strong>Confidence:</strong> ${{props.confidence.toFixed(3)}}<br>
                    <strong>Backscatter:</strong> ${{props.backscatter_db.toFixed(2)}} dB<br>
                    <strong>Area:</strong> ${{props.area_sqm.toFixed(0)}} m²<br>
                    <strong>Pixels:</strong> ${{props.num_pixels}}
                `;
                layer.bindPopup(popup);
            }}
        }}).addTo(map);
        
        var overlays = {{
            "SAR Grayscale (Original)": sarGrayscale,
            "SAR False Color": sarColored,
            "Ship Detections": shipLayer
        }};
        
        L.control.layers(baseMaps, overlays).addTo(map);
        
        // Track which SAR overlay is currently visible
        map.on('overlayadd', function(e) {{
            if (e.name === 'SAR Grayscale (Original)') {{
                activeSarOverlay = sarGrayscale;
                if (map.hasLayer(sarColored)) {{
                    map.removeLayer(sarColored);
                }}
            }} else if (e.name === 'SAR False Color') {{
                activeSarOverlay = sarColored;
                if (map.hasLayer(sarGrayscale)) {{
                    map.removeLayer(sarGrayscale);
                }}
            }}
        }});
        
        // Opacity slider control
        document.getElementById('sarOpacity').addEventListener('input', function(e) {{
            var opacity = e.target.value / 100;
            // Apply opacity to whichever SAR overlay is currently on the map
            if (map.hasLayer(sarGrayscale)) {{
                sarGrayscale.setOpacity(opacity);
            }}
            if (map.hasLayer(sarColored)) {{
                sarColored.setOpacity(opacity);
            }}
            document.getElementById('opacityValue').textContent = e.target.value + '%';
        }});
        
        // Fit map to detections
        map.fitBounds(bounds, {{ padding: [50, 50] }});
        
        // Add scale
        L.control.scale().addTo(map);
    </script>
</body>
</html>"""
    
    # Save HTML
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)
    
    return str(output_path)
