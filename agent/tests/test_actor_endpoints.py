# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Dapr Actor endpoints
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock
from src.main import app
from src.models import Ticket, TicketAnalysis, ClassificationResult, SentimentResult, ResolutionResult

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def sample_ticket_data():
    return {
        'customer_id': 'cust-123',
        'customer_email': 'test@example.com',
        'title': 'Cannot login',
        'description': 'Getting authentication errors',
        'created_at': '2024-01-01T00:00:00Z'
    }

@pytest.fixture
def sample_analysis():
    return TicketAnalysis(
        ticket_id='ticket-123',
        ticket=Ticket(
            ticket_id='ticket-123',
            customer_id='cust-123',
            customer_email='test@example.com',
            title='Cannot login',
            description='Getting authentication errors'
        ),
        classification=ClassificationResult(
            category='technical',
            subcategory='authentication',
            confidence=0.95
        ),
        sentiment=SentimentResult(
            emotion='frustrated',
            score=-0.6,
            urgency='HIGH'
        ),
        resolution=ResolutionResult(
            suggested_steps=['Check credentials', 'Reset password'],
            assign_to='Support Team',
            estimated_time='30 minutes',
            escalation_required=False
        ),
        priority='P2',
        processing_time_ms=3000
    )

def test_dapr_config_endpoint(client):
    """Test Dapr actor configuration endpoint"""
    response = client.get('/dapr/config')
    
    assert response.status_code == 200
    data = response.json()
    assert 'entities' in data
    assert 'TicketCoordinator' in data['entities']
    assert 'actorIdleTimeout' in data
    assert data['actorIdleTimeout'] == '60m'

@patch('src.main.coordinator')
def test_actor_method_invocation_success(mock_coordinator, client, sample_ticket_data, sample_analysis):
    """Test successful actor method invocation"""
    mock_coordinator.process_ticket = AsyncMock(return_value=sample_analysis)
    
    response = client.post(
        '/actors/TicketCoordinator/ticket-123/method/processTicket',
        json=sample_ticket_data
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data['ticket_id'] == 'ticket-123'
    assert data['classification']['category'] == 'technical'
    assert data['priority'] == 'P2'

@patch('src.main.coordinator')
def test_actor_method_unknown_actor_type(mock_coordinator, client, sample_ticket_data):
    """Test actor method invocation with unknown actor type"""
    response = client.post(
        '/actors/UnknownActor/ticket-123/method/processTicket',
        json=sample_ticket_data
    )
    
    assert response.status_code == 404
    assert 'Unknown actor type' in response.json()['detail']

@patch('src.main.coordinator')
def test_actor_method_unknown_method(mock_coordinator, client, sample_ticket_data):
    """Test actor method invocation with unknown method"""
    response = client.post(
        '/actors/TicketCoordinator/ticket-123/method/unknownMethod',
        json=sample_ticket_data
    )
    
    assert response.status_code == 404
    assert 'Unknown method' in response.json()['detail']

@patch('src.dapr_client.DaprClient')
def test_actor_activation_with_existing_state(mock_dapr_class, client):
    """Test actor activation with existing state"""
    mock_dapr = MagicMock()
    mock_dapr.get_state = AsyncMock(return_value={'ticket_id': 'ticket-123', 'status': 'pending'})
    mock_dapr_class.return_value = mock_dapr
    
    response = client.post('/actors/TicketCoordinator/ticket-123')
    
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'activated'
    mock_dapr.get_state.assert_called_once()

@patch('src.dapr_client.DaprClient')
def test_actor_activation_without_state(mock_dapr_class, client):
    """Test actor activation without existing state"""
    mock_dapr = MagicMock()
    mock_dapr.get_state = AsyncMock(return_value=None)
    mock_dapr_class.return_value = mock_dapr
    
    response = client.post('/actors/TicketCoordinator/ticket-123')
    
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'activated'

def test_actor_activation_unknown_type(client):
    """Test actor activation with unknown actor type"""
    response = client.post('/actors/UnknownActor/ticket-123')
    
    assert response.status_code == 404
    assert 'Unknown actor type' in response.json()['detail']

def test_actor_deactivation_success(client):
    """Test successful actor deactivation"""
    response = client.delete('/actors/TicketCoordinator/ticket-123')
    
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'deactivated'

def test_actor_deactivation_unknown_type(client):
    """Test actor deactivation with unknown actor type"""
    response = client.delete('/actors/UnknownActor/ticket-123')
    
    assert response.status_code == 404
    assert 'Unknown actor type' in response.json()['detail']
