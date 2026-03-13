# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Resolution Agent - Suggests solutions and team assignment
"""
import json
import logging
from .models import Ticket, ClassificationResult, SentimentResult, ResolutionResult, AgentEvent
from .bedrock_client import BedrockClient
from .dapr_client import DaprClient
from .config import settings

logger = logging.getLogger(__name__)

class ResolutionAgent:
    def __init__(self):
        self.bedrock = BedrockClient()
        self.dapr = DaprClient()
        self.agent_name = 'resolution-agent'
    
    def _build_resolution_prompt(
        self,
        ticket: Ticket,
        classification: ClassificationResult,
        sentiment: SentimentResult
    ) -> str:
        """Build prompt for resolution suggestions
        
        NOTE: This sample sends raw ticket data to Amazon Bedrock without PII filtering.
        For production, use Amazon Bedrock Guardrails for PII redaction.
        See: https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html
        """
        return f"""Suggest resolution steps for this support ticket.

Ticket Title: {ticket.title}
Ticket Description: {ticket.description}

Classification: {classification.category} - {classification.subcategory}
Sentiment: {sentiment.emotion} (score: {sentiment.score}, urgency: {sentiment.urgency})

Provide:
- Suggested resolution steps (3-5 steps)
- Team to assign (Tier 1 Support, Tier 2 Support, Senior Team, Engineering)
- Estimated time (15min, 1hr, 4hr, 1day, 3days)
- Whether escalation is required (true/false)

Respond with ONLY a JSON object in this exact format:
{{
    "suggested_steps": [
        "Check customer rate limit tier",
        "Review API usage last 24 hours",
        "Temporarily increase limit",
        "Schedule upgrade discussion"
    ],
    "assign_to": "API Support - Senior Team",
    "estimated_time": "1 hour",
    "escalation_required": true,
    "reasoning": "High urgency technical issue affecting revenue"
}}"""
    
    def _get_system_prompt(self) -> str:
        """Get system prompt for resolution"""
        return """You are a support resolution expert.
Suggest practical, actionable solutions for support tickets.
Consider the classification and sentiment when making recommendations.
Always respond with valid JSON only, no additional text."""
    
    async def suggest(
        self,
        ticket: Ticket,
        classification: ClassificationResult,
        sentiment: SentimentResult
    ) -> ResolutionResult:
        """
        Suggest resolution for a support ticket
        
        Args:
            ticket: The ticket to resolve
            classification: Classification result
            sentiment: Sentiment analysis result
            
        Returns:
            ResolutionResult with suggested steps and assignment
        """
        try:
            logger.info(f'Suggesting resolution for ticket: {ticket.ticket_id}')
            
            # Build prompt with context
            prompt = self._build_resolution_prompt(ticket, classification, sentiment)
            system_prompt = self._get_system_prompt()
            
            # Call Bedrock
            response_text, tokens_used = self.bedrock.invoke_model(
                prompt=prompt,
                system_prompt=system_prompt,
                max_tokens=800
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
            result = ResolutionResult(**result_data)
            
            logger.info(f'Resolution suggested: {len(result.suggested_steps)} steps, assign to {result.assign_to}')
            
            # Publish event
            await self._publish_event(ticket, result, tokens_used)
            
            return result
            
        except Exception as e:
            logger.error(f'Error suggesting resolution: {str(e)}')
            raise
    
    async def _publish_event(
        self,
        ticket: Ticket,
        result: ResolutionResult,
        tokens_used: int
    ) -> None:
        """Publish resolution ready event"""
        try:
            event = AgentEvent(
                event_type='resolution_ready',
                ticket_id=ticket.ticket_id or 'unknown',
                agent_name=self.agent_name,
                data={
                    'steps_count': len(result.suggested_steps),
                    'assign_to': result.assign_to,
                    'estimated_time': result.estimated_time,
                    'escalation_required': result.escalation_required,
                    'tokens_used': tokens_used
                }
            )
            
            await self.dapr.publish_event(
                settings.PUBSUB_NAME,
                settings.PUBSUB_TOPIC,
                event.model_dump(mode='json')
            )
            
            logger.info('Resolution event published')
            
        except Exception as e:
            logger.error(f'Error publishing event: {str(e)}')
            # Don't fail the resolution if event publishing fails
