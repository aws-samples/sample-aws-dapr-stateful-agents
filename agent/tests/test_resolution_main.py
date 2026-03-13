# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Resolution Agent FastAPI service
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
from src.resolution_main import app
from src.models import Ticket, ClassificationResult, SentimentResult, ResolutionResult

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def sample_request():
    return {
        'ticket': {
            'ticket_id': 'test-123',
            'customer_id': 'cust-456',
            'customer_email': 'test@example.com',
            'title': 'Cannot access billing',
            'description': 'Unable to view billing information',
            'created_at': '2024-01-01T00:00:00Z'
        },
        'classification': {
            'category': 'billing',
            'subcategory': 'account_access',
            'confidence': 0.95
        },
        'sentiment': {
            'emotion': 'frustrated',
            'score': -0.6,
            'urgency': 'HIGH'
        }
    }

def test_health_endpoint(client):
    """Test health check endpoint"""
    response = client.get('/health')
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'healthy'
    assert data['service'] == 'resolution-agent'

@patch('src.resolution_main.resolution_agent')
def test_suggest_endpoint_success(mock_agent, client, sample_request):
    """Test successful resolution suggestion"""
    mock_result = ResolutionResult(
        suggested_steps=[
            'Verify customer account status',
            'Check billing permissions',
            'Reset billing page cache'
        ],
        assign_to='billing_team',
        estimated_time='2 hours',
        escalation_required=False,
        reasoning='Standard billing access issue'
    )
    mock_agent.suggest = AsyncMock(return_value=mock_result)
    
    response = client.post('/suggest', json=sample_request)
    
    assert response.status_code == 200
    data = response.json()
    assert len(data['suggested_steps']) == 3
    assert data['assign_to'] == 'billing_team'
    assert data['estimated_time'] == '2 hours'
    assert data['escalation_required'] is False

@patch('src.resolution_main.resolution_agent')
def test_suggest_endpoint_error(mock_agent, client, sample_request):
    """Test resolution suggestion error handling"""
    mock_agent.suggest = AsyncMock(side_effect=Exception('Bedrock error'))
    
    response = client.post('/suggest', json=sample_request)
    
    assert response.status_code == 500
    data = response.json()
    assert 'detail' in data

def test_suggest_endpoint_invalid_data(client):
    """Test suggestion with invalid request data"""
    invalid_request = {'invalid': 'data'}
    
    response = client.post('/suggest', json=invalid_request)
    
    assert response.status_code == 422  # Validation error

def test_pubsub_subscription_endpoint(client):
    """Test Dapr pub/sub subscription configuration endpoint"""
    response = client.get('/dapr/subscribe')
    
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert data[0]['pubsubname'] == 'pubsub'
    assert 'topic' in data[0]
    assert 'route' in data[0]
