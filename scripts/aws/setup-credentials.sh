#!/bin/bash

# Script to help set up AWS credentials for deployment
# This script will prompt for AWS credentials and configure them
# Supports AWS profiles for multiple accounts

set -e

# Check if profile is provided as argument or environment variable
AWS_PROFILE="${1:-${AWS_PROFILE}}"

echo "🔐 AWS Credentials Setup"
echo "========================"
echo ""

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo "❌ AWS CLI is not installed."
    echo "Please install it first: https://aws.amazon.com/cli/"
    exit 1
fi

# List available profiles
if [ -f "$HOME/.aws/credentials" ] || [ -f "$HOME/.aws/config" ]; then
    echo "Available AWS profiles:"
    PROFILES=$(grep -E "^\[.*\]" "$HOME/.aws/credentials" 2>/dev/null | sed 's/\[\(.*\)\]/\1/' | grep -v "^default$" || echo "")
    if [ -n "$PROFILES" ]; then
        echo "$PROFILES" | while read -r profile; do
            echo "  - $profile"
        done
    fi
    echo ""
fi

# If profile is provided, use it
if [ -n "$AWS_PROFILE" ]; then
    echo "Using AWS profile: $AWS_PROFILE"
    export AWS_PROFILE="$AWS_PROFILE"

    # Verify the profile exists
    if ! aws configure list --profile "$AWS_PROFILE" &> /dev/null; then
        echo "❌ Profile '$AWS_PROFILE' not found in AWS credentials."
        echo "Available profiles:"
        if [ -f "$HOME/.aws/credentials" ]; then
            grep -E "^\[.*\]" "$HOME/.aws/credentials" | sed 's/\[\(.*\)\]/  - \1/'
        fi
        exit 1
    fi
else
    # Interactive mode - ask user to select or enter profile
    echo "This script will help you configure AWS credentials for deployment."
    echo ""
    echo "You can:"
    echo "  1. Use an existing AWS profile (recommended if you have multiple accounts)"
    echo "  2. Configure AWS CLI interactively"
    echo "  3. Use environment variables (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)"
    echo ""

    # Check if credentials are already configured
    if aws sts get-caller-identity &> /dev/null; then
        echo "✅ AWS credentials are already configured (default profile)!"
        echo ""
        aws sts get-caller-identity
        echo ""
        read -p "Do you want to use a different profile? (y/N): " use_profile
        if [[ ! $use_profile =~ ^[Yy]$ ]]; then
            echo "Using default credentials."
            echo ""
            echo "To use a specific profile, run:"
            echo "  ./scripts/aws/setup-credentials.sh <profile-name>"
            echo "  or"
            echo "  export AWS_PROFILE=<profile-name> && ./scripts/aws/deploy.sh"
            exit 0
        fi
    fi

    echo "Please choose an option:"
    echo "  1) Use an existing AWS profile"
    echo "  2) Configure AWS CLI interactively"
    echo "  3) Use environment variables"
    echo ""
    read -p "Enter choice [1-3]: " choice

    case $choice in
        1)
            echo ""
            if [ -f "$HOME/.aws/credentials" ]; then
                echo "Available profiles:"
                grep -E "^\[.*\]" "$HOME/.aws/credentials" | sed 's/\[\(.*\)\]/  - \1/' || echo "  (none found)"
                echo ""
            fi
            read -p "Enter profile name: " AWS_PROFILE
            export AWS_PROFILE="$AWS_PROFILE"

            # Verify the profile exists
            if ! aws configure list --profile "$AWS_PROFILE" &> /dev/null; then
                echo "❌ Profile '$AWS_PROFILE' not found."
                exit 1
            fi
            ;;
        2)
            echo ""
            read -p "Enter profile name (or press Enter for 'default'): " profile_name
            if [ -z "$profile_name" ]; then
                profile_name="default"
            fi
            echo "Running 'aws configure --profile $profile_name'..."
            aws configure --profile "$profile_name"
            export AWS_PROFILE="$profile_name"
            ;;
        3)
            if [ -z "$AWS_ACCESS_KEY_ID" ] || [ -z "$AWS_SECRET_ACCESS_KEY" ]; then
                echo "❌ Environment variables AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY are not set."
                exit 1
            fi
            echo "✅ Using environment variables for AWS credentials"
            ;;
        *)
            echo "❌ Invalid choice"
            exit 1
            ;;
    esac
fi

# Verify credentials
echo ""
echo "Verifying credentials..."
if [ -n "$AWS_PROFILE" ]; then
    if aws sts get-caller-identity --profile "$AWS_PROFILE" &> /dev/null; then
        echo "✅ AWS credentials are valid!"
        echo ""
        aws sts get-caller-identity --profile "$AWS_PROFILE"
        echo ""
        echo "Profile '$AWS_PROFILE' is ready to use."
        echo ""
        echo "To deploy using this profile, run:"
        echo "  export AWS_PROFILE=$AWS_PROFILE && ./scripts/aws/deploy.sh"
        echo "  or"
        echo "  ./scripts/aws/deploy.sh --profile $AWS_PROFILE"
    else
        echo "❌ Failed to verify AWS credentials for profile '$AWS_PROFILE'."
        exit 1
    fi
else
    if aws sts get-caller-identity &> /dev/null; then
        echo "✅ AWS credentials are valid!"
        echo ""
        aws sts get-caller-identity
        echo ""
        echo "You can now run ./scripts/aws/deploy.sh to deploy the application."
    else
        echo "❌ Failed to verify AWS credentials. Please check your configuration."
        exit 1
    fi
fi

