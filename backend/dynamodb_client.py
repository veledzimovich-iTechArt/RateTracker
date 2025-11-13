"""
DynamoDB client for AWS Lambda deployment
"""
import os
import boto3
from datetime import datetime
from typing import List, Optional
from decimal import Decimal
from botocore.exceptions import ClientError

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
table_name = os.getenv('DYNAMODB_TABLE_NAME', 'exchange_rates')
table = dynamodb.Table(table_name)

def create_table_if_not_exists():
    """Create DynamoDB table if it doesn't exist"""
    try:
        table.load()
        return table
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            # Table doesn't exist, create it
            new_table = dynamodb.create_table(
                TableName=table_name,
                KeySchema=[
                    {
                        'AttributeName': 'id',
                        'KeyType': 'HASH'
                    }
                ],
                AttributeDefinitions=[
                    {
                        'AttributeName': 'id',
                        'AttributeType': 'S'
                    },
                    {
                        'AttributeName': 'timestamp',
                        'AttributeType': 'N'
                    }
                ],
                GlobalSecondaryIndexes=[
                    {
                        'IndexName': 'timestamp-index',
                        'KeySchema': [
                            {
                                'AttributeName': 'timestamp',
                                'KeyType': 'HASH'
                            }
                        ],
                        'Projection': {
                            'ProjectionType': 'ALL'
                        }
                    }
                ],
                BillingMode='PAY_PER_REQUEST'  # Free tier friendly
            )
            new_table.wait_until_exists()
            return new_table
        else:
            raise

def store_exchange_rate(from_currency: str, to_currency: str, rate: float, timestamp: datetime):
    """Store exchange rate in DynamoDB"""
    import uuid
    item = {
        'id': str(uuid.uuid4()),
        'from_currency': from_currency,
        'to_currency': to_currency,
        'rate': Decimal(str(rate)),
        'timestamp': int(timestamp.timestamp())
    }
    table.put_item(Item=item)
    return item

def get_exchange_rates(from_currency: str, to_currency: str, start_timestamp: int) -> List[dict]:
    """Get exchange rates from DynamoDB"""
    try:
        response = table.scan(
            FilterExpression='from_currency = :fc AND to_currency = :tc AND #ts >= :st',
            ExpressionAttributeNames={
                '#ts': 'timestamp'
            },
            ExpressionAttributeValues={
                ':fc': from_currency,
                ':tc': to_currency,
                ':st': start_timestamp
            }
        )
        items = response.get('Items', [])
        # Sort by timestamp
        items.sort(key=lambda x: x['timestamp'])
        return items
    except ClientError as e:
        print(f"Error querying DynamoDB: {e}")
        return []

def get_latest_exchange_rate(from_currency: str, to_currency: str) -> Optional[dict]:
    """Get latest exchange rate from DynamoDB"""
    try:
        response = table.scan(
            FilterExpression='from_currency = :fc AND to_currency = :tc',
            ExpressionAttributeValues={
                ':fc': from_currency,
                ':tc': to_currency
            }
        )
        items = response.get('Items', [])
        if not items:
            return None
        # Get item with highest timestamp
        latest = max(items, key=lambda x: int(x['timestamp']))
        return latest
    except ClientError as e:
        print(f"Error querying DynamoDB: {e}")
        return None

