# AWS Deployment Guide

This guide explains how to deploy the Exchange Rate Tracker application to AWS using a serverless architecture.

## Architecture Overview

The application uses:
- **AWS Lambda**: Backend API (FastAPI)
- **API Gateway**: REST API endpoint
- **S3**: Frontend static hosting
- **DynamoDB**: Database (serverless, Free Tier friendly)
- **EventBridge**: Scheduled tasks (fetch exchange rates at 00:00, 06:00, 12:00, 18:00 UTC)

## Prerequisites

1. **AWS Account** with Free Tier access
2. **AWS CLI** installed and configured
3. **Python 3.12+** installed (Lambda uses Python 3.12 runtime)
4. **Node.js and npm** installed
5. **Zip** utility installed

## Quick Start

### 1. Configure AWS Credentials

```bash
chmod +x scripts/aws/setup-credentials.sh
./scripts/aws/setup-credentials.sh
```

Or manually:

```bash
aws configure
```

You'll need:
- AWS Access Key ID
- AWS Secret Access Key
- Default region (e.g., `us-east-1`)
- Default output format (e.g., `json`)

### 2. Deploy to AWS

```bash
chmod +x scripts/aws/deploy.sh
./scripts/aws/deploy.sh
```

The deployment script will:
1. Package the Lambda function with dependencies
2. Build the React frontend
3. Deploy CloudFormation stack (creates all AWS resources)
4. Upload Lambda function code
5. Upload frontend to S3
6. Configure API URL in frontend

## Environment Detection

The application automatically detects the environment:

- **Local Development**:
  - Uses SQLite database
  - Uses APScheduler for periodic tasks
  - Runs on `http://localhost:8000`

- **AWS Lambda**:
  - Uses DynamoDB database
  - Uses EventBridge for scheduled tasks
  - Detected via `AWS_LAMBDA_FUNCTION_NAME` environment variable

No code changes needed - the app automatically switches between local and cloud modes.

## Customization

You can customize the deployment with environment variables:

```bash
export STACK_NAME=my-exchange-tracker
export AWS_REGION=us-west-2
./scripts/aws/deploy.sh
```

## Stack Outputs

After deployment, get the stack outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name exchange-rate-tracker \
  --query "Stacks[0].Outputs"
```

Key outputs:
- `ApiGatewayUrl`: API endpoint URL
- `FrontendUrl`: Frontend website URL
- `LambdaFunctionName`: Lambda function name
- `DynamoDBTableName`: DynamoDB table name

## Updating the Application

To update the application after initial deployment:

```bash
./scripts/aws/deploy.sh
```

The script will update the existing stack.

## Cleanup

To remove all AWS resources:

```bash
aws cloudformation delete-stack --stack-name exchange-rate-tracker
```

Wait for stack deletion:

```bash
aws cloudformation wait stack-delete-complete --stack-name exchange-rate-tracker
```

## Cost Estimation (Free Tier)

- **Lambda**: 1M free requests/month, 400,000 GB-seconds compute time
- **API Gateway**: 1M free API calls/month
- **DynamoDB**: 25 GB storage, 25 read/write capacity units (PAY_PER_REQUEST mode)
- **S3**: 5 GB storage, 20,000 GET requests
- **EventBridge**: 14 million custom events/month

For this application, you should stay well within Free Tier limits.

## Troubleshooting

### Lambda Function Errors

Check CloudWatch Logs:

```bash
aws logs tail /aws/lambda/exchange-rate-tracker-api --follow
```

### API Gateway Issues

Test the API directly:

```bash
curl https://YOUR_API_GATEWAY_URL/prod/api/exchange-rates/latest
```

### Frontend Not Loading

Check S3 bucket permissions:

```bash
aws s3api get-bucket-website --bucket YOUR_BUCKET_NAME
```

### DynamoDB Table Not Created

The table is created automatically by CloudFormation. Check stack events:

```bash
aws cloudformation describe-stack-events --stack-name exchange-rate-tracker
```

## Local Development

To run locally (with SQLite):

```bash
./app_run.sh
```

The application will:
- Use SQLite database
- Start APScheduler for periodic exchange rate fetching
- Run backend on `http://localhost:8000`
- Run frontend on `http://localhost:3000`

## Notes

- The application uses DynamoDB with PAY_PER_REQUEST billing mode (Free Tier friendly)
- EventBridge triggers the Lambda function at fixed times (00:00, 06:00, 12:00, 18:00 UTC) to fetch exchange rates
- CORS is configured to allow requests from the S3 frontend
- The frontend automatically detects the environment and uses the appropriate API URL
- API URL is automatically injected into the frontend build during deployment

