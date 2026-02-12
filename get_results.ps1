# Get and save detection results from API
param(
    [Parameter(Mandatory=$false)]
    [string]$JobId
)

if (-not $JobId) {
    Write-Host "Usage: .\get_results.ps1 -JobId <job_id>" -ForegroundColor Yellow
    Write-Host "Example: .\get_results.ps1 -JobId 4580dc0c-3e41-4e43-a40b-cb97f0d4a4df" -ForegroundColor Yellow
    exit 1
}

try {
    Write-Host "Fetching results for job $JobId..." -ForegroundColor Cyan
    
    $response = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships/$JobId" -ErrorAction Stop
    
    if ($response.status -eq "completed") {
        Write-Host "`nJob completed successfully!" -ForegroundColor Green
        Write-Host "Ships detected: $($response.num_detections)" -ForegroundColor Cyan
        Write-Host "Processing time: $($response.processing_time_seconds) seconds" -ForegroundColor Cyan
        
        if ($response.geojson) {
            # Create results directory if needed
            $resultsDir = "data\results"
            if (-not (Test-Path $resultsDir)) {
                New-Item -ItemType Directory -Path $resultsDir -Force | Out-Null
            }
            
            # Save GeoJSON
            $outputFile = "$resultsDir\detection_$JobId.geojson"
            $response.geojson | ConvertTo-Json -Depth 10 | Set-Content -Path $outputFile -Encoding UTF8
            
            Write-Host "`nGeoJSON saved to: $outputFile" -ForegroundColor Green
            Write-Host "View at: https://geojson.io" -ForegroundColor Magenta
            
            # Display feature summary
            if ($response.geojson.features) {
                Write-Host "`nDetection details:" -ForegroundColor Cyan
                foreach ($i in 0..([Math]::Min(4, $response.geojson.features.Count - 1))) {
                    $feature = $response.geojson.features[$i]
                    $props = $feature.properties
                    Write-Host "  Ship $($i+1): Confidence=$($props.confidence), Area=$($props.area_pixels)px" -ForegroundColor Yellow
                }
            }
        } else {
            Write-Host "`nNo GeoJSON data available" -ForegroundColor Yellow
        }
    }
    elseif ($response.status -eq "processing") {
        Write-Host "Job is still processing..." -ForegroundColor Yellow
    }
    elseif ($response.status -eq "failed") {
        Write-Host "Job failed!" -ForegroundColor Red
        Write-Host "Error: $($response.metadata.error)" -ForegroundColor Red
    }
    else {
        Write-Host "Job status: $($response.status)" -ForegroundColor Yellow
    }
    
} catch {
    Write-Host "Error fetching results: $_" -ForegroundColor Red
    exit 1
}
