# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Sentiment Agent - Analyzes customer emotion and urgency
"""
import json
import logging
from .models import Ticket, SentimentResult, AgentEvent
from .bedrock_client import BedrockClient
from .dapr_client import DaprClient
from .config import settings

logger = logging.getLogger(__name__)

class SentimentAgent:
    def __init__(self):
        self.bedrock = BedrockClient()
        self.dapr = DaprClient()
        self.agent_name = 'sentiment-agent'
    
    def _build_sentiment_prompt(self, ticket: Ticket) -> str:
        """Build prompt for sentiment analysis
        
        NOTE: This sample sends raw ticket data to Amazon Bedrock without PII filtering.
        For production, use Amazon Bedrock Guardrails for PII redaction.
        See: https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html
        """
        return f"""Analyze the customer emotion and urgency in this support ticket.

Emotions: angry, frustrated, neutral, satisfied, happy
Score: -1.0 (very negative) to +1.0 (very positive)
Urgency: LOW, MEDIUM, HIGH

Ticket Title: {ticket.title}
Ticket Description: {ticket.description}

Respond with ONLY a JSON object in this exact format:
{{
    "emotion": "frustrated",
    "score": -0.7,
    "urgency": "HIGH",
    "reasoning": "Customer uses urgent language and mentions revenue impact"
}}

Ensure score is between -1.0 and 1.0."""
    
    def _get_system_prompt(self) -> str:
        """Get system prompt for sentiment analysis"""
        return """You are a customer sentiment analysis expert.
Analyze the emotional tone and urgency of support tickets.
Always respond with valid JSON only, no additional text."""
    
    async def analyze(self, ticket: Ticket) -> SentimentResult:
        """
        Analyze sentiment of a support ticket
        
        Args:
            ticket: The ticket to analyze
            
        Returns:
            SentimentResult with emotion, score, and urgency
        """
        try:
            logger.info(f'Analyzing sentiment for ticket: {ticket.ticket_id}')
            
            # Build prompt
            prompt = self._build_sentiment_prompt(ticket)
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
            result = SentimentResult(**result_data)
            
            logger.info(f'Sentiment analysis complete: {result.emotion} ({result.score}) - {result.urgency}')
            
            # Publish event
            await self._publish_event(ticket, result, tokens_used)
            
            return result
            
        except Exception as e:
            logger.error(f'Error analyzing sentiment: {str(e)}')
            raise
    
    async def _publish_event(
        self,
        ticket: Ticket,
        result: SentimentResult,
        tokens_used: int
    ) -> None:
        """Publish sentiment analysis complete event"""
        try:
            event = AgentEvent(
                event_type='sentiment_analyzed',
                ticket_id=ticket.ticket_id or 'unknown',
                agent_name=self.agent_name,
                data={
                    'emotion': result.emotion,
                    'score': result.score,
                    'urgency': result.urgency,
                    'tokens_used': tokens_used
                }
            )
            
            await self.dapr.publish_event(
                settings.PUBSUB_NAME,
                settings.PUBSUB_TOPIC,
                event.model_dump(mode='json')
            )
            
            logger.info('Sentiment event published')
            
        except Exception as e:
            logger.error(f'Error publishing event: {str(e)}')
            # Don't fail the analysis if event publishing fails
