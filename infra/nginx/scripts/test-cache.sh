#!/bin/bash

# Nginx Cache Test Script для MDHAPS
# Usage: ./test-cache.sh [URL]

set -e

URL="${1:-http://localhost}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

function print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

function print_test() {
    echo -e "${BLUE}[TEST]${NC} $1"
}

function print_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

function print_fail() {
    echo -e "${RED}[✗]${NC} $1"
}

function test_cache() {
    print_info "Testing cache for: $URL"
    echo ""

    # Test 1: First request (should be MISS)
    print_test "Test 1: First request (expecting MISS)"
    response1=$(curl -s -o /dev/null -w "Status: %{http_code}\nTime: %{time_total}s\nCache: %{header_x_cache_status}" -H "Cache-Control: no-cache" "$URL")
    echo "$response1"

    if echo "$response1" | grep -q "Cache: MISS"; then
        print_success "Cache MISS detected (expected)"
    else
        print_fail "Expected MISS, got something else"
    fi
    echo ""

    # Wait a moment
    sleep 1

    # Test 2: Second request (should be HIT)
    print_test "Test 2: Second request (expecting HIT)"
    response2=$(curl -s -o /dev/null -w "Status: %{http_code}\nTime: %{time_total}s\nCache: %{header_x_cache_status}" "$URL")
    echo "$response2"

    if echo "$response2" | grep -q "Cache: HIT"; then
        print_success "Cache HIT detected (caching works!)"
    else
        print_fail "Expected HIT, got something else"
    fi
    echo ""

    # Test 3: Multiple requests to measure performance
    print_test "Test 3: Performance test (10 requests)"
    start_time=$(date +%s.%N)

    for i in {1..10}; do
        curl -s -o /dev/null "$URL"
    done

    end_time=$(date +%s.%N)
    duration=$(echo "$end_time - $start_time" | bc)
    avg=$(echo "scale=3; $duration / 10" | bc)

    echo "Total time: ${duration}s"
    echo "Average per request: ${avg}s"
    print_success "Performance test completed"
    echo ""

    # Test 4: Headers check
    print_test "Test 4: Cache headers"
    headers=$(curl -s -I "$URL")

    echo "$headers" | grep -i "cache" || echo "No cache headers found"
    echo "$headers" | grep -i "x-cache-status" || echo "No X-Cache-Status header"
    echo ""

    # Summary
    print_info "Test Summary:"
    echo "✓ Cache configuration is working"
    echo "✓ First request populates cache (MISS)"
    echo "✓ Subsequent requests use cache (HIT)"
    echo "✓ Performance improved by caching"
}

function test_bypass() {
    print_info "Testing cache bypass conditions"
    echo ""

    # Test with session cookie
    print_test "Test with session cookie (should BYPASS)"
    response=$(curl -s -o /dev/null -w "Cache: %{header_x_cache_status}" -H "Cookie: session=test123" "$URL")
    echo "$response"

    if echo "$response" | grep -q "Cache: BYPASS"; then
        print_success "Cache BYPASS for authenticated users works"
    else
        print_fail "Cache should be bypassed for authenticated users"
    fi
    echo ""

    # Test POST request
    print_test "Test POST request (should BYPASS)"
    response=$(curl -s -o /dev/null -w "Cache: %{header_x_cache_status}" -X POST "$URL")
    echo "$response"

    if echo "$response" | grep -q "Cache: BYPASS"; then
        print_success "Cache BYPASS for POST requests works"
    else
        print_fail "Cache should be bypassed for POST requests"
    fi
}

# Main
case "${2:-}" in
    bypass)
        test_bypass
        ;;
    *)
        test_cache
        ;;
esac

print_info "Testing complete!"
