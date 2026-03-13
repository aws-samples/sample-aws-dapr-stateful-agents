# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Classification Agent - Categorizes support tickets
"""
import json
import logging
from typing import Optional
from .models import Ticket, ClassificationResult, AgentEvent
from .bedrock_client import BedrockClient
from .dapr_client import DaprClient
from .config import settings

logger = logging.getLogger(__name__)

class ClassificationAgent:
    def __init__(self):
        self.bedrock = BedrockClient()
        self.dapr = DaprClient()
        self.agent_name = 'classification-agent'
    
    def _build_classification_prompt(self, ticket: Ticket) -> str:
        """Build prompt for ticket classification
        
        NOTE: This sample sends raw ticket data to Amazon Bedrock without PII filtering.
        For production, use Amazon Bedrock Guardrails for PII redaction.
        See: https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html
        """
        return f"""Classify this support ticket into one of these categories:

Categories:
- billing: Payment issues, invoices, subscriptions, pricing
- technical: Bugs, errors, API issues, system problems
- feature: Feature requests, enhancements, new functionality
- bug: Software defects, broken functionality, crashes

Ticket Title: {ticket.title}
Ticket Description: {ticket.description}

Respond with ONLY a JSON object in this exact format:
{{
    "category": "technical",
    "subcategory": "api_rate_limiting",
    "confidence": 0.95,
    "reasoning": "Customer mentions 429 errors which indicates rate limiting"
}}

Ensure confidence is between 0.0 and 1.0."""
    
    def _get_system_prompt(self) -> str:
        """Get system prompt for classification"""
        return """You are a support ticket classification expert. 
Analyze tickets and categorize them accurately.
Always respond with valid JSON only, no additional text."""
    
    async def classify(self, ticket: Ticket) -> ClassificationResult:
        """
        Classify a support ticket
        
        Args:
            ticket: The ticket to classify
            
        Returns:
            ClassificationResult with category, subcategory, and confidence
        """
        try:
            logger.info(f'Classifying ticket: {ticket.ticket_id}')
            
            # Build prompt
            prompt = self._build_classification_prompt(ticket)
            system_prompt = self._get_system_prompt()
            
            # Call Bedrock
            response_text, tokens_used = self.bedrock.invoke_model(
                prompt=prompt,
                system_prompt=system_prompt,
                max_tokens=500
            )
            
            # Parse JSON response
            try:
                result_data = json.loads(response_text)
            except json.JSONDecodeError:
                # Try to extract JSON from response
                start = response_text.find('{')
                end = response_text.rfind('}') + 1
                if start >= 0 and end > start:
                    result_data = json.loads(response_text[start:end])
                else:
                    raise ValueError('Invalid JSON response from Bedrock')
            
            # Validate and create result
            result = ClassificationResult(**result_data)
            
            logger.info(f'Classification complete: {result.category}/{result.subcategory} ({result.confidence})')
            
            # Publish event
            await self._publish_event(ticket, result, tokens_used)
            
            # Cache result (optional)
            await self._cache_result(ticket, result)
            
            return result
            
        except Exception as e:
            logger.error(f'Error classifying ticket: {str(e)}')
            raise
    
    async def _publish_event(
        self,
        ticket: Ticket,
        result: ClassificationResult,
        tokens_used: int
    ) -> None:
        """Publish classification complete event"""
        try:
            event = AgentEvent(
                event_type='ticket_classified',
                ticket_id=ticket.ticket_id or 'unknown',
                agent_name=self.agent_name,
                data={
                    'category': result.category,
                    'subcategory': result.subcategory,
                    'confidence': result.confidence,
                    'tokens_used': tokens_used
                }
            )
            
            await self.dapr.publish_event(
                settings.PUBSUB_NAME,
                settings.PUBSUB_TOPIC,
                event.model_dump(mode='json')
            )
            
            logger.info('Classification event published')
            
        except Exception as e:
            logger.error(f'Error publishing event: {str(e)}')
            # Don't fail the classification if event publishing fails
    
    async def _cache_result(
        self,
        ticket: Ticket,
        result: ClassificationResult
    ) -> None:
        """Cache classification result in state store"""
        try:
            cache_key = f'classification_cache:{ticket.customer_id}:{ticket.title[:50]}'
            
            await self.dapr.save_state(
                settings.STATE_STORE_NAME,
                cache_key,
                result.model_dump(mode='json')
            )
            
            logger.info('Classification result cached')
            
        except Exception as e:
            logger.error(f'Error caching result: {str(e)}')
            # Don't fail the classification if caching fails
