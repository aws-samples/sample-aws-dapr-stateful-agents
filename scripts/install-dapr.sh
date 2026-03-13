#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Installing Dapr on EKS ==='

# Check prerequisites
if ! command -v kubectl &> /dev/null; then
    echo '✗ kubectl not found. Please install kubectl first.'
    exit 1
fi

if ! command -v dapr &> /dev/null; then
    echo '✗ Dapr CLI not found. Run ./scripts/install-dapr-cli.sh first.'
    exit 1
fi

echo '✓ Prerequisites found'

# Get cluster name from CDK output
CLUSTER_NAME=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-eks \
  --query 'Stacks[0].Outputs[?OutputKey==`ClusterName`].OutputValue' \
  --output text 2>/dev/null || echo '')

if [ -z "$CLUSTER_NAME" ]; then
    echo '✗ EKS cluster not found. Deploy CDK stacks first.'
    exit 1
fi

echo "Cluster name: $CLUSTER_NAME"

# Get admin role ARN
ADMIN_ROLE_ARN=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-eks \
  --query 'Stacks[0].Outputs[?OutputKey==`DaprAgentsClusterConfigCommandE3B7EAC7`].OutputValue' \
  --output text 2>/dev/null | grep -o 'arn:aws:iam::[0-9]*:role/[^[:space:]]*' | head -1)

# Update kubeconfig
echo ''
echo 'Updating kubeconfig...'
if [ -n "$ADMIN_ROLE_ARN" ]; then
    echo "Using admin role: $ADMIN_ROLE_ARN"
    aws eks update-kubeconfig --name "$CLUSTER_NAME" --region "${AWS_REGION:-us-east-1}" --role-arn "$ADMIN_ROLE_ARN"
else
    aws eks update-kubeconfig --name "$CLUSTER_NAME" --region "${AWS_REGION:-us-east-1}"
fi

# Verify cluster access
echo ''
echo 'Verifying cluster access...'
kubectl get nodes

# Initialize Dapr on Kubernetes
echo ''
echo 'Initializing Dapr on Kubernetes...'
dapr init -k --enable-ha=true --enable-mtls=true --wait

# Verify Dapr installation
echo ''
echo 'Verifying Dapr installation...'
kubectl get pods -n dapr-system

# Wait for all Dapr pods to be ready
echo ''
echo 'Waiting for Dapr pods to be ready...'
kubectl wait --for=condition=ready pod --all -n dapr-system --timeout=300s

echo ''
echo '✓ Dapr installed successfully!'
echo ''
echo 'Dapr components:'
kubectl get pods -n dapr-system
