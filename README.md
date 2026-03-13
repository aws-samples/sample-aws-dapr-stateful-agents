# Dapr Stateful AI Agents on AWS

> ⚠️ **Important Disclaimer**
>
> **This is a reference implementation for demonstration purposes only.**
>
> This sample showcases Dapr capabilities on AWS EKS (service invocation, actors, pub/sub, state management, resiliency). Security components (AWS WAF, KMS, Amazon Cognito, encryption) are implemented at a baseline level for demonstration. **This sample is NOT production-security-ready.**
>
> For production deployments, you must conduct a thorough security review, implement Amazon Bedrock Guardrails for PII protection, enable encryption in transit (TLS/mTLS) for all communications, restrict IAM permissions to least privilege, and apply your organization's security standards.

A reference implementation of a Python-based stateful multi-agent AI system on Amazon EKS, orchestrated with Amazon Bedrock. Customer support ticket analysis is used as the example use case — the primary goal is to demonstrate how to build stateful multi-agent systems using Dapr and its features (pub/sub, service invocation, state management, actors, etc.).

## Overview

Dapr abstracts infrastructure complexity so agents focus purely on business logic — state persistence, service discovery, and resilient communication are all handled by Dapr. The AWS backend provides the managed services: EKS for orchestration, DynamoDB for state, SNS/SQS for messaging, and Amazon Bedrock for LLM inference.

This pattern is applicable to any multi-agent system requiring reliable state management, event-driven coordination, and inter-agent communication across pod restarts and failures.

## Key Features

- 4 specialized agents (Coordinator, Classification, Sentiment, Resolution) each in separate pods with Dapr sidecars
- Sequential agent processing via Dapr service invocation
- Stateful ticket tracking with DynamoDB via Dapr state management
- Event-driven coordination using Dapr pub/sub with SNS/SQS
- Customer history tracking with sentiment trends and churn risk analysis
- Priority-based ticket routing (P1-P4) with escalation logic
- Amazon Bedrock integration (configurable model via `BEDROCK_MODEL_ID` env var, defaults to Claude 3 Haiku)

## Architecture

![Architecture](docs/architecture.png)

> Note: Steps 6-8 are the sync path (Dapr service invocation). Steps 10-12 are the async path (Dapr pub/sub). Both paths end at step 9 (DynamoDB state persistence). Step 13 (Amazon Bedrock) applies to both paths.

### Event Flow

**Synchronous path** (`POST /tickets`) — Coordinator drives the sequence via Dapr service invocation:
```
Client → Coordinator → Classification Agent → Sentiment Agent → Resolution Agent → Coordinator → DynamoDB → Response
```

**Asynchronous path** (`POST /tickets/async`) — event-driven via Dapr pub/sub (SNS/SQS):
```
Client → Coordinator
             ↓ publishes ticket-submitted
         Classification Agent (Dapr sidecar polls SQS)
             ↓ publishes ticket-classified
         Sentiment Agent (Dapr sidecar polls SQS)
             ↓ publishes sentiment-analyzed
         Resolution Agent (Dapr sidecar polls SQS)
             ↓ publishes resolution-ready
         Coordinator (Dapr sidecar polls SQS) → DynamoDB
```

> All 4 pods pull the same image from ECR, read/write state to DynamoDB via their Dapr sidecar, and call Amazon Bedrock for AI inference.

### Pipeline Flow

> Two processing modes are supported:
> - **Synchronous** (`POST /tickets`): Coordinator calls each agent sequentially via Dapr service invocation and returns the complete result in one response (~6-8s).
> - **Asynchronous** (`POST /tickets/async`): Ticket is submitted as a `ticket-submitted` event. Each agent subscribes to the previous agent's completion event via SNS/SQS, forming an event-driven pipeline. Use `GET /tickets/{id}` to poll for results.

**Step 1: Authentication**
- Client authenticates with Amazon Cognito using OAuth 2.0 `client_credentials` flow
- Cognito returns a JWT access token (valid 1 hour) with scope `agents/tickets`

**Step 2: AWS WAF**
- Request passes through AWS WAF — rate limiting (1000 req/IP) and AWS managed rules (SQLi, XSS, common threats)

**Step 3: Amazon API Gateway**
- Amazon API Gateway validates the JWT via Amazon Cognito authorizer
- Verifies token signature, expiration, audience, and issuer
- Invalid/missing token returns 401 Unauthorized

**Step 4: Network Load Balancer**
- Valid requests routed to the Coordinator Agent pod via NLB

**Step 5: Coordinator Agent**
- Generates unique ticket ID (e.g. `ticket-1234567890`)
- Loads customer history from DynamoDB via Dapr State API
- Initiates sequential agent processing via Dapr service invocation

**Step 6: Classification Agent (~2s)**
- Coordinator invokes Classification Agent via `dapr.invoke_method()`
- Agent calls Amazon Bedrock to categorize the ticket
- Categories: `billing`, `technical`, `feature_request`, `bug`
- Returns category, subcategory, and confidence score
- Publishes `ticket-classified` event via Dapr pub/sub (backed by AWS SNS/SQS — Dapr's `snssqs` component creates an SNS topic and SQS queue automatically)
- Sentiment Agent subscribes to `ticket-classified` and is triggered automatically

**Step 7: Sentiment Agent (~2s)**
- Coordinator invokes Sentiment Agent via `dapr.invoke_method()`
- Agent calls Amazon Bedrock to analyze customer emotion
- Emotion: `angry`, `frustrated`, `neutral`, `satisfied`, `happy`
- Sentiment score: -1.0 (very negative) to +1.0 (very positive)
- Urgency: `LOW`, `MEDIUM`, `HIGH`
- Publishes `sentiment-analyzed` event via Dapr pub/sub (SNS/SQS)
- Resolution Agent subscribes to `sentiment-analyzed` and is triggered automatically

**Step 8: Resolution Agent**
- Coordinator invokes Resolution Agent via `dapr.invoke_method()`
- Agent calls Amazon Bedrock with classification + sentiment context
- Returns resolution steps, team assignment, estimated time, escalation flag
- Publishes `resolution-ready` event via Dapr pub/sub (SNS/SQS)
- Coordinator Agent subscribes to `resolution-ready`, finalizes the ticket analysis and saves to DynamoDB

**Step 9: Aggregation & State Persistence**
- Coordinator aggregates all agent results
- Calculates priority (P1-P4) based on urgency and sentiment score
- Updates customer history (sentiment trend, churn risk) in DynamoDB via Dapr State API
- Saves complete ticket state to DynamoDB (survives pod restarts)

**Step 10: Pub/Sub Event Publishing (Async Path)**
- Each agent publishes its completion event to SNS via Dapr pub/sub (`snssqs` component)
- SNS fans out to SQS queue

**Step 11: SNS → SQS**
- SNS delivers the event message to the SQS queue
- SQS buffers the message, handles retries, and routes to DLQ after 3 failures

**Step 12: SQS → Dapr Sidecar (Event Consumption)**
- Each agent pod's Dapr sidecar polls SQS for its subscribed topic
- Classification Dapr sidecar polls for `ticket-submitted`
- Sentiment Dapr sidecar polls for `ticket-classified`
- Resolution Dapr sidecar polls for `sentiment-analyzed`
- Coordinator Dapr sidecar polls for `resolution-ready`
- Dapr delivers the message to the agent's registered HTTP route (e.g. `/events/ticket-submitted`)

**Step 13: Amazon Bedrock Inference**
- All 4 agents call Amazon Bedrock independently for AI inference
- Model is configurable via `BEDROCK_MODEL_ID` environment variable

### Security

**Implemented:**
- ✅ Amazon Cognito OAuth 2.0 client_credentials flow for machine-to-machine API access
- ✅ AWS WAF with rate limiting and managed security rules
- ✅ KMS encryption for SNS/SQS messages at rest
- ✅ Network policies for pod-to-pod communication
- ✅ IRSA (IAM Roles for Service Accounts) for pod-level AWS permissions

**Not implemented (enhance for production):**
- Amazon Bedrock Guardrails (content filtering, PII redaction) — [Implementation Guide](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html)
- Advanced Amazon Cognito features (MFA, user pools) — [Developer Guide](https://docs.aws.amazon.com/cognito/latest/developerguide/)
- AWS X-Ray distributed tracing — [Developer Guide](https://docs.aws.amazon.com/xray/latest/devguide/)
- Horizontal Pod Autoscaler — [Kubernetes HPA Guide](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)

### Amazon Bedrock Security Considerations

This sample sends ticket data directly to Amazon Bedrock without PII filtering. For production:
- Implement Amazon Bedrock Guardrails for PII redaction and content filtering
- Add input validation and prompt size limits
- Implement output filtering for content safety
- Review AI outputs for potential bias in classification and priority assignment

See: https://docs.aws.amazon.com/bedrock/latest/userguide/security.html

### Encryption Notes

This sample uses baseline encryption settings for demonstration:
- Amazon API Gateway to NLB: HTTP (use HTTPS with TLS certificates for production)
- Dapr sidecar: HTTP localhost (enable Dapr mTLS for production)
- SQS: SQS-managed encryption (use KMS CMK in separate stack for production)
- DynamoDB: AWS-managed encryption (use CMK for stricter compliance)

### AWS WAF Integration

The AWS WAF WebACL is created but not attached to the HTTP API Gateway (HTTP APIs don't support direct WAF association). For production, either use REST API with direct WAF attachment, or place Amazon CloudFront in front and attach AWS WAF there.

### Shared Responsibility Model

This sample demonstrates security controls within the customer's responsibility under the AWS Shared Responsibility Model. AWS manages security OF the cloud (infrastructure), while customers manage security IN the cloud (configuration, data, access management).

See: https://aws.amazon.com/compliance/shared-responsibility-model/

## Quick Start

### Prerequisites

- AWS CLI configured (`aws configure`)
- Python 3.13+
- Node.js 18+ (for AWS CDK)
- kubectl
- Amazon Bedrock model access (request via AWS Console → Amazon Bedrock → Model access)

### Deploy

```bash
git clone <repository-url>
cd sample-aws-dapr-stateful-agents

./scripts/deploy-all.sh
```

Deploys everything: EKS, DynamoDB, SNS/SQS, Amazon Cognito, Amazon API Gateway, AWS WAF, Dapr, and all 4 agents.
**Estimated time:** 20-30 minutes

### Test

```bash
./scripts/test-system.sh
```

### Destroy

```bash
./scripts/destroy-all.sh
```

Requires typing `DELETE` to confirm. Removes all AWS resources.

---

## Authentication

All endpoints (except `/health`) require a Cognito JWT token.

```bash
# Get credentials from CDK outputs
USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name dapr-agents-cognito \
  --query 'Stacks[0].Outputs[?OutputKey==`UserPoolId`].OutputValue' --output text)
CLIENT_ID=$(aws cloudformation describe-stacks --stack-name dapr-agents-cognito \
  --query 'Stacks[0].Outputs[?OutputKey==`AppClientId`].OutputValue' --output text)
CLIENT_SECRET=$(aws cognito-idp describe-user-pool-client \
  --user-pool-id $USER_POOL_ID --client-id $CLIENT_ID \
  --query 'UserPoolClient.ClientSecret' --output text)
TOKEN_URL=$(aws cloudformation describe-stacks --stack-name dapr-agents-cognito \
  --query 'Stacks[0].Outputs[?OutputKey==`TokenUrl`].OutputValue' --output text)

# Get JWT token
ACCESS_TOKEN=$(curl -s -X POST $TOKEN_URL \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -u "$CLIENT_ID:$CLIENT_SECRET" \
  -d "grant_type=client_credentials&scope=agents/tickets" | jq -r '.access_token')
```

## Usage

### Submit a Ticket

```bash
API_URL=$(aws cloudformation describe-stacks --stack-name dapr-agents-apigw \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiUrl`].OutputValue' --output text)

curl -X POST ${API_URL}/tickets \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{
    "customer_id": "cust-12345",
    "customer_email": "john@example.com",
    "title": "API returning 429 errors constantly",
    "description": "Our app has been getting 429 errors for 2 hours. Third time this month. Losing revenue!"
  }'
```

### Example Response

```json
{
  "ticket_id": "ticket-67890",
  "classification": {
    "category": "technical",
    "subcategory": "api_rate_limiting",
    "confidence": 0.95
  },
  "sentiment": {
    "emotion": "frustrated",
    "score": -0.7,
    "urgency": "HIGH"
  },
  "priority": "P1",
  "resolution": {
    "suggested_steps": [
      "Check customer rate limit tier",
      "Review API usage last 24 hours",
      "Temporarily increase limit",
      "Schedule upgrade discussion"
    ],
    "assign_to": "API Support - Senior Team",
    "estimated_time": "1 hour",
    "escalation_required": true
  },
  "customer_context": {
    "previous_tickets": 5,
    "sentiment_trend": [-0.3, -0.5, -0.7],
    "churn_risk": "HIGH"
  },
  "processing_time_ms": 7842
}
```

### Async Processing

```bash
# Submit for async event-driven processing
curl -X POST ${API_URL}/tickets/async \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{ "customer_id": "cust-123", "customer_email": "jane@example.com",
        "title": "Feature request", "description": "Would love dark mode." }'
```

## Testing

### Unit Tests

```bash
cd agent
source .venv/bin/activate
pip install -r requirements.txt
pytest tests/ -v --cov=src
```

### Integration Tests

```bash
./scripts/test-system.sh
```

Covers: health checks, Dapr config/subscriptions, sync and async ticket processing, pod status, Dapr sidecar verification, performance metrics.

## Monitoring

```bash
# Agent logs
kubectl logs -n agents -l app=coordinator-agent -f
kubectl logs -n agents -l app=classification-agent -f
kubectl logs -n agents -l app=sentiment-agent -f
kubectl logs -n agents -l app=resolution-agent -f

# Dapr sidecar logs
kubectl logs -n agents -l app=coordinator-agent -c daprd -f

# Pod and component status
kubectl get pods -n agents
kubectl get components -n agents
```

## Directory Structure

```
├── agent/                  # Agent application code
│   ├── src/
│   │   ├── main.py                    # Coordinator FastAPI server
│   │   ├── classification_main.py     # Classification agent service
│   │   ├── sentiment_main.py          # Sentiment agent service
│   │   ├── resolution_main.py         # Resolution agent service
│   │   ├── coordinator_agent.py       # Orchestration logic
│   │   ├── classification_agent.py    # Classification logic
│   │   ├── sentiment_agent.py         # Sentiment analysis logic
│   │   ├── resolution_agent.py        # Resolution suggestion logic
│   │   ├── bedrock_client.py          # Amazon Bedrock integration
│   │   ├── dapr_client.py             # Dapr HTTP client
│   │   ├── models.py                  # Pydantic data models
│   │   └── config.py                  # Configuration
│   ├── tests/                         # Unit tests
│   ├── requirements.txt
│   └── Dockerfile
├── cdk/                    # AWS CDK infrastructure
│   ├── app.py
│   └── stacks/
│       ├── eks_stack.py               # VPC and EKS cluster
│       ├── dynamodb_stack.py          # DynamoDB tables
│       ├── sns_sqs_stack.py           # SNS/SQS pub/sub
│       ├── cognito_stack.py           # Amazon Cognito User Pool
│       ├── apigw_stack.py             # Amazon API Gateway
│       ├── waf_stack.py               # AWS WAF
│       └── iam_stack.py               # IAM roles
├── k8s/base/               # Kubernetes manifests
│   ├── deployment.yaml                # Coordinator deployment
│   ├── classification-deployment.yaml
│   ├── sentiment-deployment.yaml
│   ├── resolution-deployment.yaml
│   ├── service.yaml
│   ├── network-policy.yaml
│   └── dapr-components/
│       ├── statestore.yaml            # DynamoDB state store
│       └── pubsub.yaml                # SNS/SQS pub/sub
├── scripts/
│   ├── deploy-all.sh                  # One-command deployment
│   ├── test-system.sh                 # Comprehensive test suite
│   ├── destroy-all.sh                 # Complete teardown
│   ├── deploy.sh                      # Deploy agents only
│   ├── build-and-push.sh              # Build via CodeBuild
│   ├── install-dapr.sh                # Install Dapr on EKS
│   └── apply-dapr-components.sh       # Apply Dapr components
├── docs/
│   ├── DEPLOYMENT_ISSUES.md           # Known issues and solutions
│   ├── apg-pattern-draft.md           # Architecture pattern guide
│   └── architecture.drawio            # Architecture diagram
└── README.md
```

## Why Dapr on AWS?

| Challenge | Dapr Solution | AWS Backend |
|-----------|--------------|-------------|
| Agent state persistence | Dapr State API | DynamoDB |
| Inter-agent communication | Dapr Service Invocation | EKS networking |
| Event-driven coordination | Dapr Pub/Sub | SNS/SQS |
| Stateful actor instances | Dapr Actor Model | DynamoDB |

## Documentation

- **[DEPLOYMENT_ISSUES.md](docs/DEPLOYMENT_ISSUES.md)** - Known deployment issues and solutions
- **[apg-pattern-draft.md](docs/apg-pattern-draft.md)** - Architecture pattern documentation

## License

MIT License
