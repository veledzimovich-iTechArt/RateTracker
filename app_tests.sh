#!/bin/bash

# Test runner script for the Exchange Rate Tracker application
# This script provides various options for running tests

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -h, --help              Show this help message"
    echo "  -a, --all               Run all tests (default)"
    echo "  -u, --unit              Run only unit tests"
    echo "  -i, --integration       Run only integration tests"
    echo "  -c, --coverage          Run tests with coverage report"
    echo "  -v, --verbose           Run tests in verbose mode"
    echo "  -f, --fast              Run tests quickly (skip slow tests)"
    echo "  -k, --keyword KEYWORD   Run tests matching keyword"
    echo "  -m, --marker MARKER     Run tests with specific marker"
    echo "  --clean                 Clean test database before running"
    echo "  --install               Install test dependencies"
    echo ""
    echo "Examples:"
    echo "  $0                      # Run all tests"
    echo "  $0 -u                   # Run only unit tests"
    echo "  $0 -c                   # Run with coverage"
    echo "  $0 -k test_api          # Run tests matching 'test_api'"
    echo "  $0 -m database          # Run tests marked as 'database'"
}

# Default values
RUN_ALL=true
RUN_UNIT=false
RUN_INTEGRATION=false
RUN_COVERAGE=false
VERBOSE=false
FAST=false
KEYWORD=""
MARKER=""
CLEAN=false
INSTALL=false

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_usage
            exit 0
            ;;
        -a|--all)
            RUN_ALL=true
            shift
            ;;
        -u|--unit)
            RUN_UNIT=true
            RUN_ALL=false
            shift
            ;;
        -i|--integration)
            RUN_INTEGRATION=true
            RUN_ALL=false
            shift
            ;;
        -c|--coverage)
            RUN_COVERAGE=true
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -f|--fast)
            FAST=true
            shift
            ;;
        -k|--keyword)
            KEYWORD="$2"
            RUN_ALL=false
            shift 2
            ;;
        -m|--marker)
            MARKER="$2"
            RUN_ALL=false
            shift 2
            ;;
        --clean)
            CLEAN=true
            shift
            ;;
        --install)
            INSTALL=true
            shift
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Get the script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"

# Change to backend directory
cd "$PROJECT_ROOT/backend"

# Install dependencies if requested
if [ "$INSTALL" = true ]; then
    print_status "Installing test dependencies..."
    pip install -r requirements.txt
    print_success "Dependencies installed successfully"
    exit 0
fi

# Clean test database if requested
if [ "$CLEAN" = true ]; then
    print_status "Cleaning test database..."
    rm -f tests/test_exchange_rates.db
    print_success "Test database cleaned"
fi

# Build pytest command
PYTEST_CMD="pytest tests/"

# Add verbosity
if [ "$VERBOSE" = true ]; then
    PYTEST_CMD="$PYTEST_CMD -vv"
fi

# Add coverage
if [ "$RUN_COVERAGE" = true ]; then
    PYTEST_CMD="$PYTEST_CMD --cov=backend --cov-report=html --cov-report=term-missing"
fi

# Add fast mode (skip slow tests)
if [ "$FAST" = true ]; then
    PYTEST_CMD="$PYTEST_CMD -m 'not slow'"
fi

# Add keyword filter
if [ -n "$KEYWORD" ]; then
    PYTEST_CMD="$PYTEST_CMD -k $KEYWORD"
fi

# Add marker filter
if [ -n "$MARKER" ]; then
    PYTEST_CMD="$PYTEST_CMD -m $MARKER"
fi

# Add specific test types
if [ "$RUN_UNIT" = true ]; then
    PYTEST_CMD="$PYTEST_CMD -m unit"
elif [ "$RUN_INTEGRATION" = true ]; then
    PYTEST_CMD="$PYTEST_CMD -m integration"
fi

# Run the tests
print_status "Running tests with command: $PYTEST_CMD"
echo ""

# Execute the pytest command
if eval $PYTEST_CMD; then
    print_success "All tests passed!"

    # Show coverage report location if coverage was run
    if [ "$RUN_COVERAGE" = true ]; then
        echo ""
        print_status "Coverage report generated in: backend/htmlcov/index.html"
    fi

    exit 0
else
    print_error "Some tests failed!"
    exit 1
fi
