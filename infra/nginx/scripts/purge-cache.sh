#!/bin/bash

# Nginx Cache Purge Script для MDHAPS
# Usage: ./purge-cache.sh [all|path]

set -e

CACHE_DIR="/var/cache/nginx"
NGINX_HOST="127.0.0.1"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

function print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

function print_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

function print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

function purge_all() {
    print_info "Purging all cache directories..."

    if [ -d "$CACHE_DIR" ]; then
        sudo find "$CACHE_DIR" -type f -delete
        sudo find "$CACHE_DIR" -type d -empty -delete
        print_info "All cache cleared!"
    else
        print_warn "Cache directory not found: $CACHE_DIR"
    fi
}

function purge_path() {
    local path=$1
    print_info "Purging cache for path: $path"

    # Try PURGE request
    response=$(curl -s -X PURGE -o /dev/null -w "%{http_code}" "http://${NGINX_HOST}/purge${path}")

    if [ "$response" = "200" ] || [ "$response" = "204" ]; then
        print_info "Cache purged successfully (HTTP $response)"
    else
        print_error "Failed to purge cache (HTTP $response)"
        exit 1
    fi
}

function show_cache_stats() {
    print_info "Cache statistics:"

    if [ -d "$CACHE_DIR" ]; then
        for zone in proxy api fastcgi; do
            if [ -d "$CACHE_DIR/$zone" ]; then
                size=$(du -sh "$CACHE_DIR/$zone" | cut -f1)
                files=$(find "$CACHE_DIR/$zone" -type f | wc -l)
                echo "  $zone: $size ($files files)"
            fi
        done
    else
        print_warn "Cache directory not found"
    fi
}

# Main
case "${1:-}" in
    all)
        purge_all
        ;;
    stats)
        show_cache_stats
        ;;
    "")
        echo "Usage: $0 [all|stats|path]"
        echo ""
        echo "Examples:"
        echo "  $0 all              # Clear all cache"
        echo "  $0 stats            # Show cache statistics"
        echo "  $0 /blog/post-1     # Purge specific path"
        exit 1
        ;;
    *)
        purge_path "$1"
        ;;
esac

print_info "Done!"
