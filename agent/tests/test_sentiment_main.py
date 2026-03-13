# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Sentiment Agent FastAPI service
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
from src.sentiment_main import app
from src.models import Ticket, SentimentResult

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def sample_ticket():
    return {
        'ticket_id': 'test-123',
        'customer_id': 'cust-456',
        'customer_email': 'test@example.com',
        'title': 'Very frustrated with service',
        'description': 'This is unacceptable! I have been waiting for days',
        'created_at': '2024-01-01T00:00:00Z'
    }

def test_health_endpoint(client):
    """Test health check endpoint"""
    response = client.get('/health')
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'healthy'
    assert data['service'] == 'sentiment-agent'

@patch('src.sentiment_main.sentiment_agent')
def test_analyze_endpoint_success(mock_agent, client, sample_ticket):
    """Test successful sentiment analysis"""
    mock_result = SentimentResult(
        emotion='frustrated',
        score=-0.7,
        urgency='HIGH',
        reasoning='Customer expresses frustration and urgency'
    )
    mock_agent.analyze = AsyncMock(return_value=mock_result)
    
    response = client.post('/analyze', json=sample_ticket)
    
    assert response.status_code == 200
    data = response.json()
    assert data['emotion'] == 'frustrated'
    assert data['score'] == -0.7
    assert data['urgency'] == 'HIGH'
    assert 'reasoning' in data

@patch('src.sentiment_main.sentiment_agent')
def test_analyze_endpoint_error(mock_agent, client, sample_ticket):
    """Test sentiment analysis error handling"""
    mock_agent.analyze = AsyncMock(side_effect=Exception('Bedrock error'))
    
    response = client.post('/analyze', json=sample_ticket)
    
    assert response.status_code == 500
    data = response.json()
    assert 'detail' in data

def test_analyze_endpoint_invalid_data(client):
    """Test analysis with invalid ticket data"""
    invalid_ticket = {'invalid': 'data'}
    
    response = client.post('/analyze', json=invalid_ticket)
    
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
