# SAR Ship Detection with Automatic Visualization
# Runs detection and opens HTML viewer in browser

param(
    [Parameter(Mandatory=$false)]
    [double[]]$BBox = @(103.85, 1.25, 103.90, 1.30),  # Singapore Port
    
    [Parameter(Mandatory=$false)]
    [string]$StartDate = "2025-12-01",
    
    [Parameter(Mandatory=$false)]
    [string]$EndDate = "2025-12-10",
    
    [Parameter(Mandatory=$false)]
    [double]$MinConfidence = 0.5
)

Write-Host "🛰️  SAR Ship Detection System" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host "Area: [$($BBox -join ', ')]" -ForegroundColor Yellow
Write-Host "Dates: $StartDate to $EndDate" -ForegroundColor Yellow
Write-Host "Min Confidence: $MinConfidence" -ForegroundColor Yellow
Write-Host ""

# Submit detection job
$body = @{
    bbox = $BBox
    start_date = $StartDate
    end_date = $EndDate
    polarization = "VV"
    min_confidence = $MinConfidence
} | ConvertTo-Json

Write-Host "Submitting detection request..." -ForegroundColor Cyan

try {
    $response = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships" -Method Post -Body $body -ContentType "application/json" -ErrorAction Stop
    $jobId = $response.job_id
    Write-Host "✓ Job submitted: $jobId" -ForegroundColor Green
} catch {
    Write-Host "✗ Failed to submit job: $_" -ForegroundColor Red
    exit 1
}

# Poll for completion
Write-Host "`nWaiting for processing..." -ForegroundColor Cyan
$maxWait = 120
$elapsed = 0
$completed = $false

while ($elapsed -lt $maxWait) {
    Start-Sleep -Seconds 5
    $elapsed += 5
    
    try {
        $status = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships/$jobId" -ErrorAction Stop
        
        if ($status.status -eq "completed") {
            $completed = $true
            Write-Host "✓ Detection completed in $($status.processing_time_seconds)s!" -ForegroundColor Green
            Write-Host ""
            Write-Host "📊 Results:" -ForegroundColor Cyan
            Write-Host "  Ships detected: $($status.num_detections)" -ForegroundColor Yellow
            
            if ($status.metadata.files) {
                Write-Host ""
                Write-Host "📁 Generated Files:" -ForegroundColor Cyan
                Write-Host "  GeoJSON:       data\results\$($status.metadata.files.geojson)" -ForegroundColor Gray
                Write-Host "  SAR Image:     data\results\$($status.metadata.files.sar_image)" -ForegroundColor Gray
                Write-Host "  Detection Mask:data\results\$($status.metadata.files.detection_mask)" -ForegroundColor Gray
                Write-Host "  HTML Viewer:   data\results\$($status.metadata.files.html_viewer)" -ForegroundColor Gray
                
                # Open HTML viewer in browser
                $htmlPath = "data\results\$($status.metadata.files.html_viewer)"
                if (Test-Path $htmlPath) {
                    Write-Host ""
                    Write-Host "🌐 Opening interactive viewer in browser..." -ForegroundColor Magenta
                    Start-Process $htmlPath
                } else {
                    Write-Host ""
                    Write-Host "⚠ HTML viewer not found at: $htmlPath" -ForegroundColor Yellow
                }
            }
            
            break
        }
        elseif ($status.status -eq "failed") {
            Write-Host "✗ Detection failed: $($status.metadata.error)" -ForegroundColor Red
            break
        }
        else {
            Write-Host "  Processing... ($elapsed s)" -ForegroundColor Gray
        }
    } catch {
        Write-Host "✗ Error checking status: $_" -ForegroundColor Red
        break
    }
}

if (-not $completed -and $elapsed -ge $maxWait) {
    Write-Host "⏱ Timeout reached. Job may still be processing." -ForegroundColor Yellow
    Write-Host "Check status: http://localhost:8000/detect-ships/$jobId" -ForegroundColor Gray
}

Write-Host ""
Write-Host "💡 Tip: To view SAR imagery + detections in QGIS:" -ForegroundColor Cyan
Write-Host "  1. Open QGIS" -ForegroundColor Gray
Write-Host "  2. Load: data\results\sar_image_*.tif" -ForegroundColor Gray
Write-Host "  3. Load: data\results\detection_*.geojson" -ForegroundColor Gray
