#!/bin/bash
# Docker entrypoint script for SAR ship detection

set -e

echo "🚀 Starting SAR Ship Detection System..."

# Check if GEE credentials exist
if [ ! -f "/app/config/gee-credentials.json" ] && [ -z "$GEE_PROJECT_ID" ]; then
    echo "⚠️  WARNING: GEE credentials not found!"
    echo "   Please ensure GEE_PROJECT_ID is set in .env"
    echo "   Or mount service account credentials at /app/config/gee-credentials.json"
fi

# Create necessary directories
mkdir -p /app/data/{downloads,results,cache}

# Run database migrations (if any)
# python manage.py migrate

# Start the application
echo "✓ Starting API server on port ${API_PORT:-8000}..."
exec "$@"
