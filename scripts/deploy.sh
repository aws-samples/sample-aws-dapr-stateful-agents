#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Deploying Agent to EKS ==='

# Check prerequisites
if ! command -v kubectl &> /dev/null; then
    echo '✗ kubectl not found'
    exit 1
fi

# Build and push image
./scripts/build-and-push.sh

# Get AWS account and region
export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export AWS_REGION=${AWS_REGION:-us-east-1}
export IMAGE_TAG=${IMAGE_TAG:-v1.0.0}
export IMAGE_URI="$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/dapr-agent:$IMAGE_TAG"

echo ''
echo 'Updating deployment manifests...'

# Create temporary deployment files with image URI
sed "s|IMAGE_PLACEHOLDER:v1.0.0|$IMAGE_URI|g" k8s/base/deployment.yaml > /tmp/coordinator-deployment.yaml
sed "s|IMAGE_PLACEHOLDER:v1.0.0|$IMAGE_URI|g" k8s/base/classification-deployment.yaml > /tmp/classification-deployment.yaml
sed "s|IMAGE_PLACEHOLDER:v1.0.0|$IMAGE_URI|g" k8s/base/sentiment-deployment.yaml > /tmp/sentiment-deployment.yaml
sed "s|IMAGE_PLACEHOLDER:v1.0.0|$IMAGE_URI|g" k8s/base/resolution-deployment.yaml > /tmp/resolution-deployment.yaml

# Apply Kubernetes manifests
echo ''
echo 'Applying Kubernetes manifests...'
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/base/dapr-components/
kubectl apply -f /tmp/coordinator-deployment.yaml
kubectl apply -f /tmp/classification-deployment.yaml
kubectl apply -f /tmp/sentiment-deployment.yaml
kubectl apply -f /tmp/resolution-deployment.yaml
kubectl apply -f k8s/base/service.yaml

# Clean up temp files
rm /tmp/coordinator-deployment.yaml /tmp/classification-deployment.yaml /tmp/sentiment-deployment.yaml /tmp/resolution-deployment.yaml

# Wait for deployments to be ready
echo ''
echo 'Waiting for deployments to be ready...'
kubectl wait --for=condition=available --timeout=300s deployment/coordinator-agent -n agents
kubectl wait --for=condition=available --timeout=300s deployment/classification-agent -n agents
kubectl wait --for=condition=available --timeout=300s deployment/sentiment-agent -n agents
kubectl wait --for=condition=available --timeout=300s deployment/resolution-agent -n agents

# Get service endpoint
echo ''
echo 'Getting service endpoint...'
export SERVICE_ENDPOINT=$(kubectl get svc coordinator-agent-lb -n agents \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo 'pending')

echo ''
echo '✓ Deployment complete!'
echo ''
echo "Service endpoint: http://$SERVICE_ENDPOINT"
echo "Health check: curl http://$SERVICE_ENDPOINT/health"
echo ''
echo 'Note: LoadBalancer may take a few minutes to provision'
