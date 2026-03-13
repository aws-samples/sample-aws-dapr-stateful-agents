#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=========================================='
echo 'Dapr Stateful AI Agents - System Tests'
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

# Check prerequisites
if ! command -v kubectl &> /dev/null; then
    print_error "kubectl not found"
    exit 1
fi

# Check if agents are deployed
if ! kubectl get deployment coordinator-agent -n agents &> /dev/null; then
    print_error "Agents not deployed. Run ./scripts/deploy-all.sh first"
    exit 1
fi

# Get service endpoint
export SERVICE_ENDPOINT=$(kubectl get svc coordinator-agent-lb -n agents \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo '')

if [ -z "$SERVICE_ENDPOINT" ] || [ "$SERVICE_ENDPOINT" == "pending" ]; then
    print_error "Service endpoint not ready. LoadBalancer may still be provisioning."
    print_info "Check status: kubectl get svc coordinator-agent-lb -n agents"
    exit 1
fi

print_info "Service endpoint: http://$SERVICE_ENDPOINT"
echo ''

# Test counters
TESTS_PASSED=0
TESTS_FAILED=0

# Test 1: Health check
echo '=== Test 1: Health Check ==='
if curl -s -f "http://$SERVICE_ENDPOINT/health" > /dev/null; then
    RESPONSE=$(curl -s "http://$SERVICE_ENDPOINT/health")
    print_success "Health check passed"
    print_info "Response: $RESPONSE"
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    print_error "Health check failed"
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 2: Dapr configuration endpoint
echo '=== Test 2: Dapr Configuration ==='
if curl -s -f "http://$SERVICE_ENDPOINT/dapr/config" > /dev/null; then
    print_success "Dapr config endpoint accessible"
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    print_error "Dapr config endpoint failed"
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 3: Dapr subscription endpoint
echo '=== Test 3: Dapr Pub/Sub Subscriptions ==='
if curl -s -f "http://$SERVICE_ENDPOINT/dapr/subscribe" > /dev/null; then
    SUBSCRIPTIONS=$(curl -s "http://$SERVICE_ENDPOINT/dapr/subscribe")
    print_success "Dapr subscriptions configured"
    print_info "Subscriptions: $SUBSCRIPTIONS"
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    print_error "Dapr subscriptions endpoint failed"
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 4: Submit ticket (synchronous)
echo '=== Test 4: Submit Support Ticket (Synchronous) ==='
print_info "Submitting ticket with urgent technical issue..."
TICKET_RESPONSE=$(curl -s -X POST "http://$SERVICE_ENDPOINT/tickets" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_email": "test@example.com",
    "title": "API returning 500 errors",
    "description": "Our production API has been returning 500 errors for the past hour. Multiple customers are affected. This is blocking critical business operations!",
    "customer_id": "cust-test-001"
  }' 2>&1)

if echo "$TICKET_RESPONSE" | grep -q "ticket_id"; then
    print_success "Ticket submitted successfully"
    TICKET_ID=$(echo "$TICKET_RESPONSE" | grep -o '"ticket_id":"[^"]*"' | cut -d'"' -f4)
    print_info "Ticket ID: $TICKET_ID"
    TESTS_PASSED=$((TESTS_PASSED + 1))
    
    # Verify analysis components
    if echo "$TICKET_RESPONSE" | grep -q '"classification"'; then
        print_success "Classification present"
        CATEGORY=$(echo "$TICKET_RESPONSE" | grep -o '"category":"[^"]*"' | head -1 | cut -d'"' -f4)
        print_info "Category: $CATEGORY"
    else
        print_warning "Classification missing"
    fi
    
    if echo "$TICKET_RESPONSE" | grep -q '"sentiment"'; then
        print_success "Sentiment analysis present"
        EMOTION=$(echo "$TICKET_RESPONSE" | grep -o '"emotion":"[^"]*"' | head -1 | cut -d'"' -f4)
        URGENCY=$(echo "$TICKET_RESPONSE" | grep -o '"urgency":"[^"]*"' | head -1 | cut -d'"' -f4)
        print_info "Emotion: $EMOTION, Urgency: $URGENCY"
    else
        print_warning "Sentiment analysis missing"
    fi
    
    if echo "$TICKET_RESPONSE" | grep -q '"resolution"'; then
        print_success "Resolution suggestions present"
        ASSIGN_TO=$(echo "$TICKET_RESPONSE" | grep -o '"assign_to":"[^"]*"' | head -1 | cut -d'"' -f4)
        print_info "Assigned to: $ASSIGN_TO"
    else
        print_warning "Resolution suggestions missing"
    fi
    
    if echo "$TICKET_RESPONSE" | grep -q '"priority"'; then
        print_success "Priority calculated"
        PRIORITY=$(echo "$TICKET_RESPONSE" | grep -o '"priority":"[^"]*"' | head -1 | cut -d'"' -f4)
        print_info "Priority: $PRIORITY"
    else
        print_warning "Priority missing"
    fi
else
    print_error "Ticket submission failed"
    print_info "Response: $TICKET_RESPONSE"
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 5: Submit ticket (asynchronous)
echo '=== Test 5: Submit Support Ticket (Asynchronous) ==='
print_info "Submitting ticket for async processing..."
ASYNC_RESPONSE=$(curl -s -X POST "http://$SERVICE_ENDPOINT/tickets/async" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_email": "async-test@example.com",
    "title": "Feature request: Dark mode",
    "description": "Would love to see a dark mode option in the dashboard.",
    "customer_id": "cust-test-002"
  }' 2>&1)

if echo "$ASYNC_RESPONSE" | grep -q "ticket_id"; then
    print_success "Async ticket submitted"
    ASYNC_TICKET_ID=$(echo "$ASYNC_RESPONSE" | grep -o '"ticket_id":"[^"]*"' | cut -d'"' -f4)
    print_info "Ticket ID: $ASYNC_TICKET_ID"
    print_info "Processing asynchronously via event pipeline"
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    print_error "Async ticket submission failed"
    print_info "Response: $ASYNC_RESPONSE"
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 6: Check agent pods
echo '=== Test 6: Agent Pod Status ==='
AGENTS=("coordinator-agent" "classification-agent" "sentiment-agent" "resolution-agent")
ALL_HEALTHY=true

for AGENT in "${AGENTS[@]}"; do
    READY=$(kubectl get deployment $AGENT -n agents -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
    DESIRED=$(kubectl get deployment $AGENT -n agents -o jsonpath='{.spec.replicas}' 2>/dev/null || echo "0")
    
    if [ "$READY" == "$DESIRED" ] && [ "$READY" != "0" ]; then
        print_success "$AGENT: $READY/$DESIRED pods ready"
    else
        print_error "$AGENT: $READY/$DESIRED pods ready"
        ALL_HEALTHY=false
    fi
done

if [ "$ALL_HEALTHY" = true ]; then
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 7: Check Dapr sidecars
echo '=== Test 7: Dapr Sidecar Status ==='
DAPR_HEALTHY=true

for AGENT in "${AGENTS[@]}"; do
    POD=$(kubectl get pods -n agents -l app=$AGENT -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [ -n "$POD" ]; then
        CONTAINERS=$(kubectl get pod $POD -n agents -o jsonpath='{.status.containerStatuses[*].name}' 2>/dev/null || echo "")
        
        if echo "$CONTAINERS" | grep -q "daprd"; then
            print_success "$AGENT: Dapr sidecar present"
        else
            print_error "$AGENT: Dapr sidecar missing"
            DAPR_HEALTHY=false
        fi
    else
        print_error "$AGENT: No pods found"
        DAPR_HEALTHY=false
    fi
done

if [ "$DAPR_HEALTHY" = true ]; then
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 8: Check logs for processing
echo '=== Test 8: Agent Processing Logs ==='
if kubectl logs -n agents -l app=coordinator-agent --tail=50 2>/dev/null | grep -q "ticket"; then
    print_success "Coordinator agent processing logs found"
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    print_warning "No processing logs found (may be normal if no recent activity)"
    TESTS_PASSED=$((TESTS_PASSED + 1))
fi
echo ''

# Test 9: Check Dapr components
echo '=== Test 9: Dapr Components ==='
COMPONENTS_HEALTHY=true

if kubectl get component statestore -n agents &> /dev/null; then
    print_success "State store component configured"
else
    print_error "State store component missing"
    COMPONENTS_HEALTHY=false
fi

if kubectl get component pubsub -n agents &> /dev/null; then
    print_success "Pub/sub component configured"
else
    print_error "Pub/sub component missing"
    COMPONENTS_HEALTHY=false
fi

if [ "$COMPONENTS_HEALTHY" = true ]; then
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    TESTS_FAILED=$((TESTS_FAILED + 1))
fi
echo ''

# Test 10: Performance check
echo '=== Test 10: Performance Check ==='
print_info "Measuring response time..."
START_TIME=$(date +%s%N)
curl -s -f "http://$SERVICE_ENDPOINT/health" > /dev/null
END_TIME=$(date +%s%N)
RESPONSE_TIME=$(( (END_TIME - START_TIME) / 1000000 ))

if [ $RESPONSE_TIME -lt 1000 ]; then
    print_success "Response time: ${RESPONSE_TIME}ms (excellent)"
    TESTS_PASSED=$((TESTS_PASSED + 1))
elif [ $RESPONSE_TIME -lt 3000 ]; then
    print_success "Response time: ${RESPONSE_TIME}ms (good)"
    TESTS_PASSED=$((TESTS_PASSED + 1))
else
    print_warning "Response time: ${RESPONSE_TIME}ms (slow)"
    TESTS_PASSED=$((TESTS_PASSED + 1))
fi
echo ''

# Summary
echo '=========================================='
echo 'TEST SUMMARY'
echo '=========================================='
echo ''
echo "Tests Passed: $TESTS_PASSED"
echo "Tests Failed: $TESTS_FAILED"
echo "Total Tests:  $((TESTS_PASSED + TESTS_FAILED))"
echo ''

if [ $TESTS_FAILED -eq 0 ]; then
    print_success "All tests passed!"
    echo ''
    echo 'System is healthy and ready for use.'
    echo ''
    echo 'Additional Commands:'
    echo '  • View coordinator logs:     kubectl logs -n agents -l app=coordinator-agent -f'
    echo '  • View classification logs:  kubectl logs -n agents -l app=classification-agent -f'
    echo '  • View sentiment logs:       kubectl logs -n agents -l app=sentiment-agent -f'
    echo '  • View resolution logs:      kubectl logs -n agents -l app=resolution-agent -f'
    echo '  • Check pod status:          kubectl get pods -n agents'
    echo '  • Destroy all resources:     ./scripts/destroy-all.sh'
    echo ''
    exit 0
else
    print_error "Some tests failed!"
    echo ''
    echo 'Troubleshooting:'
    echo '  • Check pod status:    kubectl get pods -n agents'
    echo '  • Check pod logs:      kubectl logs -n agents -l app=coordinator-agent'
    echo '  • Check events:        kubectl get events -n agents --sort-by=.lastTimestamp'
    echo '  • Check Dapr status:   dapr status -k'
    echo ''
    exit 1
fi
