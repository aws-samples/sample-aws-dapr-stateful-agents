# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Unit tests for Coordinator Agent."""
import json
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.coordinator_agent import CoordinatorAgent
from src.models import (
    Ticket,
    ClassificationResult,
    SentimentResult,
    ResolutionResult,
    TicketAnalysis
)


@pytest.fixture
def mock_dapr_client():
    """Mock Dapr client."""
    with patch('src.coordinator_agent.DaprClient') as mock:
        client = Mock()
        client.get_state = AsyncMock()
        client.save_state = AsyncMock()
        client.publish_event = AsyncMock()
        client.invoke_method = AsyncMock()
        mock.return_value = client
        yield client


@pytest.fixture
def sample_ticket():
    """Sample support ticket."""
    return Ticket(
        ticket_id='ticket-123',
        customer_email='test@example.com',
        title='API errors',
        description='Getting 500 errors',
        customer_id='cust-456'
    )


@pytest.fixture
def mock_classification_result():
    """Mock classification result."""
    return ClassificationResult(
        category='technical',
        subcategory='api_errors',
        confidence=0.95
    )


@pytest.fixture
def mock_sentiment_result():
    """Mock sentiment result."""
    return SentimentResult(
        emotion='frustrated',
        score=-0.6,
        urgency='HIGH'
    )


@pytest.fixture
def mock_resolution_result():
    """Mock resolution result."""
    return ResolutionResult(
        suggested_steps=['Check logs', 'Restart service'],
        assign_to='Engineering Team',
        estimated_time='1 hour',
        escalation_required=True
    )


@pytest.mark.asyncio
async def test_process_ticket_sequential_flow(
    mock_dapr_client,
    sample_ticket,
    mock_classification_result,
    mock_sentiment_result,
    mock_resolution_result
):
    """Test sequential processing of ticket through all agents via Dapr service invocation."""
    # Mock Dapr service invocation responses
    mock_dapr_client.invoke_method.side_effect = [
        mock_classification_result.model_dump(),
        mock_sentiment_result.model_dump(),
        mock_resolution_result.model_dump()
    ]
    
    # Mock customer history
    mock_dapr_client.get_state.return_value = None
    
    agent = CoordinatorAgent()
    result = await agent.process_ticket(sample_ticket)
    
    assert isinstance(result, TicketAnalysis)
    assert result.ticket_id == sample_ticket.ticket_id
    assert result.classification.category == 'technical'
    assert result.sentiment.urgency == 'HIGH'
    assert result.resolution.escalation_required is True
    
    # Verify Dapr service invocation was called for each agent
    assert mock_dapr_client.invoke_method.call_count == 3
    mock_dapr_client.invoke_method.assert_any_call(
        'classification-agent', 'classify', sample_ticket.model_dump(mode='json')
    )
    mock_dapr_client.invoke_method.assert_any_call(
        'sentiment-agent', 'analyze', sample_ticket.model_dump(mode='json')
    )


@pytest.mark.asyncio
async def test_priority_calculation_p1(
    mock_dapr_client,
    sample_ticket,
    mock_classification_result,
    mock_resolution_result
):
    """Test P1 priority for angry customer with technical issue."""
    # Angry customer
    angry_sentiment = SentimentResult(
        emotion='angry',
        score=-0.9,
        urgency='HIGH'
    )
    
    mock_dapr_client.invoke_method.side_effect = [
        mock_classification_result.model_dump(),
        angry_sentiment.model_dump(),
        mock_resolution_result.model_dump()
    ]
    mock_dapr_client.get_state.return_value = None
    
    agent = CoordinatorAgent()
    result = await agent.process_ticket(sample_ticket)
    
    # Angry customer + technical issue should be P1
    assert result.priority == 'P1'


@pytest.mark.asyncio
async def test_priority_calculation_p4(
    mock_dapr_client,
    sample_ticket
):
    """Test P4 priority for satisfied customer with feature request."""
    classification = ClassificationResult(
        category='feature',
        subcategory='enhancement',
        confidence=0.85
    )
    
    sentiment = SentimentResult(
        emotion='satisfied',
        score=0.6,
        urgency='LOW'
    )
    
    resolution = ResolutionResult(
        suggested_steps=['Add to roadmap'],
        assign_to='Product Team',
        estimated_time='3 days',
        escalation_required=False
    )
    
    mock_dapr_client.invoke_method.side_effect = [
        classification.model_dump(),
        sentiment.model_dump(),
        resolution.model_dump()
    ]
    mock_dapr_client.get_state.return_value = None
    
    agent = CoordinatorAgent()
    result = await agent.process_ticket(sample_ticket)
    
    # Satisfied customer + feature request should be P4
    assert result.priority == 'P4'


@pytest.mark.asyncio
async def test_customer_history_tracking(
    mock_dapr_client,
    sample_ticket,
    mock_classification_result,
    mock_sentiment_result,
    mock_resolution_result
):
    """Test customer history is loaded and updated."""
    mock_dapr_client.invoke_method.side_effect = [
        mock_classification_result.model_dump(),
        mock_sentiment_result.model_dump(),
        mock_resolution_result.model_dump()
    ]
    
    # Mock existing customer history
    mock_dapr_client.get_state.return_value = {
        'customer_id': 'cust-456',
        'previous_tickets': ['ticket-001', 'ticket-002'],
        'sentiment_trend': [-0.3, -0.5],
        'total_tickets': 2,
        'churn_risk': 'MEDIUM',
        'last_updated': '2026-01-01T00:00:00'
    }
    
    agent = CoordinatorAgent()
    result = await agent.process_ticket(sample_ticket)
    
    # Verify customer history was loaded
    mock_dapr_client.get_state.assert_called()
    
    # Verify customer history was updated
    mock_dapr_client.save_state.assert_called()
    
    # Check that result includes customer context
    assert result.customer_context is not None
