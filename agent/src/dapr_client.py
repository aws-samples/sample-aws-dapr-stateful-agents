# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Dapr Client - HTTP client for Dapr sidecar communication

NOTE: Dapr sidecar communication uses HTTP on localhost (contained risk).
For production, enable Dapr mTLS for inter-service communication:
Add annotation: dapr.io/enable-mtls: "true" to all deployments
See: https://docs.dapr.io/operations/security/mtls/
"""
import json
import logging
from typing import Any, Dict, Optional
import httpx
from .config import settings

logger = logging.getLogger(__name__)

class DaprClient:
    def __init__(self):
        self.base_url = f'http://localhost:{settings.DAPR_HTTP_PORT}'
        self.timeout = httpx.Timeout(30.0, connect=5.0)
    
    async def get_state(self, store_name: str, key: str) -> Optional[Dict[str, Any]]:
        """Get state from Dapr state store"""
        url = f'{self.base_url}/v1.0/state/{store_name}/{key}'
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url)
                
                if response.status_code == 204:
                    logger.info(f'State not found for key: {key}')
                    return None
                
                response.raise_for_status()
                return response.json()
                
        except httpx.HTTPStatusError as e:
            logger.error(f'HTTP error getting state: {e.response.status_code}')
            raise
        except Exception as e:
            logger.error(f'Error getting state: {str(e)}')
            raise
    
    async def save_state(
        self,
        store_name: str,
        key: str,
        value: Dict[str, Any],
        etag: Optional[str] = None
    ) -> None:
        """Save state to Dapr state store"""
        url = f'{self.base_url}/v1.0/state/{store_name}'
        
        state_item = {
            'key': key,
            'value': value
        }
        
        if etag:
            state_item['etag'] = etag
        
        payload = [state_item]
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    json=payload,
                    headers={'Content-Type': 'application/json'}
                )
                response.raise_for_status()
                logger.info(f'State saved for key: {key}')
                
        except httpx.HTTPStatusError as e:
            logger.error(f'HTTP error saving state: {e.response.status_code}')
            raise
        except Exception as e:
            logger.error(f'Error saving state: {str(e)}')
            raise
    
    async def delete_state(self, store_name: str, key: str) -> None:
        """Delete state from Dapr state store"""
        url = f'{self.base_url}/v1.0/state/{store_name}/{key}'
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.delete(url)
                response.raise_for_status()
                logger.info(f'State deleted for key: {key}')
                
        except Exception as e:
            logger.error(f'Error deleting state: {str(e)}')
            raise
    
    async def publish_event(
        self,
        pubsub_name: str,
        topic: str,
        data: Dict[str, Any]
    ) -> None:
        """Publish event to Dapr pub/sub"""
        url = f'{self.base_url}/v1.0/publish/{pubsub_name}/{topic}'
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    json=data,
                    headers={'Content-Type': 'application/json'}
                )
                response.raise_for_status()
                logger.info(f'Event published to topic: {topic}')
                
        except Exception as e:
            logger.error(f'Error publishing event: {str(e)}')
            raise
    
    async def invoke_method(
        self,
        app_id: str,
        method_name: str,
        data: Optional[Dict[str, Any]] = None,
        http_verb: str = 'POST'
    ) -> Dict[str, Any]:
        """Invoke method on another Dapr app via service invocation"""
        url = f'{self.base_url}/v1.0/invoke/{app_id}/method/{method_name}'
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if http_verb.upper() == 'POST' and data:
                    response = await client.post(url, json=data)
                elif http_verb.upper() == 'GET':
                    response = await client.get(url)
                else:
                    raise ValueError(f'Unsupported HTTP verb: {http_verb}')
                
                response.raise_for_status()
                return response.json()
                
        except Exception as e:
            logger.error(f'Error invoking method {method_name} on {app_id}: {str(e)}')
            raise
