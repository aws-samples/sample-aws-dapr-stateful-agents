# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Unit tests for Classification Agent."""
import json
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.classification_agent import ClassificationAgent
from src.models import Ticket, ClassificationResult


@pytest.fixture
def mock_bedrock_client():
    """Mock Bedrock client."""
    with patch('src.classification_agent.BedrockClient') as mock:
        client = Mock()
        # invoke_model is sync, returns tuple (response_text, tokens_used)
        client.invoke_model = Mock()
        mock.return_value = client
        yield client


@pytest.fixture
def mock_dapr_client():
    """Mock Dapr client."""
    with patch('src.classification_agent.DaprClient') as mock:
        client = Mock()
        client.publish_event = AsyncMock()
        mock.return_value = client
        yield client


@pytest.fixture
def sample_ticket():
    """Sample support ticket."""
    return Ticket(
        id='ticket-123',
        customer_email='test@example.com',
        title='API returning 500 errors',
        description='Our API has been returning 500 errors for the past hour.',
        customer_id='cust-456'
    )


@pytest.mark.asyncio
async def test_classify_technical_ticket(mock_bedrock_client, mock_dapr_client, sample_ticket):
    """Test classification of technical ticket."""
    # Mock Bedrock response - returns (response_text, tokens_used)
    response_json = json.dumps({
        'category': 'technical',
        'subcategory': 'api_errors',
        'confidence': 0.95
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ClassificationAgent()
    result = await agent.classify(sample_ticket)
    
    assert isinstance(result, ClassificationResult)
    assert result.category == 'technical'
    assert result.subcategory == 'api_errors'
    assert result.confidence == 0.95
    
    # Verify event published
    mock_dapr_client.publish_event.assert_called_once()


@pytest.mark.asyncio
async def test_classify_billing_ticket(mock_bedrock_client, mock_dapr_client):
    """Test classification of billing ticket."""
    ticket = Ticket(
        id='ticket-789',
        customer_email='billing@example.com',
        title='Invoice incorrect',
        description='My invoice shows wrong amount',
        customer_id='cust-999'
    )
    
    response_json = json.dumps({
        'category': 'billing',
        'subcategory': 'invoice_error',
        'confidence': 0.88
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ClassificationAgent()
    result = await agent.classify(ticket)
    
    assert result.category == 'billing'
    assert result.subcategory == 'invoice_error'
    assert 0.0 <= result.confidence <= 1.0


@pytest.mark.asyncio
async def test_classify_with_low_confidence(mock_bedrock_client, mock_dapr_client, sample_ticket):
    """Test classification with low confidence."""
    response_json = json.dumps({
        'category': 'feature',
        'subcategory': 'enhancement',
        'confidence': 0.45
    })
    mock_bedrock_client.invoke_model.return_value = (response_json, 100)
    
    agent = ClassificationAgent()
    result = await agent.classify(sample_ticket)
    
    assert result.confidence < 0.5
    assert result.category == 'feature'


@pytest.mark.asyncio
async def test_classify_handles_bedrock_error(mock_bedrock_client, mock_dapr_client, sample_ticket):
    """Test error handling when Bedrock fails."""
    mock_bedrock_client.invoke_model.side_effect = Exception('Bedrock API error')
    
    agent = ClassificationAgent()
    
    with pytest.raises(Exception):
        await agent.classify(sample_ticket)
