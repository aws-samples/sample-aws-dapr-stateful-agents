# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Coordinator Agent - Orchestrates multi-agent workflow
"""
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from .models import (
    Ticket, TicketAnalysis, TicketState, CustomerHistory,
    ClassificationResult, SentimentResult, ResolutionResult
)
from .dapr_client import DaprClient
from .config import settings

logger = logging.getLogger(__name__)

class CoordinatorAgent:
    def __init__(self):
        self.dapr = DaprClient()
    
    def _generate_ticket_id(self) -> str:
        """Generate unique ticket ID"""
        timestamp = int(time.time() * 1000)
        return f'ticket-{timestamp}'
    
    def _calculate_priority(
        self,
        sentiment: SentimentResult,
        classification: ClassificationResult
    ) -> str:
        """Calculate ticket priority based on sentiment and classification"""
        # P1: High urgency + negative sentiment
        if sentiment.urgency == 'HIGH' and sentiment.score < -0.5:
            return 'P1'
        
        # P2: High urgency or very negative sentiment
        if sentiment.urgency == 'HIGH' or sentiment.score < -0.7:
            return 'P2'
        
        # P3: Medium urgency
        if sentiment.urgency == 'MEDIUM':
            return 'P3'
        
        # P4: Low urgency
        return 'P4'
    
    async def _load_customer_history(self, customer_id: str) -> Optional[CustomerHistory]:
        """Load customer history from state"""
        try:
            history_key = f'customer_history:{customer_id}'
            history_data = await self.dapr.get_state(settings.STATE_STORE_NAME, history_key)
            
            if history_data:
                return CustomerHistory(**history_data)
            
            # Create new history
            return CustomerHistory(customer_id=customer_id)
            
        except Exception as e:
            logger.error(f'Error loading customer history: {str(e)}')
            return CustomerHistory(customer_id=customer_id)
    
    async def _update_customer_history(
        self,
        customer_id: str,
        ticket_id: str,
        sentiment_score: float
    ) -> None:
        """Update customer history with new ticket"""
        try:
            history = await self._load_customer_history(customer_id)
            
            # Update history
            history.previous_tickets.append(ticket_id)
            history.sentiment_trend.append(sentiment_score)
            history.total_tickets += 1
            history.last_updated = datetime.now(timezone.utc)
            
            # Calculate churn risk based on sentiment trend
            if len(history.sentiment_trend) >= 3:
                recent_avg = sum(history.sentiment_trend[-3:]) / 3
                if recent_avg < -0.5:
                    history.churn_risk = 'HIGH'
                elif recent_avg < 0:
                    history.churn_risk = 'MEDIUM'
                else:
                    history.churn_risk = 'LOW'
            
            # Save updated history
            history_key = f'customer_history:{customer_id}'
            await self.dapr.save_state(
                settings.STATE_STORE_NAME,
                history_key,
                history.model_dump(mode='json')
            )
            
            logger.info(f'Customer history updated for {customer_id}')
            
        except Exception as e:
            logger.error(f'Error updating customer history: {str(e)}')
    
    async def _save_ticket_state(self, state: TicketState) -> None:
        """Save ticket processing state"""
        try:
            state_key = f'ticket_state:{state.ticket_id}'
            state.updated_at = datetime.now(timezone.utc)
            
            # Set TTL for 7 days
            state.ttl = int((datetime.now(timezone.utc) + timedelta(days=7)).timestamp())
            
            await self.dapr.save_state(
                settings.STATE_STORE_NAME,
                state_key,
                state.model_dump(mode='json')
            )
            
            logger.info(f'Ticket state saved: {state.ticket_id} - {state.status}')
            
        except Exception as e:
            logger.error(f'Error saving ticket state: {str(e)}')
    
    async def process_ticket(self, ticket: Ticket) -> TicketAnalysis:
        """
        Process ticket through all agents (sequential coordination)
        
        Args:
            ticket: The ticket to process
            
        Returns:
            TicketAnalysis with results from all agents
        """
        start_time = time.time()
        
        try:
            # Generate ticket ID if not provided
            if not ticket.ticket_id:
                ticket.ticket_id = self._generate_ticket_id()
            
            logger.info(f'Processing ticket: {ticket.ticket_id}')
            
            # Initialize ticket state
            state = TicketState(
                ticket_id=ticket.ticket_id,
                ticket=ticket,
                status='pending'
            )
            await self._save_ticket_state(state)
            
            # Load customer history
            customer_history = await self._load_customer_history(ticket.customer_id)
            
            # Step 1: Classification (2s)
            logger.info('Step 1: Classifying ticket...')
            state.status = 'classifying'
            await self._save_ticket_state(state)
            
            classification_data = await self.dapr.invoke_method(
                'classification-agent',
                'classify',
                ticket.model_dump(mode='json')
            )
            classification = ClassificationResult(**classification_data)
            state.classification = classification
            
            # Step 2: Sentiment Analysis (2s)
            logger.info('Step 2: Analyzing sentiment...')
            state.status = 'analyzing'
            await self._save_ticket_state(state)
            
            sentiment_data = await self.dapr.invoke_method(
                'sentiment-agent',
                'analyze',
                ticket.model_dump(mode='json')
            )
            sentiment = SentimentResult(**sentiment_data)
            state.sentiment = sentiment
            
            # Step 3: Resolution Suggestion (3s)
            logger.info('Step 3: Suggesting resolution...')
            state.status = 'resolving'
            await self._save_ticket_state(state)
            
            resolution_data = await self.dapr.invoke_method(
                'resolution-agent',
                'suggest',
                {
                    'ticket': ticket.model_dump(mode='json'),
                    'classification': classification.model_dump(mode='json'),
                    'sentiment': sentiment.model_dump(mode='json')
                }
            )
            resolution = ResolutionResult(**resolution_data)
            state.resolution = resolution
            
            # Calculate priority
            priority = self._calculate_priority(sentiment, classification)
            
            # Update customer history
            await self._update_customer_history(
                ticket.customer_id,
                ticket.ticket_id,
                sentiment.score
            )
            
            # Create final analysis
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            analysis = TicketAnalysis(
                ticket_id=ticket.ticket_id,
                ticket=ticket,
                classification=classification,
                sentiment=sentiment,
                resolution=resolution,
                priority=priority,
                customer_context={
                    'previous_tickets': len(customer_history.previous_tickets),
                    'sentiment_trend': customer_history.sentiment_trend[-5:],
                    'account_type': customer_history.account_type,
                    'churn_risk': customer_history.churn_risk,
                    'total_tickets': customer_history.total_tickets
                },
                processing_time_ms=processing_time_ms
            )
            
            # Mark as complete
            state.status = 'complete'
            await self._save_ticket_state(state)
            
            logger.info(f'Ticket processing complete: {ticket.ticket_id} ({processing_time_ms}ms)')
            
            return analysis
            
        except Exception as e:
            logger.error(f'Error processing ticket: {str(e)}')
            
            # Mark as failed
            if 'state' in locals():
                state.status = 'failed'
                await self._save_ticket_state(state)
            
            raise
