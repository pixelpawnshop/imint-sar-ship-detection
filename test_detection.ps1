# Test SAR Ship Detection API
# Singapore Strait - smaller test area (0.2 x 0.2 degrees ~ 22km x 22km)

# Wait for API to be ready
Write-Host "Checking if API is ready..." -ForegroundColor Cyan
$maxRetries = 5
$retryCount = 0
while ($retryCount -lt $maxRetries) {
    try {
        $health = Invoke-RestMethod -Uri "http://localhost:8000/health" -ErrorAction Stop
        if ($health.status -eq "healthy") {
            Write-Host "API is ready!`n" -ForegroundColor Green
            break
        }
    } catch {
        $retryCount++
        if ($retryCount -lt $maxRetries) {
            Write-Host "API not ready yet, waiting... (attempt $retryCount/$maxRetries)" -ForegroundColor Yellow
            Start-Sleep -Seconds 2
        } else {
            Write-Host "API failed to start. Please check Docker logs with: docker-compose logs" -ForegroundColor Red
            exit 1
        }
    }
}

$body = @{
    bbox = @(103.8, 1.25, 103.85, 1.30)  # Very small area: ~5km x 5km
    start_date = "2025-12-01"
    end_date = "2025-12-10"
    polarization = "VV"
} | ConvertTo-Json

Write-Host "Submitting ship detection request for Singapore Strait..." -ForegroundColor Cyan

try {
    $response = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships" -Method Post -Body $body -ContentType "application/json" -ErrorAction Stop
} catch {
    Write-Host "`nFailed to submit detection request!" -ForegroundColor Red
    Write-Host "Error: $_" -ForegroundColor Red
    exit 1
}

Write-Host "`nJob submitted successfully!" -ForegroundColor Green
Write-Host "Job ID: $($response.job_id)" -ForegroundColor Yellow
Write-Host "Status: $($response.status)" -ForegroundColor Yellow

# Poll for  results
Write-Host "`nPolling for results (this may take a few minutes)..." -ForegroundColor Cyan
$jobId = $response.job_id
$maxPollTime = 300  # 5 minutes timeout
$pollStart = Get-Date

do {
    Start-Sleep -Seconds 10
    
    try {
        $status = Invoke-RestMethod -Uri "http://localhost:8000/detect-ships/$jobId" -ErrorAction Stop
        Write-Host "Status: $($status.status) - Processing..." -ForegroundColor Yellow
        
        if ($status.status -eq "completed") {
            Write-Host "`nDetection completed!" -ForegroundColor Green
            Write-Host "Ships detected: $($status.num_detections)" -ForegroundColor Cyan
            Write-Host "Processing time: $($status.processing_time_seconds) seconds" -ForegroundColor Cyan
            if ($status.geojson) {
                Write-Host "`nGeoJSON output saved successfully" -ForegroundColor Cyan
                Write-Host "You can view the results at: https://geojson.io" -ForegroundColor Magenta
            }
            break
        }
        elseif ($status.status -eq "failed") {
            Write-Host "`nDetection failed!" -ForegroundColor Red
            Write-Host "Error: $($status.metadata.error)" -ForegroundColor Red
            break
        }
        
        # Check timeout
        $elapsed = (Get-Date) - $pollStart
        if ($elapsed.TotalSeconds -gt $maxPollTime) {
            Write-Host "`nPolling timeout reached. Job may still be processing." -ForegroundColor Yellow
            Write-Host "Check status manually: http://localhost:8000/detect-ships/$jobId" -ForegroundColor Yellow
            break
        }
    } catch {
        Write-Host "Error checking job status: $_" -ForegroundColor Red
        break
    }
} while ($true)
