# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Unit tests for Sentiment Agent."""
import json
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.sentiment_agent import SentimentAgent
from src.models import Ticket, SentimentResult


@pytest.fixture
def mock_bedrock_client():
    """Mock Bedrock client."""
    with patch('src.sentiment_agent.BedrockClient') as mock:
        client = Mock()
        # invoke_model is sync, returns tuple (response_text, tokens_used)
        client.invoke_model = Mock()
        mock.return_value = client
        yield client


@pytest.fixture
def mock_dapr_client():
    """Mock Dapr client."""
    with patch('src.sentiment_agent.DaprClient') as mock:
        client = Mock()
        client.publish_event = AsyncMock()
        mock.return_value = client
        yield client


@pytest.fixture
def angry_ticket():
    """Sample angry customer ticket."""
    return Ticket(
        id='ticket-angry',
        customer_email='angry@example.com',
        title='This is unacceptable!',
        description='Your service has been down for 3 hours. We are losing money!',
        customer_id='cust-angry'
    )


@pytest.mark.asyncio
async def test_analyze_angry_sentiment(mock_bedrock_client, mock_dapr_client, angry_ticket):
    """Test sentiment analysis of angry ticket."""
    response_json = json.dumps({
        'emotion': 'angry',
        'score': -0.8,
        'urgency': 'HIGH'
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = SentimentAgent()
    result = await agent.analyze(angry_ticket)
    
    assert isinstance(result, SentimentResult)
    assert result.emotion == 'angry'
    assert result.score == -0.8
    assert result.urgency == 'HIGH'
    assert -1.0 <= result.score <= 1.0


@pytest.mark.asyncio
async def test_analyze_neutral_sentiment(mock_bedrock_client, mock_dapr_client):
    """Test sentiment analysis of neutral ticket."""
    ticket = Ticket(
        id='ticket-neutral',
        customer_email='user@example.com',
        title='Question about feature',
        description='How do I use the export feature?',
        customer_id='cust-123'
    )
    
    response_json = json.dumps({
        'emotion': 'neutral',
        'score': 0.1,
        'urgency': 'LOW'
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = SentimentAgent()
    result = await agent.analyze(ticket)
    
    assert result.emotion == 'neutral'
    assert result.urgency == 'LOW'
    assert -0.3 <= result.score <= 0.3


@pytest.mark.asyncio
async def test_analyze_satisfied_sentiment(mock_bedrock_client, mock_dapr_client):
    """Test sentiment analysis of satisfied ticket."""
    ticket = Ticket(
        id='ticket-happy',
        customer_email='happy@example.com',
        title='Thank you for the help',
        description='The support team was very helpful. Issue resolved!',
        customer_id='cust-789'
    )
    
    response_json = json.dumps({
        'emotion': 'satisfied',
        'score': 0.7,
        'urgency': 'LOW'
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = SentimentAgent()
    result = await agent.analyze(ticket)
    
    assert result.emotion == 'satisfied'
    assert result.score > 0.5
    assert result.urgency == 'LOW'


@pytest.mark.asyncio
async def test_urgency_flagging(mock_bedrock_client, mock_dapr_client, angry_ticket):
    """Test urgency flagging for negative sentiment."""
    response_json = json.dumps({
        'emotion': 'frustrated',
        'score': -0.6,
        'urgency': 'HIGH'
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = SentimentAgent()
    result = await agent.analyze(angry_ticket)
    
    # High urgency should be flagged for negative sentiment
    assert result.score < -0.5
    assert result.urgency == 'HIGH'


@pytest.mark.asyncio
async def test_sentiment_score_bounds(mock_bedrock_client, mock_dapr_client, angry_ticket):
    """Test sentiment score is within valid bounds."""
    response_json = json.dumps({
        'emotion': 'angry',
        'score': -0.95,
        'urgency': 'HIGH'
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = SentimentAgent()
    result = await agent.analyze(angry_ticket)
    
    # Score must be between -1.0 and 1.0
    assert -1.0 <= result.score <= 1.0
