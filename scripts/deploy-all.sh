#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
#
# DISCLAIMER: This script creates AWS resources that will incur charges.
# You are responsible for all AWS costs associated with running this sample.
# Review the resources being created before proceeding.
set -e

echo '=========================================='
echo 'Dapr Stateful AI Agents - Complete Deployment'
echo '=========================================='
echo ''

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_info() {
    echo "ℹ $1"
}

# Function to check command exists
check_command() {
    if command -v $1 &> /dev/null; then
        print_success "$1 found"
        return 0
    else
        print_error "$1 not found"
        return 1
    fi
}

# Step 0: Check all prerequisites
echo '=== Step 0: Checking Prerequisites ==='
echo ''

MISSING_PREREQS=0

# Check AWS CLI
if check_command aws; then
    AWS_VERSION=$(aws --version 2>&1 | cut -d' ' -f1)
    print_info "Version: $AWS_VERSION"
else
    print_error "Install AWS CLI: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
    MISSING_PREREQS=1
fi

# Check AWS credentials
if aws sts get-caller-identity &> /dev/null; then
    print_success "AWS credentials configured"
    export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
    print_info "Account ID: $AWS_ACCOUNT_ID"
else
    print_error "AWS credentials not configured. Run: aws configure"
    MISSING_PREREQS=1
fi

# Docker not required - CodeBuild handles image building
print_info "Docker not required (CodeBuild handles image building)"

# Check kubectl
if check_command kubectl; then
    KUBECTL_VERSION=$(kubectl version --client --short 2>&1 | head -n1)
    print_info "Version: $KUBECTL_VERSION"
else
    print_error "Install kubectl: https://kubernetes.io/docs/tasks/tools/"
    MISSING_PREREQS=1
fi

# Check Node.js (for CDK)
if check_command node; then
    NODE_VERSION=$(node --version)
    print_info "Version: $NODE_VERSION"
else
    print_error "Install Node.js: https://nodejs.org/"
    MISSING_PREREQS=1
fi

# Check npm (for CDK)
if check_command npm; then
    NPM_VERSION=$(npm --version)
    print_info "Version: $NPM_VERSION"
else
    print_error "Install npm (comes with Node.js)"
    MISSING_PREREQS=1
fi

# Check Python 3
if check_command python3; then
    PYTHON_VERSION=$(python3 --version)
    print_info "Version: $PYTHON_VERSION"
else
    print_error "Install Python 3: https://www.python.org/downloads/"
    MISSING_PREREQS=1
fi

# Check pip
if check_command pip3; then
    print_success "pip3 found"
else
    print_error "Install pip3: python3 -m ensurepip"
    MISSING_PREREQS=1
fi

echo ''

if [ $MISSING_PREREQS -eq 1 ]; then
    print_error "Missing prerequisites. Please install the required tools and try again."
    exit 1
fi

print_success "All prerequisites satisfied!"
echo ''

# Set AWS region
export AWS_REGION=${AWS_REGION:-us-east-1}
print_info "Using AWS Region: $AWS_REGION"
echo ''

# Confirmation prompt
echo '=========================================='
echo 'This script will deploy the following:'
echo '  • CDK Infrastructure (EKS, DynamoDB, SNS/SQS, ECR, Cognito, API Gateway, WAF)'
echo '  • Dapr Control Plane on EKS'
echo '  • 4 Agent Services (Coordinator, Classification, Sentiment, Resolution)'
echo ''
echo "Estimated deployment time: 20-30 minutes"
echo "Estimated AWS cost: ~\$0.50-1.00 per hour (see README for details)"
echo '=========================================='
echo ''
read -p "Do you want to proceed? (yes/no): " CONFIRM

if [ "$CONFIRM" != "yes" ]; then
    echo "Deployment cancelled"
    exit 0
fi

echo ''
echo 'Starting deployment...'
echo ''

# Step 1: Setup CDK environment
echo '=== Step 1: Setting up CDK Environment ==='
cd cdk

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    print_info "Creating Python virtual environment..."
    python3 -m venv .venv
    print_success "Virtual environment created"
fi

# Activate virtual environment
source .venv/bin/activate

# Install CDK dependencies
print_info "Installing CDK dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt
print_success "CDK dependencies installed"

# Install AWS CDK CLI if not present
if ! command -v cdk &> /dev/null; then
    print_info "Installing AWS CDK CLI..."
    npm install -g aws-cdk
    print_success "AWS CDK CLI installed"
fi

# Bootstrap CDK (if not already done)
print_info "Bootstrapping CDK..."
cdk bootstrap aws://$AWS_ACCOUNT_ID/$AWS_REGION || print_warning "CDK already bootstrapped"

deactivate
cd ..
print_success "CDK environment ready"
echo ''

# Step 2: Deploy infrastructure with CDK
echo '=== Step 2: Deploying Infrastructure with CDK ==='
print_info "This will take 15-20 minutes (EKS cluster creation)..."
cd cdk
source .venv/bin/activate
cdk deploy --all --require-approval never
deactivate
cd ..
print_success "Infrastructure deployed"
echo ''

# Step 3: Update kubeconfig
echo '=== Step 3: Configuring kubectl ==='
export CLUSTER_NAME=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-eks \
  --query 'Stacks[0].Outputs[?OutputKey==`ClusterName`].OutputValue' \
  --output text)

if [ -z "$CLUSTER_NAME" ]; then
    print_error "Failed to get EKS cluster name"
    exit 1
fi

print_info "Cluster name: $CLUSTER_NAME"
aws eks update-kubeconfig --name $CLUSTER_NAME --region $AWS_REGION
print_success "kubectl configured"
echo ''

# Step 4: Install Dapr CLI
echo '=== Step 4: Installing Dapr CLI ==='
if command -v dapr &> /dev/null; then
    print_warning "Dapr CLI already installed"
else
    ./scripts/install-dapr-cli.sh
    print_success "Dapr CLI installed"
fi
echo ''

# Step 5: Install Dapr on Kubernetes
echo '=== Step 5: Installing Dapr on Kubernetes ==='
print_info "Installing Dapr control plane..."
./scripts/install-dapr.sh
print_success "Dapr installed on Kubernetes"
echo ''

# Step 6: Apply Dapr components
echo '=== Step 6: Applying Dapr Components ==='
print_info "Configuring state store and pub/sub..."
./scripts/apply-dapr-components.sh
print_success "Dapr components configured"
echo ''

# Step 7: Build and deploy agents
echo '=== Step 7: Building and Deploying Agents ==='
print_info "Building Docker image and deploying to EKS..."
print_info "This will take 5-10 minutes..."
./scripts/deploy.sh
print_success "Agents deployed"
echo ''

# Step 8: Wait for LoadBalancer
echo '=== Step 8: Waiting for LoadBalancer ==='
print_info "Waiting for LoadBalancer to provision (this may take 2-3 minutes)..."
for i in {1..60}; do
    SERVICE_ENDPOINT=$(kubectl get svc coordinator-agent-lb -n agents \
      -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo '')
    
    if [ -n "$SERVICE_ENDPOINT" ] && [ "$SERVICE_ENDPOINT" != "pending" ]; then
        print_success "LoadBalancer ready"
        break
    fi
    
    if [ $i -eq 60 ]; then
        print_error "LoadBalancer not ready after 5 minutes"
        print_warning "Check status: kubectl get svc coordinator-agent-lb -n agents"
        exit 1
    fi
    
    sleep 5
done
echo ''

# Step 9: Verify deployment
echo '=== Step 9: Verifying Deployment ==='
print_info "Testing health endpoint..."
sleep 10  # Give the service a moment to be fully ready

if curl -s -f "http://$SERVICE_ENDPOINT/health" > /dev/null; then
    print_success "Health check passed"
else
    print_warning "Health check failed - service may still be starting"
fi
echo ''

# Get API Gateway endpoint
export API_ENDPOINT=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-apigw \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' \
  --output text 2>/dev/null || echo '')

# Get Cognito details
export USER_POOL_ID=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-cognito \
  --query 'Stacks[0].Outputs[?OutputKey==`UserPoolId`].OutputValue' \
  --output text 2>/dev/null || echo '')

export CLIENT_ID=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-cognito \
  --query 'Stacks[0].Outputs[?OutputKey==`ClientId`].OutputValue' \
  --output text 2>/dev/null || echo '')

# Success summary
echo '=========================================='
echo '✓ DEPLOYMENT COMPLETE!'
echo '=========================================='
echo ''
echo 'Service Endpoints:'
echo "  • Direct (NLB):     http://$SERVICE_ENDPOINT"
if [ -n "$API_ENDPOINT" ]; then
    echo "  • API Gateway:      $API_ENDPOINT"
fi
echo ''
echo 'Authentication (Cognito):'
if [ -n "$USER_POOL_ID" ]; then
    echo "  • User Pool ID:     $USER_POOL_ID"
fi
if [ -n "$CLIENT_ID" ]; then
    echo "  • Client ID:        $CLIENT_ID"
fi
echo ''
echo 'Quick Test:'
echo "  curl http://$SERVICE_ENDPOINT/health"
echo ''
echo 'Next Steps:'
echo '  1. Run integration tests:'
echo '     ./scripts/test-system.sh'
echo ''
echo '  2. View agent logs:'
echo '     kubectl logs -n agents -l app=coordinator-agent -f'
echo ''
echo '  3. When done, destroy all resources:'
echo '     ./scripts/destroy-all.sh'
echo ''
echo '=========================================='
