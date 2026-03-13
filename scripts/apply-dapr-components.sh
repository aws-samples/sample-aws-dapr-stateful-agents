#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Applying Dapr Components ==='

# Check prerequisites
if ! command -v kubectl &> /dev/null; then
    echo '✗ kubectl not found'
    exit 1
fi

# Verify agents namespace exists
if ! kubectl get namespace agents &> /dev/null; then
    echo '✗ agents namespace not found. Deploy EKS stack first.'
    exit 1
fi

# Apply Dapr components
echo 'Applying Dapr components...'
kubectl apply -f k8s/base/dapr-components/

# Verify components
echo ''
echo 'Verifying Dapr components...'
kubectl get components -n agents

echo ''
echo '✓ Dapr components applied successfully!'
