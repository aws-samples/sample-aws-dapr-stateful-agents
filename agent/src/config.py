# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Configuration settings for the agent application
"""
import os
from typing import Optional

class Settings:
    # Application
    APP_NAME: str = os.getenv('APP_NAME', 'dapr-agent')
    APP_PORT: int = int(os.getenv('APP_PORT', '8080'))
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    
    # Dapr
    DAPR_HTTP_PORT: int = int(os.getenv('DAPR_HTTP_PORT', '3500'))
    DAPR_GRPC_PORT: int = int(os.getenv('DAPR_GRPC_PORT', '50001'))
    
    # Dapr Components
    STATE_STORE_NAME: str = os.getenv('STATE_STORE_NAME', 'statestore')
    PUBSUB_NAME: str = os.getenv('PUBSUB_NAME', 'pubsub')
    PUBSUB_TOPIC: str = os.getenv('PUBSUB_TOPIC', 'agent-events')
    
    # AWS
    AWS_REGION: str = os.getenv('AWS_REGION', 'us-east-1')
    BEDROCK_MODEL_ID: str = os.getenv('BEDROCK_MODEL_ID', 'anthropic.claude-3-haiku-20240307-v1:0')
    
    # Agent Configuration
    MAX_TOKENS: int = int(os.getenv('MAX_TOKENS', '1000'))
    TEMPERATURE: float = float(os.getenv('TEMPERATURE', '0.7'))
    ACTOR_IDLE_TIMEOUT_MINUTES: int = int(os.getenv('ACTOR_IDLE_TIMEOUT_MINUTES', '60'))

settings = Settings()
