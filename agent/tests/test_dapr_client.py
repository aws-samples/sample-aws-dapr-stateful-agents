# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Dapr Client
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.dapr_client import DaprClient

@pytest.fixture
def dapr_client():
    return DaprClient()

@pytest.mark.asyncio
async def test_get_state_success(dapr_client):
    """Test successful state retrieval"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {'key': 'value'}
    mock_response.raise_for_status = MagicMock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
        
        result = await dapr_client.get_state('statestore', 'test-key')
        
        assert result == {'key': 'value'}

@pytest.mark.asyncio
async def test_get_state_not_found(dapr_client):
    """Test state not found returns None"""
    mock_response = MagicMock()
    mock_response.status_code = 204
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
        
        result = await dapr_client.get_state('statestore', 'missing-key')
        
        assert result is None

@pytest.mark.asyncio
async def test_save_state_success(dapr_client):
    """Test successful state save"""
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        
        await dapr_client.save_state('statestore', 'test-key', {'data': 'value'})
        
        mock_client.return_value.__aenter__.return_value.post.assert_called_once()

@pytest.mark.asyncio
async def test_delete_state_success(dapr_client):
    """Test successful state deletion"""
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.delete = AsyncMock(return_value=mock_response)
        
        await dapr_client.delete_state('statestore', 'test-key')
        
        mock_client.return_value.__aenter__.return_value.delete.assert_called_once()

@pytest.mark.asyncio
async def test_publish_event_success(dapr_client):
    """Test successful event publishing"""
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        
        await dapr_client.publish_event('pubsub', 'test-topic', {'event': 'data'})
        
        mock_client.return_value.__aenter__.return_value.post.assert_called_once()

@pytest.mark.asyncio
async def test_invoke_method_post(dapr_client):
    """Test service invocation with POST"""
    mock_response = MagicMock()
    mock_response.json.return_value = {'result': 'success'}
    mock_response.raise_for_status = MagicMock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        
        result = await dapr_client.invoke_method('other-agent', 'process', {'data': 'test'})
        
        assert result == {'result': 'success'}

@pytest.mark.asyncio
async def test_invoke_method_get(dapr_client):
    """Test service invocation with GET"""
    mock_response = MagicMock()
    mock_response.json.return_value = {'status': 'ok'}
    mock_response.raise_for_status = MagicMock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
        
        result = await dapr_client.invoke_method('other-agent', 'health', http_verb='GET')
        
        assert result == {'status': 'ok'}
