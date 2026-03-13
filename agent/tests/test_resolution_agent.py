# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Unit tests for Resolution Agent."""
import json
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.resolution_agent import ResolutionAgent
from src.models import Ticket, ClassificationResult, SentimentResult, ResolutionResult


@pytest.fixture
def mock_bedrock_client():
    """Mock Bedrock client."""
    with patch('src.resolution_agent.BedrockClient') as mock:
        client = Mock()
        # invoke_model is sync, returns tuple (response_text, tokens_used)
        client.invoke_model = Mock()
        mock.return_value = client
        yield client


@pytest.fixture
def mock_dapr_client():
    """Mock Dapr client."""
    with patch('src.resolution_agent.DaprClient') as mock:
        client = Mock()
        client.publish_event = AsyncMock()
        mock.return_value = client
        yield client


@pytest.fixture
def technical_ticket():
    """Sample technical ticket."""
    return Ticket(
        id='ticket-tech',
        customer_email='tech@example.com',
        title='API rate limit errors',
        description='Getting 429 errors constantly',
        customer_id='cust-tech'
    )


@pytest.fixture
def technical_classification():
    """Technical classification result."""
    return ClassificationResult(
        category='technical',
        subcategory='api_rate_limiting',
        confidence=0.95
    )


@pytest.fixture
def high_urgency_sentiment():
    """High urgency sentiment result."""
    return SentimentResult(
        emotion='frustrated',
        score=-0.7,
        urgency='HIGH'
    )


@pytest.mark.asyncio
async def test_suggest_resolution_technical(
    mock_bedrock_client,
    mock_dapr_client,
    technical_ticket,
    technical_classification,
    high_urgency_sentiment
):
    """Test resolution suggestion for technical ticket."""
    response_json = json.dumps({
        'suggested_steps': [
            'Check rate limit tier',
            'Review API usage',
            'Increase limit temporarily'
        ],
        'assign_to': 'API Support - Senior Team',
        'estimated_time': '1 hour',
        'escalation_required': True
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ResolutionAgent()
    result = await agent.suggest(technical_ticket, technical_classification, high_urgency_sentiment)
    
    assert isinstance(result, ResolutionResult)
    assert len(result.suggested_steps) > 0
    assert result.assign_to == 'API Support - Senior Team'
    assert result.estimated_time == '1 hour'
    assert result.escalation_required is True


@pytest.mark.asyncio
async def test_suggest_resolution_billing(mock_bedrock_client, mock_dapr_client):
    """Test resolution suggestion for billing ticket."""
    ticket = Ticket(
        id='ticket-bill',
        customer_email='billing@example.com',
        title='Invoice incorrect',
        description='Wrong amount charged',
        customer_id='cust-bill'
    )
    
    classification = ClassificationResult(
        category='billing',
        subcategory='invoice_error',
        confidence=0.88
    )
    
    sentiment = SentimentResult(
        emotion='frustrated',
        score=-0.5,
        urgency='MEDIUM'
    )
    
    response_json = json.dumps({
        'suggested_steps': [
            'Review invoice details',
            'Check payment history',
            'Issue refund if needed'
        ],
        'assign_to': 'Billing Team',
        'estimated_time': '4 hours',
        'escalation_required': False
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ResolutionAgent()
    result = await agent.suggest(ticket, classification, sentiment)
    
    assert result.assign_to == 'Billing Team'
    assert result.escalation_required is False


@pytest.mark.asyncio
async def test_escalation_for_angry_customer(
    mock_bedrock_client,
    mock_dapr_client,
    technical_ticket,
    technical_classification
):
    """Test escalation required for angry customer."""
    angry_sentiment = SentimentResult(
        emotion='angry',
        score=-0.9,
        urgency='HIGH'
    )
    
    response_json = json.dumps({
        'suggested_steps': ['Immediate escalation', 'Contact customer directly'],
        'assign_to': 'Senior Support Manager',
        'estimated_time': '15 minutes',
        'escalation_required': True
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ResolutionAgent()
    result = await agent.suggest(technical_ticket, technical_classification, angry_sentiment)
    
    # Angry customers should trigger escalation
    assert result.escalation_required is True
    assert 'Senior' in result.assign_to or 'Manager' in result.assign_to


@pytest.mark.asyncio
async def test_resolution_time_estimates(
    mock_bedrock_client,
    mock_dapr_client,
    technical_ticket,
    technical_classification,
    high_urgency_sentiment
):
    """Test resolution time estimates are reasonable."""
    response_json = json.dumps({
        'suggested_steps': ['Step 1', 'Step 2'],
        'assign_to': 'Support Team',
        'estimated_time': '1 hour',
        'escalation_required': False
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ResolutionAgent()
    result = await agent.suggest(technical_ticket, technical_classification, high_urgency_sentiment)
    
    # Estimated time should be one of the valid options
    valid_times = ['15 minutes', '1 hour', '4 hours', '1 day', '3 days']
    assert result.estimated_time in valid_times
