#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Dapr Stateful AI Agents - Complete Setup ==='
echo ''

# Check prerequisites
echo 'Checking prerequisites...'
command -v aws >/dev/null 2>&1 || { echo '✗ AWS CLI not found'; exit 1; }
command -v docker >/dev/null 2>&1 || { echo '✗ Docker not found'; exit 1; }
command -v kubectl >/dev/null 2>&1 || { echo '✗ kubectl not found'; exit 1; }
command -v node >/dev/null 2>&1 || { echo '✗ Node.js not found (required for CDK)'; exit 1; }
echo '✓ All prerequisites found'
echo ''

# Step 1: Deploy infrastructure with CDK
echo '=== Step 1: Deploying Infrastructure with CDK ==='
cd cdk
source .venv/bin/activate
cdk deploy --all --require-approval never
deactivate
cd ..
echo '✓ Infrastructure deployed'
echo ''

# Step 2: Update kubeconfig
echo '=== Step 2: Updating kubeconfig ==='
export CLUSTER_NAME=$(aws cloudformation describe-stacks \
  --stack-name dapr-agents-eks \
  --query 'Stacks[0].Outputs[?OutputKey==`ClusterName`].OutputValue' \
  --output text)
aws eks update-kubeconfig --name $CLUSTER_NAME --region ${AWS_REGION:-us-east-1}
echo '✓ kubeconfig updated'
echo ''

# Step 3: Install Dapr CLI
echo '=== Step 3: Installing Dapr CLI ==='
./scripts/install-dapr-cli.sh
echo ''

# Step 4: Install Dapr on Kubernetes
echo '=== Step 4: Installing Dapr on Kubernetes ==='
./scripts/install-dapr.sh
echo ''

# Step 5: Apply Dapr components
echo '=== Step 5: Applying Dapr Components ==='
./scripts/apply-dapr-components.sh
echo ''

# Step 6: Build and deploy agent
echo '=== Step 6: Building and Deploying Agent ==='
./scripts/deploy.sh
echo ''

echo '=== Setup Complete! ==='
echo ''
echo 'Next steps:'
echo '1. Test the deployment: curl http://<SERVICE_ENDPOINT>/health'
echo '2. Run integration tests: ./scripts/test-integration.sh'
echo '3. View logs: kubectl logs -n agents -l app=coordinator-agent -f'
echo ''
