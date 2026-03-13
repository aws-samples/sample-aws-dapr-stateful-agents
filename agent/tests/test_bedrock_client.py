# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Amazon Bedrock Client
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from src.bedrock_client import BedrockClient

@pytest.fixture
def mock_bedrock_response():
    """Mock Bedrock API response"""
    return {
        'body': MagicMock(read=MagicMock(return_value=b'''{
            "content": [{"text": "This is a test response"}],
            "usage": {"input_tokens": 50, "output_tokens": 20}
        }''')),
        'ResponseMetadata': {'HTTPStatusCode': 200}
    }

@patch('boto3.client')
def test_bedrock_client_initialization(mock_boto_client):
    """Test Bedrock client initializes correctly"""
    client = BedrockClient()
    assert client.model_id == 'anthropic.claude-3-haiku-20240307-v1:0'
    mock_boto_client.assert_called_once()

@patch('boto3.client')
def test_invoke_model_success(mock_boto_client, mock_bedrock_response):
    """Test successful model invocation"""
    mock_client_instance = Mock()
    mock_client_instance.invoke_model.return_value = mock_bedrock_response
    mock_boto_client.return_value = mock_client_instance
    
    client = BedrockClient()
    response_text, tokens = client.invoke_model('Test prompt')
    
    assert response_text == 'This is a test response'
    assert tokens == 70
    mock_client_instance.invoke_model.assert_called_once()

@patch('boto3.client')
def test_invoke_model_with_system_prompt(mock_boto_client, mock_bedrock_response):
    """Test model invocation with system prompt"""
    mock_client_instance = Mock()
    mock_client_instance.invoke_model.return_value = mock_bedrock_response
    mock_boto_client.return_value = mock_client_instance
    
    client = BedrockClient()
    response_text, tokens = client.invoke_model(
        'Test prompt',
        system_prompt='You are a helpful assistant'
    )
    
    assert response_text == 'This is a test response'
    mock_client_instance.invoke_model.assert_called_once()

@patch('boto3.client')
def test_build_request_body(mock_boto_client):
    """Test request body building"""
    client = BedrockClient()
    body = client._build_request_body(
        prompt='Test',
        system_prompt='System',
        max_tokens=500,
        temperature=0.5
    )
    
    assert body['anthropic_version'] == 'bedrock-2023-05-31'
    assert body['max_tokens'] == 500
    assert body['temperature'] == 0.5
    assert body['system'] == 'System'
    assert body['messages'][0]['content'] == 'Test'
