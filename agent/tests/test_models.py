# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Unit tests for Pydantic models
"""
import pytest
from datetime import datetime
from pydantic import ValidationError
from src.models import (
    Ticket, ClassificationResult, SentimentResult, ResolutionResult,
    TicketAnalysis, CustomerHistory, AgentEvent, TicketState
)

def test_ticket_model():
    """Test Ticket model validation"""
    ticket = Ticket(
        customer_id='cust-123',
        customer_email='test@example.com',
        title='Test ticket',
        description='Test description'
    )
    assert ticket.customer_id == 'cust-123'
    assert ticket.ticket_id is None

def test_classification_result_validation():
    """Test ClassificationResult validates category"""
    result = ClassificationResult(
        category='technical',
        subcategory='api_error',
        confidence=0.95
    )
    assert result.category == 'technical'
    assert result.confidence == 0.95
    
    # Test invalid category
    with pytest.raises(ValidationError):
        ClassificationResult(
            category='invalid',
            subcategory='test',
            confidence=0.5
        )

def test_classification_confidence_bounds():
    """Test confidence must be between 0 and 1"""
    # Valid confidence
    result = ClassificationResult(
        category='billing',
        subcategory='payment',
        confidence=0.5
    )
    assert result.confidence == 0.5
    
    # Invalid confidence > 1
    with pytest.raises(ValidationError):
        ClassificationResult(
            category='billing',
            subcategory='payment',
            confidence=1.5
        )
    
    # Invalid confidence < 0
    with pytest.raises(ValidationError):
        ClassificationResult(
            category='billing',
            subcategory='payment',
            confidence=-0.5
        )

def test_sentiment_result_validation():
    """Test SentimentResult validates emotion and score"""
    result = SentimentResult(
        emotion='frustrated',
        score=-0.7,
        urgency='HIGH'
    )
    assert result.emotion == 'frustrated'
    assert result.score == -0.7
    assert result.urgency == 'HIGH'
    
    # Test invalid emotion
    with pytest.raises(ValidationError):
        SentimentResult(
            emotion='invalid',
            score=0.5,
            urgency='LOW'
        )

def test_sentiment_score_bounds():
    """Test sentiment score must be between -1 and 1"""
    # Valid score
    result = SentimentResult(
        emotion='neutral',
        score=0.0,
        urgency='MEDIUM'
    )
    assert result.score == 0.0
    
    # Invalid score > 1
    with pytest.raises(ValidationError):
        SentimentResult(
            emotion='happy',
            score=1.5,
            urgency='LOW'
        )

def test_resolution_result():
    """Test ResolutionResult model"""
    result = ResolutionResult(
        suggested_steps=['Step 1', 'Step 2'],
        assign_to='Senior Team',
        estimated_time='1 hour',
        escalation_required=True
    )
    assert len(result.suggested_steps) == 2
    assert result.escalation_required is True

def test_ticket_analysis():
    """Test complete TicketAnalysis model"""
    ticket = Ticket(
        customer_id='cust-123',
        customer_email='test@example.com',
        title='Test',
        description='Test'
    )
    
    classification = ClassificationResult(
        category='technical',
        subcategory='api',
        confidence=0.95
    )
    
    sentiment = SentimentResult(
        emotion='frustrated',
        score=-0.7,
        urgency='HIGH'
    )
    
    resolution = ResolutionResult(
        suggested_steps=['Fix API'],
        assign_to='Engineering',
        estimated_time='2 hours',
        escalation_required=True
    )
    
    analysis = TicketAnalysis(
        ticket_id='ticket-123',
        ticket=ticket,
        classification=classification,
        sentiment=sentiment,
        resolution=resolution,
        priority='P1'
    )
    
    assert analysis.ticket_id == 'ticket-123'
    assert analysis.priority == 'P1'
    assert analysis.classification.category == 'technical'

def test_customer_history():
    """Test CustomerHistory model"""
    history = CustomerHistory(
        customer_id='cust-123',
        previous_tickets=['ticket-1', 'ticket-2'],
        sentiment_trend=[-0.3, -0.5, -0.7],
        account_type='enterprise',
        churn_risk='HIGH',
        total_tickets=3
    )
    assert history.total_tickets == 3
    assert history.churn_risk == 'HIGH'

def test_agent_event():
    """Test AgentEvent model"""
    event = AgentEvent(
        event_type='ticket_classified',
        ticket_id='ticket-123',
        agent_name='classification-agent',
        data={'category': 'technical'}
    )
    assert event.event_type == 'ticket_classified'
    assert event.data['category'] == 'technical'

def test_ticket_state():
    """Test TicketState model"""
    ticket = Ticket(
        customer_id='cust-123',
        customer_email='test@example.com',
        title='Test',
        description='Test'
    )
    
    state = TicketState(
        ticket_id='ticket-123',
        ticket=ticket,
        status='pending'
    )
    assert state.status == 'pending'
    assert state.classification is None
