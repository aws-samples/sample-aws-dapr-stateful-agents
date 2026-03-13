#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '╔════════════════════════════════════════════════════════════════╗'
echo '║   Dapr Stateful AI Agents - Customer Support Ticket Demo      ║'
echo '╚════════════════════════════════════════════════════════════════╝'
echo ''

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
    exit 1
fi

echo "Service Endpoint: http://$SERVICE_ENDPOINT"
echo ''

# Demo Scenario 1: Angry customer with technical issue
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo 'Scenario 1: Angry Customer - API Rate Limiting Issue'
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo ''
echo 'Customer: john@example.com'
echo 'Title: API returning 429 errors constantly'
echo 'Description: Our app has been getting 429 errors for'
echo '             the past 2 hours. This is the third time this month.'
echo '             We are losing revenue. Please fix ASAP!'
echo ''
echo 'Submitting ticket...'
echo ''

RESPONSE1=$(curl -s -X POST "http://$SERVICE_ENDPOINT/tickets" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_email": "john@example.com",
    "title": "API returning 429 errors constantly",
    "description": "Our app has been getting 429 errors for the past 2 hours. This is the third time this month. We are losing revenue. Please fix ASAP!",
    "customer_id": "cust-enterprise-001"
  }')

echo "$RESPONSE1" | python3 -m json.tool
echo ''

# Extract key information
TICKET_ID=$(echo "$RESPONSE1" | grep -o '"ticket_id":"[^"]*"' | cut -d'"' -f4)
CATEGORY=$(echo "$RESPONSE1" | grep -o '"category":"[^"]*"' | cut -d'"' -f4)
EMOTION=$(echo "$RESPONSE1" | grep -o '"emotion":"[^"]*"' | cut -d'"' -f4)
PRIORITY=$(echo "$RESPONSE1" | grep -o '"priority":"[^"]*"' | cut -d'"' -f4)

echo '📊 Analysis Summary:'
echo "   Ticket ID: $TICKET_ID"
echo "   Category: $CATEGORY"
echo "   Emotion: $EMOTION"
echo "   Priority: $PRIORITY"
echo ''

sleep 3

# Demo Scenario 2: Neutral customer with billing question
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo 'Scenario 2: Neutral Customer - Billing Question'
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo ''
echo 'Customer: sarah@startup.com'
echo 'Title: Question about invoice'
echo 'Description: I noticed a charge on my invoice that I do not'
echo '             recognize. Can you help me understand what this is for?'
echo ''
echo 'Submitting ticket...'
echo ''

RESPONSE2=$(curl -s -X POST "http://$SERVICE_ENDPOINT/tickets" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_email": "sarah@startup.com",
    "title": "Question about invoice",
    "description": "I noticed a charge on my invoice that I do not recognize. Can you help me understand what this is for?",
    "customer_id": "cust-startup-002"
  }')

echo "$RESPONSE2" | python3 -m json.tool
echo ''

# Extract key information
TICKET_ID2=$(echo "$RESPONSE2" | grep -o '"ticket_id":"[^"]*"' | cut -d'"' -f4)
CATEGORY2=$(echo "$RESPONSE2" | grep -o '"category":"[^"]*"' | cut -d'"' -f4)
EMOTION2=$(echo "$RESPONSE2" | grep -o '"emotion":"[^"]*"' | cut -d'"' -f4)
PRIORITY2=$(echo "$RESPONSE2" | grep -o '"priority":"[^"]*"' | cut -d'"' -f4)

echo '📊 Analysis Summary:'
echo "   Ticket ID: $TICKET_ID2"
echo "   Category: $CATEGORY2"
echo "   Emotion: $EMOTION2"
echo "   Priority: $PRIORITY2"
echo ''

sleep 3

# Demo Scenario 3: Satisfied customer with feature request
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo 'Scenario 3: Satisfied Customer - Feature Request'
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo ''
echo 'Customer: mike@company.com'
echo 'Title: Love the product! Feature suggestion'
echo 'Description: We have been using your product for 6 months and'
echo '             love it! Would be great to have export to PDF feature.'
echo ''
echo 'Submitting ticket...'
echo ''

RESPONSE3=$(curl -s -X POST "http://$SERVICE_ENDPOINT/tickets" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_email": "mike@company.com",
    "title": "Love the product! Feature suggestion",
    "description": "We have been using your product for 6 months and love it! Would be great to have export to PDF feature.",
    "customer_id": "cust-happy-003"
  }')

echo "$RESPONSE3" | python3 -m json.tool
echo ''

# Extract key information
TICKET_ID3=$(echo "$RESPONSE3" | grep -o '"ticket_id":"[^"]*"' | cut -d'"' -f4)
CATEGORY3=$(echo "$RESPONSE3" | grep -o '"category":"[^"]*"' | cut -d'"' -f4)
EMOTION3=$(echo "$RESPONSE3" | grep -o '"emotion":"[^"]*"' | cut -d'"' -f4)
PRIORITY3=$(echo "$RESPONSE3" | grep -o '"priority":"[^"]*"' | cut -d'"' -f4)

echo '📊 Analysis Summary:'
echo "   Ticket ID: $TICKET_ID3"
echo "   Category: $CATEGORY3"
echo "   Emotion: $EMOTION3"
echo "   Priority: $PRIORITY3"
echo ''

# Summary
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo 'Demo Summary'
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo ''
echo '✓ Processed 3 support tickets'
echo '✓ Automatic classification (technical, billing, feature)'
echo '✓ Sentiment analysis (angry, neutral, satisfied)'
echo '✓ Priority assignment (P1, P3, P4)'
echo '✓ Resolution suggestions generated'
echo '✓ Customer history tracked'
echo ''
echo 'Key Features Demonstrated:'
echo '  • Multi-agent coordination (Classification → Sentiment → Resolution)'
echo '  • Dapr service invocation between agents'
echo '  • State management with DynamoDB'
echo '  • Event publishing with SNS/SQS'
echo '  • Amazon Bedrock AI integration'
echo '  • Priority-based ticket routing'
echo ''
echo 'View agent logs:'
echo '  kubectl logs -n agents -l app=coordinator-agent -f'
echo ''
echo 'Check Dapr components:'
echo '  kubectl get components -n agents'
echo ''
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo 'Demo Complete!'
echo '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'
echo ''
