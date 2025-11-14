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
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
STACK_NAME="${STACK_NAME:-exchange-rate-tracker}"
REGION="${AWS_REGION:-us-east-1}"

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

# Clean local SQLite database
echo -e "${YELLOW}Cleaning local SQLite database...${NC}"
SQLITE_DB="$PROJECT_ROOT/exchange_rates.db"
if [ -f "$SQLITE_DB" ]; then
    rm -f "$SQLITE_DB"
    echo -e "${GREEN}✓ Local SQLite database removed${NC}"
else
    echo -e "${YELLOW}  No local SQLite database found${NC}"
fi

# Also check in backend directory
SQLITE_DB_BACKEND="$BACKEND_DIR/exchange_rates.db"
if [ -f "$SQLITE_DB_BACKEND" ]; then
    rm -f "$SQLITE_DB_BACKEND"
    echo -e "${GREEN}✓ Backend SQLite database removed${NC}"
fi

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
    
    # Scan and delete all items
    echo -e "${YELLOW}  Deleting all items from DynamoDB table...${NC}"
    
    # Get all items
    ITEMS=$(aws_cmd dynamodb scan \
        --table-name "$TABLE_NAME" \
        --region "$REGION" \
        --query "Items[*].[id.S]" \
        --output text 2>/dev/null || echo "")
    
    if [ -n "$ITEMS" ] && [ "$ITEMS" != "None" ]; then
        # Delete items in batches
        DELETED_COUNT=0
        for ITEM_ID in $ITEMS; do
            if [ -n "$ITEM_ID" ] && [ "$ITEM_ID" != "None" ]; then
                aws_cmd dynamodb delete-item \
                    --table-name "$TABLE_NAME" \
                    --region "$REGION" \
                    --key "{\"id\": {\"S\": \"$ITEM_ID\"}}" \
                    &>/dev/null || true
                DELETED_COUNT=$((DELETED_COUNT + 1))
            fi
        done
        
        if [ $DELETED_COUNT -gt 0 ]; then
            echo -e "${GREEN}✓ Deleted $DELETED_COUNT items from DynamoDB table${NC}"
        else
            echo -e "${YELLOW}  No items found in DynamoDB table${NC}"
        fi
    else
        echo -e "${YELLOW}  DynamoDB table is already empty${NC}"
    fi
else
    echo -e "${YELLOW}  DynamoDB table '$TABLE_NAME' not found (may not be deployed yet)${NC}"
fi

echo -e "${GREEN}Database cleanup completed!${NC}"

