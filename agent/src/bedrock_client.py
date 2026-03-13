# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Amazon Bedrock Client - Direct boto3 integration for Claude models
"""
import json
import logging
from typing import Dict, Any, Tuple
import boto3
from botocore.exceptions import ClientError
from .config import settings

logger = logging.getLogger(__name__)

class BedrockClient:
    def __init__(self):
        self.client = boto3.client(
            service_name='bedrock-runtime',
            region_name=settings.AWS_REGION
        )
        self.model_id = settings.BEDROCK_MODEL_ID
    
    def _build_request_body(
        self,
        prompt: str,
        system_prompt: str = '',
        max_tokens: int = None,
        temperature: float = None
    ) -> Dict[str, Any]:
        """Build request body for Claude API"""
        body = {
            'anthropic_version': 'bedrock-2023-05-31',
            'max_tokens': max_tokens or settings.MAX_TOKENS,
            'temperature': temperature or settings.TEMPERATURE,
            'messages': [
                {
                    'role': 'user',
                    'content': prompt
                }
            ]
        }
        
        if system_prompt:
            body['system'] = system_prompt
        
        return body
    
    def invoke_model(
        self,
        prompt: str,
        system_prompt: str = '',
        max_tokens: int = None,
        temperature: float = None
    ) -> Tuple[str, int]:
        """
        Invoke Bedrock model and return response
        
        Returns:
            Tuple[str, int]: (response_text, tokens_used)
        """
        try:
            request_body = self._build_request_body(
                prompt=prompt,
                system_prompt=system_prompt,
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            logger.info(f'Calling Bedrock model: {self.model_id}')
            
            response = self.client.invoke_model(
                modelId=self.model_id,
                body=json.dumps(request_body)
            )
            
            response_body = json.loads(response['body'].read())
            
            # Extract text and token usage
            response_text = response_body['content'][0]['text']
            input_tokens = response_body['usage']['input_tokens']
            output_tokens = response_body['usage']['output_tokens']
            total_tokens = input_tokens + output_tokens
            
            logger.info(f'Bedrock response received. Tokens: {total_tokens} (in: {input_tokens}, out: {output_tokens})')
            
            return response_text, total_tokens
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_message = e.response['Error']['Message']
            logger.error(f'Bedrock API error: {error_code} - {error_message}')
            
            if error_code == 'ThrottlingException':
                raise Exception('Bedrock API rate limit exceeded')
            elif error_code == 'ValidationException':
                raise Exception(f'Invalid Bedrock request: {error_message}')
            else:
                raise Exception(f'Bedrock API error: {error_message}')
        
        except Exception as e:
            logger.error(f'Unexpected error calling Bedrock: {str(e)}')
            raise Exception(f'Failed to generate response: {str(e)}')
