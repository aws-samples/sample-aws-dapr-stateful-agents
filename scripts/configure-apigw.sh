#!/bin/bash
set -e

echo '=== Configuring API Gateway Backend ==='

export AWS_REGION=${AWS_REGION:-us-east-1}

# Get NLB endpoint
NLB_DNS=$(kubectl get svc coordinator-agent-lb -n agents \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo '')

if [ -z "$NLB_DNS" ]; then
    echo '✗ NLB not ready. Deploy the agent first.'
    exit 1
fi

echo "NLB endpoint: $NLB_DNS"

# Get API Gateway ID and Integration ID from CDK outputs
API_ID=$(aws cloudformation describe-stacks --stack-name dapr-agents-apigw \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiId`].OutputValue' --output text 2>/dev/null)
INTEGRATION_ID=$(aws cloudformation describe-stacks --stack-name dapr-agents-apigw \
  --query 'Stacks[0].Outputs[?OutputKey==`IntegrationId`].OutputValue' --output text 2>/dev/null)

if [ -z "$API_ID" ] || [ -z "$INTEGRATION_ID" ]; then
    echo '✗ API Gateway stack not found. Deploy CDK stacks first.'
    exit 1
fi

echo "API ID: $API_ID"
echo "Integration ID: $INTEGRATION_ID"

# Update integration URI to point to NLB
echo ''
echo 'Updating API Gateway integration to NLB backend...'
aws apigatewayv2 update-integration \
  --api-id "$API_ID" \
  --integration-id "$INTEGRATION_ID" \
  --integration-uri "http://$NLB_DNS/{proxy}" \
  --region "$AWS_REGION" > /dev/null

# Get API URL
API_URL=$(aws cloudformation describe-stacks --stack-name dapr-agents-apigw \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiUrl`].OutputValue' --output text)

echo ''
echo '✓ API Gateway configured!'
echo ''
echo "API URL: $API_URL"
echo "Health:  curl $API_URL/health"
echo ''
echo 'Note: Authenticated endpoints require a Cognito JWT token.'
echo 'Get a token: see README.md for client_credentials flow.'
