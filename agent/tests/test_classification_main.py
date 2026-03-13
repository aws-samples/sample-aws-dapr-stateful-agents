# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Classification Agent FastAPI service
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock
from src.classification_main import app
from src.models import Ticket, ClassificationResult

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def sample_ticket():
    return {
        'ticket_id': 'test-123',
        'customer_id': 'cust-456',
        'customer_email': 'test@example.com',
        'title': 'Cannot access billing page',
        'description': 'I am unable to view my billing information',
        'created_at': '2024-01-01T00:00:00Z'
    }

def test_health_endpoint(client):
    """Test health check endpoint"""
    response = client.get('/health')
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'healthy'
    assert data['service'] == 'classification-agent'

@patch('src.classification_main.classification_agent')
def test_classify_endpoint_success(mock_agent, client, sample_ticket):
    """Test successful ticket classification"""
    # Mock the classify method
    mock_result = ClassificationResult(
        category='billing',
        subcategory='account_access',
        confidence=0.95,
        reasoning='Ticket mentions billing page access issue'
    )
    mock_agent.classify = AsyncMock(return_value=mock_result)
    
    response = client.post('/classify', json=sample_ticket)
    
    assert response.status_code == 200
    data = response.json()
    assert data['category'] == 'billing'
    assert data['subcategory'] == 'account_access'
    assert data['confidence'] == 0.95
    assert 'reasoning' in data

@patch('src.classification_main.classification_agent')
def test_classify_endpoint_error(mock_agent, client, sample_ticket):
    """Test classification endpoint error handling"""
    mock_agent.classify = AsyncMock(side_effect=Exception('Bedrock error'))
    
    response = client.post('/classify', json=sample_ticket)
    
    assert response.status_code == 500
    data = response.json()
    assert 'detail' in data

def test_classify_endpoint_invalid_data(client):
    """Test classification with invalid ticket data"""
    invalid_ticket = {'invalid': 'data'}
    
    response = client.post('/classify', json=invalid_ticket)
    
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
