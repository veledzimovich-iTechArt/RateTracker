# AWS Deployment Guide

This directory contains scripts and templates for deploying the Exchange Rate Tracker application to AWS using a serverless architecture.

## Architecture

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

## Setup Instructions

### 1. Configure AWS Credentials

Run the setup script to configure your AWS credentials:

```bash
chmod +x scripts/aws/setup-credentials.sh
./scripts/aws/setup-credentials.sh
```

Or manually configure using:

```bash
aws configure
```

You'll need:
- AWS Access Key ID
- AWS Secret Access Key
- Default region (e.g., `us-east-1`)
- Default output format (e.g., `json`)

### 2. Deploy to AWS

Run the deployment script:

```bash
chmod +x scripts/aws/deploy.sh
./scripts/aws/deploy.sh
```

The script will:
1. Package the Lambda function with dependencies
2. Build the React frontend
3. Deploy CloudFormation stack (creates all AWS resources)
4. Upload Lambda function code
5. Upload frontend to S3

### 3. Environment Variables

You can customize the deployment by setting environment variables:

```bash
export STACK_NAME=my-exchange-tracker
export AWS_REGION=us-west-2
./scripts/aws/deploy.sh
```

## Local vs Cloud

The application automatically detects the environment:

- **Local**: Uses SQLite database and APScheduler
- **AWS Lambda**: Uses DynamoDB and EventBridge for scheduling

No code changes needed - the app detects AWS environment variables.

## Manual Deployment Steps

If you prefer to deploy manually:

### 1. Package Lambda Function

```bash
cd backend
pip install -r ../requirements-lambda.txt -t .
zip -r ../scripts/aws/lambda-deployment.zip . -x "*.pyc" -x "__pycache__/*"
```

### 2. Deploy CloudFormation Stack

```bash
aws cloudformation create-stack \
  --stack-name exchange-rate-tracker \
  --template-body file://scripts/aws/cloudformation.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --region us-east-1
```

### 3. Update Lambda Function

```bash
aws lambda update-function-code \
  --function-name exchange-rate-tracker-api \
  --zip-file fileb://scripts/aws/lambda-deployment.zip
```

### 4. Build and Upload Frontend

```bash
cd frontend
npm install
npm run build
aws s3 sync build/ s3://YOUR_BUCKET_NAME --delete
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

Wait for stack deletion to complete:

```bash
aws cloudformation wait stack-delete-complete --stack-name exchange-rate-tracker
```

## Cost Estimation (Free Tier)

- **Lambda**: 1M free requests/month, 400,000 GB-seconds compute time
- **API Gateway**: 1M free API calls/month
- **DynamoDB**: 25 GB storage, 25 read/write capacity units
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

Check S3 bucket permissions and website configuration:

```bash
aws s3 website s3://YOUR_BUCKET_NAME --index-document index.html
```

## Notes

- The application uses DynamoDB with PAY_PER_REQUEST billing mode (Free Tier friendly)
- EventBridge triggers the Lambda function at fixed times (00:00, 06:00, 12:00, 18:00 UTC) to fetch exchange rates
- CORS is configured to allow requests from the S3 frontend
- The frontend automatically detects the environment and uses the appropriate API URL

