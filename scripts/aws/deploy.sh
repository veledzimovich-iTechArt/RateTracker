#!/bin/bash

# AWS Deployment Script for Exchange Rate Tracker
# This script deploys the application to AWS Lambda, API Gateway, and S3

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
AWS_DIR="$PROJECT_ROOT/scripts/aws"
BACKEND_DIR="$PROJECT_ROOT/backend"
FRONTEND_DIR="$PROJECT_ROOT/frontend"
LAMBDA_PACKAGE_DIR="$AWS_DIR/lambda-package"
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

echo -e "${GREEN}🚀 Starting AWS Deployment...${NC}"

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo -e "${RED}❌ AWS CLI is not installed. Please install it first.${NC}"
    exit 1
fi

# Check if credentials are configured
if ! aws_cmd sts get-caller-identity &> /dev/null; then
    if [ -n "$AWS_PROFILE" ]; then
        echo -e "${RED}❌ AWS credentials not configured for profile '$AWS_PROFILE'.${NC}"
        echo -e "${YELLOW}Run: ./scripts/aws/setup-credentials.sh $AWS_PROFILE${NC}"
    else
        echo -e "${RED}❌ AWS credentials not configured. Please run 'aws configure' first.${NC}"
    fi
    exit 1
fi

AWS_ACCOUNT_ID=$(aws_cmd sts get-caller-identity --query Account --output text)

echo -e "${GREEN}✓ AWS Account: ${AWS_ACCOUNT_ID}${NC}"
if [ -n "$AWS_PROFILE" ]; then
    echo -e "${GREEN}✓ AWS Profile: ${AWS_PROFILE}${NC}"
fi
echo -e "${GREEN}✓ Region: ${REGION}${NC}"
echo -e "${GREEN}✓ Stack Name: ${STACK_NAME}${NC}"

# Create necessary directories
mkdir -p "$LAMBDA_PACKAGE_DIR"
mkdir -p "$AWS_DIR"

# Step 1: Package Lambda function
echo -e "\n${YELLOW}📦 Packaging Lambda function...${NC}"
cd "$PROJECT_ROOT"

# Clean package directory
rm -rf "$LAMBDA_PACKAGE_DIR"
mkdir -p "$LAMBDA_PACKAGE_DIR"

# Copy backend files to package directory
cp -r "$BACKEND_DIR"/* "$LAMBDA_PACKAGE_DIR/" 2>/dev/null || true
rm -rf "$LAMBDA_PACKAGE_DIR/__pycache__" "$LAMBDA_PACKAGE_DIR/tests" 2>/dev/null || true

# Check if Docker is available and running for Lambda-compatible builds
if command -v docker &> /dev/null && docker info &> /dev/null; then
    echo -e "${YELLOW}Using Docker to build Lambda-compatible package...${NC}"
    # Use Docker to install dependencies in a Lambda-compatible environment
    docker run --rm -v "$PROJECT_ROOT:/var/task" \
        public.ecr.aws/lambda/python:3.12 \
        /bin/bash -c "pip install -q -r /var/task/requirements-lambda.txt -t /var/task/aws/lambda-package && chmod -R 755 /var/task/aws/lambda-package"
else
    echo -e "${YELLOW}Using pip with platform-specific wheels for Lambda...${NC}"
    # Install all dependencies with platform flag to get Linux-compatible wheels
    pip3 install --platform manylinux2014_x86_64 --target "$LAMBDA_PACKAGE_DIR" \
        --implementation cp --python-version 3.12 --only-binary=:all: --upgrade \
        -r requirements-lambda.txt 2>&1 | grep -v "WARNING: Target directory" || \
    # Fallback: install without platform restriction if binary wheels not available
    pip3 install --target "$LAMBDA_PACKAGE_DIR" --upgrade \
        -r requirements-lambda.txt 2>&1 | grep -v "WARNING: Target directory" || true
fi

# Create deployment package
cd "$LAMBDA_PACKAGE_DIR"
zip -q -r "$AWS_DIR/lambda-deployment.zip" . -x "*.pyc" -x "__pycache__/*" -x "*.db" -x "tests/*" -x "*.dist-info/*" -x "*.egg-info/*"
cd "$PROJECT_ROOT"

echo -e "${GREEN}✓ Lambda package created${NC}"

# Step 2: Build frontend
echo -e "\n${YELLOW}🏗️  Building frontend...${NC}"
cd "$FRONTEND_DIR"
npm install --silent
npm run build
cd "$PROJECT_ROOT"

echo -e "${GREEN}✓ Frontend built${NC}"

# Step 3: Deploy CloudFormation stack
echo -e "\n${YELLOW}☁️  Deploying CloudFormation stack...${NC}"

# Check if stack exists
if aws_cmd cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$REGION" &> /dev/null; then
    echo -e "${YELLOW}Stack exists, updating...${NC}"
    UPDATE_OUTPUT=$(aws_cmd cloudformation update-stack \
        --stack-name "$STACK_NAME" \
        --template-body file://"$AWS_DIR/cloudformation.yaml" \
        --capabilities CAPABILITY_NAMED_IAM \
        --region "$REGION" 2>&1)

    if echo "$UPDATE_OUTPUT" | grep -q "No updates are to be performed"; then
        echo -e "${YELLOW}No updates to stack${NC}"
    else
        echo -e "${YELLOW}Waiting for stack update to complete...${NC}"
        aws_cmd cloudformation wait stack-update-complete --stack-name "$STACK_NAME" --region "$REGION"
    fi
else
    echo -e "${YELLOW}Creating new stack...${NC}"
    aws_cmd cloudformation create-stack \
        --stack-name "$STACK_NAME" \
        --template-body file://"$AWS_DIR/cloudformation.yaml" \
        --capabilities CAPABILITY_NAMED_IAM \
        --region "$REGION"

    echo -e "${YELLOW}Waiting for stack creation to complete...${NC}"
    aws_cmd cloudformation wait stack-create-complete --stack-name "$STACK_NAME" --region "$REGION"
fi

# Step 4: Upload Lambda function
echo -e "\n${YELLOW}📤 Uploading Lambda function...${NC}"
LAMBDA_FUNCTION_NAME=$(aws_cmd cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query "Stacks[0].Outputs[?OutputKey=='LambdaFunctionName'].OutputValue" \
    --output text)

aws_cmd lambda update-function-code \
    --function-name "$LAMBDA_FUNCTION_NAME" \
    --zip-file "fileb://$AWS_DIR/lambda-deployment.zip" \
    --region "$REGION" \
    > /dev/null

echo -e "${GREEN}✓ Lambda function updated${NC}"

# Step 5: Get API URL and update frontend
echo -e "\n${YELLOW}🔗 Getting API Gateway URL...${NC}"
API_URL=$(aws_cmd cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query "Stacks[0].Outputs[?OutputKey=='ApiGatewayUrl'].OutputValue" \
    --output text)

if [ -z "$API_URL" ]; then
    echo -e "${YELLOW}⚠️  API URL not found in stack outputs. Frontend will use default configuration.${NC}"
else
    echo -e "${GREEN}✓ API URL: ${API_URL}${NC}"
    # Create .env file for frontend build with API URL
    echo "REACT_APP_API_URL=$API_URL" > "$FRONTEND_DIR/.env.production"
    echo -e "${GREEN}✓ Created .env.production with API URL${NC}"

    # Rebuild frontend with API URL
    echo -e "${YELLOW}🏗️  Rebuilding frontend with API URL...${NC}"
    cd "$FRONTEND_DIR"
    npm run build
    cd "$PROJECT_ROOT"
    echo -e "${GREEN}✓ Frontend rebuilt with API URL${NC}"
fi

# Step 6: Upload frontend to S3
echo -e "\n${YELLOW}📤 Uploading frontend to S3...${NC}"
S3_BUCKET=$(aws_cmd cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query "Stacks[0].Outputs[?OutputKey=='FrontendBucketName'].OutputValue" \
    --output text)

aws_cmd s3 sync "$FRONTEND_DIR/build" "s3://$S3_BUCKET" --delete --quiet

echo -e "${GREEN}✓ Frontend uploaded to S3${NC}"

# Step 7: Get outputs
echo -e "\n${GREEN}✅ Deployment complete!${NC}\n"
echo -e "${GREEN}📋 Stack Outputs:${NC}"
aws_cmd cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query "Stacks[0].Outputs[*].[OutputKey,OutputValue]" \
    --output table

if [ -z "$API_URL" ]; then
    API_URL=$(aws_cmd cloudformation describe-stacks \
        --stack-name "$STACK_NAME" \
        --region "$REGION" \
        --query "Stacks[0].Outputs[?OutputKey=='ApiGatewayUrl'].OutputValue" \
        --output text)
fi

FRONTEND_URL=$(aws_cmd cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query "Stacks[0].Outputs[?OutputKey=='FrontendUrl'].OutputValue" \
    --output text)

echo -e "\n${GREEN}🌐 Application URLs:${NC}"
echo -e "   API: ${API_URL}"
echo -e "   Frontend: ${FRONTEND_URL}"

echo -e "\n${GREEN}✨ Your application is now live!${NC}"

