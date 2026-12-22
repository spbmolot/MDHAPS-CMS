#!/bin/bash
# MDHAPS API Production Startup Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Starting MDHAPS API...${NC}"

# Check environment
if [ -z "$MDHAPS_ENV" ]; then
    export MDHAPS_ENV="production"
fi

echo -e "Environment: ${YELLOW}$MDHAPS_ENV${NC}"

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
    echo -e "${GREEN}✓${NC} Virtual environment activated"
fi

# Check required environment variables
required_vars=(
    "DATABASE_URL"
    "REDIS_URL"
    "SECRET_KEY"
)

missing_vars=()
for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        missing_vars+=("$var")
    fi
done

if [ ${#missing_vars[@]} -gt 0 ]; then
    echo -e "${RED}✗ Missing required environment variables:${NC}"
    for var in "${missing_vars[@]}"; do
        echo -e "  - $var"
    done
    exit 1
fi

echo -e "${GREEN}✓${NC} Environment variables validated"

# Run database migrations
echo -e "\n${YELLOW}Running database migrations...${NC}"
alembic upgrade head
echo -e "${GREEN}✓${NC} Migrations completed"

# Start Gunicorn with uvicorn workers
echo -e "\n${YELLOW}Starting Gunicorn...${NC}"

# Default configuration
WORKERS=${WORKERS:-$(nproc --all)}
WORKERS=$((WORKERS * 2))
BIND=${BIND:-"0.0.0.0:8000"}
LOG_LEVEL=${LOG_LEVEL:-"info"}

echo -e "Workers: ${YELLOW}$WORKERS${NC}"
echo -e "Bind: ${YELLOW}$BIND${NC}"
echo -e "Log Level: ${YELLOW}$LOG_LEVEL${NC}"

exec gunicorn \
    --config gunicorn_config.py \
    --bind "$BIND" \
    --workers "$WORKERS" \
    --worker-class uvicorn.workers.UvicornWorker \
    --log-level "$LOG_LEVEL" \
    --access-logfile - \
    --error-logfile - \
    app.main:app
