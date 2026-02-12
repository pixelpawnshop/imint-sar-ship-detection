# PowerShell script for easy Docker management
# Usage: .\docker-run.ps1 [command]

param(
    [Parameter(Position=0)]
    [string]$Command = "help"
)

function Show-Help {
    Write-Host "SAR Ship Detection - Docker Management Script" -ForegroundColor Cyan
    Write-Host "=============================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Usage: .\docker-run.ps1 [command]" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Commands:" -ForegroundColor Green
    Write-Host "  build       - Build Docker image"
    Write-Host "  up          - Start services (production)"
    Write-Host "  dev         - Start in development mode (hot reload)"
    Write-Host "  down        - Stop services"
    Write-Host "  logs        - Show logs"
    Write-Host "  shell       - Enter container shell"
    Write-Host "  test        - Run tests inside container"
    Write-Host "  restart     - Restart services"
    Write-Host "  clean       - Remove containers and images"
    Write-Host "  status      - Show container status"
    Write-Host "  health      - Check API health"
    Write-Host ""
}

function Build-Image {
    Write-Host "🔨 Building Docker image..." -ForegroundColor Yellow
    docker-compose build
}

function Start-Production {
    Write-Host "🚀 Starting services (production)..." -ForegroundColor Green
    docker-compose up -d
    Write-Host "✓ Services started!" -ForegroundColor Green
    Write-Host "API available at: http://localhost:8000" -ForegroundColor Cyan
    Write-Host "Docs available at: http://localhost:8000/docs" -ForegroundColor Cyan
}

function Start-Development {
    Write-Host "🛠️  Starting services (development mode)..." -ForegroundColor Green
    docker-compose -f docker-compose.dev.yml up
}

function Stop-Services {
    Write-Host "⏹️  Stopping services..." -ForegroundColor Yellow
    docker-compose down
}

function Show-Logs {
    Write-Host "📋 Showing logs..." -ForegroundColor Cyan
    docker-compose logs -f ship-detection-api
}

function Enter-Shell {
    Write-Host "🐚 Entering container shell..." -ForegroundColor Cyan
    docker exec -it sar-ship-detection bash
}

function Invoke-Tests {
    Write-Host "🧪 Running tests..." -ForegroundColor Yellow
    docker exec sar-ship-detection pytest tests/ -v
}

function Restart-Services {
    Write-Host "🔄 Restarting services..." -ForegroundColor Yellow
    docker-compose restart
}

function Clear-All {
    Write-Host "🧹 Cleaning up Docker resources..." -ForegroundColor Red
    $response = Read-Host "This will remove containers and images. Continue? (y/N)"
    if ($response -eq "y") {
        docker-compose down -v
        docker rmi sar-ship-detection
        Write-Host "✓ Cleanup complete" -ForegroundColor Green
    } else {
        Write-Host "Cancelled" -ForegroundColor Yellow
    }
}

function Show-Status {
    Write-Host "📊 Container Status:" -ForegroundColor Cyan
    docker-compose ps
}

function Test-Health {
    Write-Host "🏥 Checking API health..." -ForegroundColor Cyan
    try {
        $response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
        Write-Host "✓ API is healthy!" -ForegroundColor Green
        Write-Host ($response | ConvertTo-Json -Depth 3)
    } catch {
        Write-Host "✗ API is not responding" -ForegroundColor Red
        Write-Host "Error: $($_.Exception.Message)"
    }
}

# Main command router
switch ($Command.ToLower()) {
    "build"   { Build-Image }
    "up"      { Start-Production }
    "dev"     { Start-Development }
    "down"    { Stop-Services }
    "logs"    { Show-Logs }
    "shell"   { Enter-Shell }
    "test"    { Invoke-Tests }
    "restart" { Restart-Services }
    "clean"   { Clear-All }
    "status"  { Show-Status }
    "health"  { Test-Health }
    "help"    { Show-Help }
    default   { 
        Write-Host "Unknown command: $Command" -ForegroundColor Red
        Show-Help 
    }
}
