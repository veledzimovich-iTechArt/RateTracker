#!/bin/bash

# Cleanup script for Exchange Rate Tracker databases
# Cleans both local SQLite database and AWS DynamoDB table

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
STACK_NAME="${STACK_NAME:-exchange-rate-tracker}"
REGION="${AWS_REGION:-eu-north-1}"

# Parse command line arguments for profile
AWS_PROFILE="${AWS_PROFILE}"
while [[ $# -gt 0 ]]; do
    case $1 in
        --profile)
            AWS_PROFILE="$2"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

# Export AWS_PROFILE if set
if [ -n "$AWS_PROFILE" ]; then
    export AWS_PROFILE
fi

# Helper function to run AWS CLI commands with profile if needed
aws_cmd() {
    if [ -n "$AWS_PROFILE" ]; then
        aws --profile "$AWS_PROFILE" "$@"
    else
        aws "$@"
    fi
}

echo -e "${YELLOW}Starting database cleanup...${NC}"

# Stop backend if running to prevent database recreation
echo -e "${YELLOW}Checking if backend is running...${NC}"
BACKEND_PID_FILE="$PROJECT_ROOT/.backend.pid"
if [ -f "$BACKEND_PID_FILE" ]; then
    BACKEND_PID=$(cat "$BACKEND_PID_FILE" 2>/dev/null || echo "")
    if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
        echo -e "${YELLOW}  Backend is running (PID: $BACKEND_PID), stopping it...${NC}"
        kill "$BACKEND_PID" 2>/dev/null || true
        sleep 2
        # Force kill if still running
        if kill -0 "$BACKEND_PID" 2>/dev/null; then
            kill -9 "$BACKEND_PID" 2>/dev/null || true
        fi
        rm -f "$BACKEND_PID_FILE"
        echo -e "${GREEN}✓ Backend stopped${NC}"
    else
        rm -f "$BACKEND_PID_FILE"
    fi
fi

# Also check for processes on port 8000
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${YELLOW}  Found process on port 8000, stopping it...${NC}"
    lsof -ti :8000 | xargs kill -9 2>/dev/null || true
    sleep 1
    echo -e "${GREEN}✓ Port 8000 cleared${NC}"
fi

# Clean local SQLite database
echo -e "${YELLOW}Cleaning local SQLite database...${NC}"

# Find and remove all exchange_rates.db files
DB_FILES=$(find "$PROJECT_ROOT" -name "exchange_rates.db" -type f 2>/dev/null | grep -v node_modules | grep -v ".git" | grep -v ".pytest_cache" | grep -v "lambda-package" || true)

if [ -n "$DB_FILES" ]; then
    REMOVED_COUNT=0
    for DB_FILE in $DB_FILES; do
        rm -f "$DB_FILE"
        echo -e "${GREEN}✓ Removed: $DB_FILE${NC}"
        REMOVED_COUNT=$((REMOVED_COUNT + 1))
    done
    echo -e "${GREEN}✓ Removed $REMOVED_COUNT SQLite database file(s)${NC}"
else
    echo -e "${YELLOW}  No SQLite database files found${NC}"
fi

# Also explicitly check common locations
for DB_PATH in "$PROJECT_ROOT/exchange_rates.db" "$BACKEND_DIR/exchange_rates.db" "$PROJECT_ROOT/backend/exchange_rates.db"; do
    if [ -f "$DB_PATH" ]; then
        rm -f "$DB_PATH"
        echo -e "${GREEN}✓ Removed: $DB_PATH${NC}"
    fi
done

# Clean AWS DynamoDB table
echo -e "${YELLOW}Cleaning AWS DynamoDB table...${NC}"

# Get table name from CloudFormation stack
TABLE_NAME=""
if aws_cmd cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$REGION" &>/dev/null; then
    TABLE_NAME=$(aws_cmd cloudformation describe-stacks \
        --stack-name "$STACK_NAME" \
        --region "$REGION" \
        --query "Stacks[0].Outputs[?OutputKey=='DynamoDBTableName'].OutputValue" \
        --output text 2>/dev/null || echo "")
fi

# If not found in stack, try default name
if [ -z "$TABLE_NAME" ] || [ "$TABLE_NAME" == "None" ]; then
    TABLE_NAME="exchange-rates"
    echo -e "${YELLOW}  Using default table name: $TABLE_NAME${NC}"
fi

# Check if table exists
if aws_cmd dynamodb describe-table --table-name "$TABLE_NAME" --region "$REGION" &>/dev/null; then
    echo -e "${YELLOW}  Found DynamoDB table: $TABLE_NAME${NC}"

    # Scan and delete all items (handle pagination)
    echo -e "${YELLOW}  Deleting all items from DynamoDB table...${NC}"

    # Get initial count
    INITIAL_COUNT=$(aws_cmd dynamodb scan \
        --table-name "$TABLE_NAME" \
        --region "$REGION" \
        --select COUNT \
        --output text \
        --query "Count" 2>/dev/null || echo "0")

    if [ "$INITIAL_COUNT" == "0" ] || [ -z "$INITIAL_COUNT" ]; then
        echo -e "${YELLOW}  DynamoDB table is already empty${NC}"
    else
        echo -e "${YELLOW}  Found $INITIAL_COUNT item(s) to delete...${NC}"

        # Delete all items using scan and delete in batches
        DELETED_COUNT=0
        NEXT_TOKEN=""

        while true; do
            # Build scan command
            SCAN_CMD="aws_cmd dynamodb scan --table-name \"$TABLE_NAME\" --region \"$REGION\""
            if [ -n "$NEXT_TOKEN" ] && [ "$NEXT_TOKEN" != "null" ]; then
                SCAN_CMD="$SCAN_CMD --starting-token \"$NEXT_TOKEN\""
            fi

            # Scan for items
            SCAN_RESULT=$(eval "$SCAN_CMD" 2>/dev/null || echo "")

            if [ -z "$SCAN_RESULT" ]; then
                break
            fi

            # Extract items and delete them
            ITEM_IDS=$(echo "$SCAN_RESULT" | python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    items = data.get('Items', [])
    for item in items:
        item_id = item.get('id', {}).get('S', '')
        if item_id:
            print(item_id)
    # Check for next token
    if 'NextToken' in data:
        print('__NEXT_TOKEN__' + data['NextToken'], file=sys.stderr)
except:
    pass
" 2>&1)

            # Extract next token if present
            NEXT_TOKEN=$(echo "$ITEM_IDS" | grep "__NEXT_TOKEN__" | sed 's/__NEXT_TOKEN__//' || echo "")
            ITEM_IDS=$(echo "$ITEM_IDS" | grep -v "__NEXT_TOKEN__" || echo "")

            # Delete each item
            for ITEM_ID in $ITEM_IDS; do
                if [ -n "$ITEM_ID" ] && [ "$ITEM_ID" != "None" ]; then
                    aws_cmd dynamodb delete-item \
                        --table-name "$TABLE_NAME" \
                        --region "$REGION" \
                        --key "{\"id\": {\"S\": \"$ITEM_ID\"}}" \
                        &>/dev/null || true
                    DELETED_COUNT=$((DELETED_COUNT + 1))
                fi
            done

            # Break if no more items
            if [ -z "$NEXT_TOKEN" ] || [ "$NEXT_TOKEN" == "null" ]; then
                break
            fi
        done

        if [ $DELETED_COUNT -gt 0 ]; then
            echo -e "${GREEN}✓ Deleted $DELETED_COUNT items from DynamoDB table${NC}"
        else
            echo -e "${YELLOW}  No items were deleted (may have been deleted concurrently)${NC}"
        fi
    fi
else
    echo -e "${YELLOW}  DynamoDB table '$TABLE_NAME' not found (may not be deployed yet)${NC}"
fi

echo -e "${GREEN}Database cleanup completed!${NC}"

