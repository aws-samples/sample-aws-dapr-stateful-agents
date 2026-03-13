#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
#
# DISCLAIMER: This script destroys AWS resources. Data loss may occur.
# You are responsible for ensuring backups exist before running this script.
set -e

echo '=========================================='
echo 'Dapr Stateful AI Agents - Complete Destruction'
echo '=========================================='
echo ''

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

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

# Warning message
echo -e "${RED}WARNING: This will permanently delete ALL resources including:${NC}"
echo ''
echo '  • Kubernetes Resources:'
echo '    - 4 Agent deployments (coordinator, classification, sentiment, resolution)'
echo '    - Services and network policies'
echo '    - Dapr components'
echo '    - agents namespace'
echo ''
echo '  • Dapr Control Plane:'
echo '    - Dapr operator, sidecar injector, placement, sentry'
echo '    - dapr-system namespace'
echo ''
echo '  • AWS Infrastructure (via CDK):'
echo '    - EKS cluster and node groups'
echo '    - DynamoDB tables (agent-state, customer-history)'
echo '    - SNS topics and SQS queues'
echo '    - ECR repository and Docker images'
echo '    - Cognito User Pool and App Client'
echo '    - API Gateway and WAF'
echo '    - VPC, subnets, security groups'
echo '    - IAM roles and policies'
echo '    - KMS keys'
echo '    - CloudWatch log groups'
echo ''
echo -e "${YELLOW}This action CANNOT be undone!${NC}"
echo -e "${YELLOW}All data will be permanently lost!${NC}"
echo ''
read -p "Type 'DELETE' to confirm destruction: " CONFIRM

if [ "$CONFIRM" != "DELETE" ]; then
    echo "Destruction cancelled"
    exit 0
fi

echo ''
print_warning "Starting destruction process..."
echo ''

# Set AWS region
export AWS_REGION=${AWS_REGION:-us-east-1}

# Step 1: Delete Kubernetes agent resources
echo '=== Step 1: Deleting Agent Deployments ==='
if kubectl get namespace agents &>/dev/null; then
    print_info "Deleting agent services..."
    kubectl delete -f k8s/base/service.yaml --ignore-not-found=true --timeout=60s
    
    print_info "Deleting agent deployments..."
    kubectl delete -f k8s/base/deployment.yaml --ignore-not-found=true --timeout=60s
    kubectl delete -f k8s/base/classification-deployment.yaml --ignore-not-found=true --timeout=60s
    kubectl delete -f k8s/base/sentiment-deployment.yaml --ignore-not-found=true --timeout=60s
    kubectl delete -f k8s/base/resolution-deployment.yaml --ignore-not-found=true --timeout=60s
    
    print_info "Deleting network policies..."
    kubectl delete -f k8s/base/network-policy.yaml --ignore-not-found=true --timeout=60s
    
    print_info "Deleting Dapr components..."
    kubectl delete -f k8s/base/dapr-components/ --ignore-not-found=true --timeout=60s
    
    print_info "Deleting agents namespace..."
    kubectl delete -f k8s/base/namespace.yaml --ignore-not-found=true --timeout=60s
    
    print_success "Agent resources deleted"
else
    print_info "No agents namespace found, skipping"
fi
echo ''

# Step 2: Uninstall Dapr
echo '=== Step 2: Uninstalling Dapr ==='
if command -v dapr &>/dev/null; then
    if kubectl get namespace dapr-system &>/dev/null; then
        print_info "Uninstalling Dapr control plane..."
        dapr uninstall -k --all || print_warning "Dapr uninstall had warnings"
        print_success "Dapr uninstalled"
    else
        print_info "Dapr not installed, skipping"
    fi
else
    print_warning "Dapr CLI not found, skipping Dapr uninstall"
    
    # Manual cleanup if dapr CLI not available
    if kubectl get namespace dapr-system &>/dev/null; then
        print_info "Manually deleting dapr-system namespace..."
        kubectl delete namespace dapr-system --timeout=120s || print_warning "Failed to delete dapr-system namespace"
    fi
fi
echo ''

# Step 3: Delete ECR repository
echo '=== Step 3: Deleting ECR Repository ==='
if aws ecr describe-repositories --repository-names dapr-agent --region $AWS_REGION &>/dev/null; then
    print_info "Deleting ECR repository and all images..."
    aws ecr delete-repository --repository-name dapr-agent --region $AWS_REGION --force
    print_success "ECR repository deleted"
else
    print_info "ECR repository not found, skipping"
fi
echo ''

# Step 4: Destroy CDK stacks
echo '=== Step 4: Destroying CDK Infrastructure ==='
print_info "This will take 10-15 minutes (EKS cluster deletion)..."
cd cdk

# Check if virtual environment exists
if [ -d ".venv" ]; then
    source .venv/bin/activate
    
    # List stacks to be destroyed
    print_info "CDK stacks to be destroyed:"
    cdk list || print_warning "Could not list CDK stacks"
    
    # Destroy stacks in correct order (respecting dependencies)
    print_info "Destroying stacks in dependency order..."
    
    # First destroy EKS (depends on everything)
    print_info "Destroying EKS stack (this takes 10-15 minutes)..."
    cdk destroy dapr-agents-eks --force || print_warning "EKS stack deletion had issues"
    
    # Then destroy dependent stacks
    print_info "Destroying remaining stacks..."
    cdk destroy dapr-agents-dynamodb --force || print_warning "DynamoDB stack deletion had issues"
    cdk destroy dapr-agents-sns-sqs --force || print_warning "SNS/SQS stack deletion had issues"
    cdk destroy dapr-agents-cognito --force || print_warning "Cognito stack deletion had issues"
    cdk destroy dapr-agents-apigw --force || print_warning "API Gateway stack deletion had issues"
    cdk destroy dapr-agents-waf --force || print_warning "WAF stack deletion had issues"
    cdk destroy dapr-agents-iam --force || print_warning "IAM stack deletion had issues"
    cdk destroy dapr-agents-kms --force || print_warning "KMS stack deletion had issues"
    
    deactivate
    print_success "CDK stacks destroyed"
else
    print_error "CDK virtual environment not found"
    print_warning "You may need to manually delete CloudFormation stacks:"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-eks"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-dynamodb"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-sns-sqs"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-cognito"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-apigw"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-waf"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-iam"
    print_info "  aws cloudformation delete-stack --stack-name dapr-agents-kms"
fi

cd ..
echo ''

# Step 5: Clean up local files
echo '=== Step 5: Cleaning Up Local Files ==='
print_info "Removing build artifacts..."

# CDK artifacts
if [ -d "cdk/cdk.out" ]; then
    rm -rf cdk/cdk.out
    print_success "CDK output cleaned"
fi

# Python cache
find agent -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find agent -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
if [ -f "agent/.coverage" ]; then
    rm -f agent/.coverage
fi
print_success "Python cache cleaned"

# Temporary files
find . -type f -name "*.pyc" -delete 2>/dev/null || true
find . -type f -name "*.pyo" -delete 2>/dev/null || true
find . -type f -name ".DS_Store" -delete 2>/dev/null || true
print_success "Temporary files cleaned"

echo ''

# Step 6: Verify cleanup
echo '=== Step 6: Verifying Cleanup ==='
CLEANUP_ISSUES=0

# Check for remaining CloudFormation stacks
print_info "Checking for remaining CloudFormation stacks..."
REMAINING_STACKS=$(aws cloudformation list-stacks \
  --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE \
  --query "StackSummaries[?contains(StackName, 'dapr-agents-')].StackName" \
  --output text 2>/dev/null || echo "")

if [ -n "$REMAINING_STACKS" ]; then
    print_warning "Some CloudFormation stacks still exist:"
    echo "$REMAINING_STACKS"
    print_info "They may still be deleting. Check status with:"
    print_info "  aws cloudformation list-stacks --stack-status-filter DELETE_IN_PROGRESS"
    CLEANUP_ISSUES=1
else
    print_success "No CloudFormation stacks remaining"
fi

# Check for remaining Kubernetes resources
if kubectl get namespace agents &>/dev/null; then
    print_warning "agents namespace still exists (may be terminating)"
    CLEANUP_ISSUES=1
else
    print_success "agents namespace removed"
fi

if kubectl get namespace dapr-system &>/dev/null; then
    print_warning "dapr-system namespace still exists (may be terminating)"
    CLEANUP_ISSUES=1
else
    print_success "dapr-system namespace removed"
fi

echo ''

# Final summary
echo '=========================================='
if [ $CLEANUP_ISSUES -eq 0 ]; then
    echo -e "${GREEN}✓ DESTRUCTION COMPLETE!${NC}"
else
    echo -e "${YELLOW}⚠ DESTRUCTION MOSTLY COMPLETE${NC}"
fi
echo '=========================================='
echo ''

if [ $CLEANUP_ISSUES -eq 0 ]; then
    print_success "All resources have been deleted"
    echo ''
    echo 'Your AWS account has been cleaned up.'
    echo 'No further charges will be incurred.'
else
    print_warning "Some resources may still be deleting"
    echo ''
    echo 'Verification Commands:'
    echo '  • Check CloudFormation stacks:'
    echo '    aws cloudformation list-stacks --stack-status-filter DELETE_IN_PROGRESS'
    echo ''
    echo '  • Check Kubernetes namespaces:'
    echo '    kubectl get namespaces'
    echo ''
    echo '  • Check for remaining resources:'
    echo '    aws resourcegroupstaggingapi get-resources --tag-filters Key=Project,Values=dapr-agents'
    echo ''
fi

echo 'To redeploy the system, run:'
echo '  ./scripts/deploy-all.sh'
echo ''
echo '=========================================='
