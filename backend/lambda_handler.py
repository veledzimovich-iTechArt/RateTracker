"""
AWS Lambda handler for FastAPI application
"""
import os
import json
from mangum import Mangum
from main import app, fetch_exchange_rate

# Initialize DynamoDB table on cold start
if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
    from dynamodb_client import create_table_if_not_exists
    try:
        create_table_if_not_exists()
    except Exception as e:
        print(f"Warning: Could not initialize DynamoDB table: {e}")

# Create Mangum handler for FastAPI
handler = Mangum(app, lifespan="off")

def lambda_handler(event, context):
    """
    AWS Lambda handler function
    Handles both API Gateway events and EventBridge scheduled events
    """
    # Check if this is an EventBridge scheduled event
    if "source" in event and event.get("source") == "aws.events":
        # This is a scheduled event from EventBridge
        # Extract path from event input if present
        if "path" in event:
            # EventBridge with custom input
            return handler(event, context)
        else:
            # Direct EventBridge trigger - call fetch_exchange_rate directly
            import asyncio
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            loop.run_until_complete(fetch_exchange_rate())
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Exchange rate fetched successfully"})
            }

    # Regular API Gateway event
    return handler(event, context)
