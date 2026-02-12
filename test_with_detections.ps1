# Test SAR Ship Detection with lower confidence threshold
# Singapore Strait - Port area

Write-Host "Testing ship detection with lower confidence threshold..." -ForegroundColor Cyan

$body = @{
    bbox = @(103.85, 1.25, 103.90, 1.30)  # Port of Singapore area
    start_date = "2025-12-01"
    end_date = "2025-12-10"
    polarization = "VV"
    min_confidence = 0.5  # Lower threshold to catch more detections
} | ConvertTo-Json

Write-Host "Submitting detection request..." -ForegroundColor Cyan

$response = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships" -Method Post -Body $body -ContentType "application/json"

Write-Host "`nJob submitted!" -ForegroundColor Green
Write-Host "Job ID: $($response.job_id)" -ForegroundColor Yellow

# Poll for results
$jobId = $response.job_id
$maxWait = 120 # 2 minutes
$elapsed = 0

while ($elapsed -lt $maxWait) {
    Start-Sleep -Seconds 10
    $elapsed += 10
    
    $status = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships/$jobId"
    Write-Host "Status: $($status.status)... ($elapsed s)" -ForegroundColor Yellow
    
    if ($status.status -eq "completed") {
        Write-Host "`nDetection completed!" -ForegroundColor Green
        Write-Host "Ships detected: $($status.num_detections)" -ForegroundColor Cyan
        
        # Save results
        $resultsDir = "data\results"
        if (-not (Test-Path $resultsDir)) {
            New-Item -ItemType Directory -Path $resultsDir -Force | Out-Null
        }
        
        $outputFile = "$resultsDir\detection_$jobId.geojson"
        $status.geojson | ConvertTo-Json -Depth 10 | Set-Content -Path $outputFile -Encoding UTF8
        
        Write-Host "Results saved to: $outputFile" -ForegroundColor Green
        Write-Host "`nTo view:" -ForegroundColor Magenta
        Write-Host "  1. Open https://geojson.io" -ForegroundColor Magenta
        Write-Host "  2. Drag and drop: $outputFile" -ForegroundColor Magenta
        
        break
    }
    elseif ($status.status -eq "failed") {
        Write-Host "`nDetection failed!" -ForegroundColor Red
        break
    }
}

if ($elapsed -ge $maxWait) {
    Write-Host "`nTimeout - check manually: http://localhost:8000/detect-ships/$jobId" -ForegroundColor Yellow
}
