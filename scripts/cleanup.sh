#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Dapr Stateful AI Agents - Cleanup ==='
echo ''
echo 'WARNING: This will delete all resources including:'
echo '  - Kubernetes deployments and services'
echo '  - Dapr control plane'
echo '  - EKS cluster'
echo '  - DynamoDB tables'
echo '  - SNS topics and SQS queues'
echo '  - ECR repositories'
echo ''
read -p 'Are you sure you want to continue? (yes/no): ' CONFIRM

if [ "$CONFIRM" != 'yes' ]; then
    echo 'Cleanup cancelled'
    exit 0
fi

echo ''
echo 'Starting cleanup...'
echo ''

# Step 1: Delete Kubernetes resources
echo '=== Step 1: Deleting Kubernetes Resources ==='
if kubectl get namespace agents &>/dev/null; then
    kubectl delete -f k8s/base/service.yaml --ignore-not-found=true
    kubectl delete -f k8s/base/deployment.yaml --ignore-not-found=true
    kubectl delete -f k8s/base/dapr-components/ --ignore-not-found=true
    kubectl delete -f k8s/base/namespace.yaml --ignore-not-found=true
    echo '✓ Kubernetes resources deleted'
else
    echo '✓ No Kubernetes resources found'
fi
echo ''

# Step 2: Uninstall Dapr
echo '=== Step 2: Uninstalling Dapr ==='
if command -v dapr &>/dev/null; then
    dapr uninstall -k || echo '✓ Dapr already uninstalled'
else
    echo '✓ Dapr CLI not found, skipping'
fi
echo ''

# Step 3: Delete ECR repository
echo '=== Step 3: Deleting ECR Repository ==='
export AWS_REGION=${AWS_REGION:-us-east-1}
if aws ecr describe-repositories --repository-names coordinator-agent --region $AWS_REGION &>/dev/null; then
    aws ecr delete-repository --repository-name coordinator-agent --region $AWS_REGION --force
    echo '✓ ECR repository deleted'
else
    echo '✓ ECR repository not found'
fi
echo ''

# Step 4: Destroy CDK stacks
echo '=== Step 4: Destroying CDK Stacks ==='
cd cdk
source .venv/bin/activate
cdk destroy --all --force
deactivate
cd ..
echo '✓ CDK stacks destroyed'
echo ''

# Step 5: Clean up local files
echo '=== Step 5: Cleaning Up Local Files ==='
rm -rf cdk/cdk.out
rm -rf agent/.pytest_cache
rm -rf agent/src/__pycache__
rm -rf agent/tests/__pycache__
echo '✓ Local files cleaned'
echo ''

echo '=== Cleanup Complete! ==='
echo ''
echo 'All resources have been deleted.'
echo ''
