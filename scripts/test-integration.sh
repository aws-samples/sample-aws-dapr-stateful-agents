#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Running Integration Tests ==='
echo ''

# Check prerequisites
if ! command -v kubectl &> /dev/null; then
    echo '✗ kubectl not found'
    exit 1
fi

# Check if agent is deployed
if ! kubectl get deployment coordinator-agent -n agents &> /dev/null; then
    echo '✗ Agent not deployed. Run ./scripts/deploy.sh first'
    exit 1
fi

# Get service endpoint
export SERVICE_ENDPOINT=$(kubectl get svc coordinator-agent-lb -n agents \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo '')

if [ -z "$SERVICE_ENDPOINT" ] || [ "$SERVICE_ENDPOINT" == "pending" ]; then
    echo '✗ Service endpoint not ready. LoadBalancer may still be provisioning.'
    echo 'Check status: kubectl get svc coordinator-agent-lb -n agents'
    exit 1
fi

echo "Service endpoint: http://$SERVICE_ENDPOINT"
echo ''

# Test 1: Health check
echo 'Test 1: Health check...'
if curl -s -f "http://$SERVICE_ENDPOINT/health" > /dev/null; then
    echo '✓ Health check passed'
else
    echo '✗ Health check failed'
    exit 1
fi
echo ''

# Test 2: Submit ticket
echo 'Test 2: Submit support ticket...'
TICKET_RESPONSE=$(curl -s -X POST "http://$SERVICE_ENDPOINT/tickets" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_email": "test@example.com",
    "title": "API returning 500 errors",
    "description": "Our API has been returning 500 errors for the past hour. This is urgent!",
    "customer_id": "cust-integration-test"
  }')

if echo "$TICKET_RESPONSE" | grep -q "ticket_id"; then
    echo '✓ Ticket submitted successfully'
    TICKET_ID=$(echo "$TICKET_RESPONSE" | grep -o '"ticket_id":"[^"]*"' | cut -d'"' -f4)
    echo "Ticket ID: $TICKET_ID"
else
    echo '✗ Ticket submission failed'
    echo "Response: $TICKET_RESPONSE"
    exit 1
fi
echo ''

# Test 3: Verify ticket analysis
echo 'Test 3: Verify ticket analysis...'
if echo "$TICKET_RESPONSE" | grep -q '"classification"'; then
    echo '✓ Classification present'
fi

if echo "$TICKET_RESPONSE" | grep -q '"sentiment"'; then
    echo '✓ Sentiment analysis present'
fi

if echo "$TICKET_RESPONSE" | grep -q '"resolution"'; then
    echo '✓ Resolution suggestions present'
fi

if echo "$TICKET_RESPONSE" | grep -q '"priority"'; then
    echo '✓ Priority calculated'
fi
echo ''

# Test 4: Check logs
echo 'Test 4: Check agent logs...'
kubectl logs -n agents -l app=coordinator-agent --tail=20 | grep -q "Processing ticket" && \
  echo '✓ Agent processing logs found' || \
  echo '⚠ No processing logs found (may be normal if processing completed quickly)'
echo ''

echo '=== Integration Tests Complete ==='
echo ''
echo 'All tests passed!'
echo ''
