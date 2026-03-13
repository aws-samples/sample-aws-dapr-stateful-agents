# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Pydantic models for ticket analysis system
"""
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field

# ============================================================================
# Ticket Models
# ============================================================================

class Ticket(BaseModel):
    """Support ticket submitted by customer"""
    ticket_id: Optional[str] = None
    customer_id: str
    customer_email: str
    title: str
    description: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Optional[Dict[str, Any]] = None

# ============================================================================
# Agent Result Models
# ============================================================================

class ClassificationResult(BaseModel):
    """Result from Classification Agent"""
    category: Literal['billing', 'technical', 'feature', 'bug']
    subcategory: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: Optional[str] = None

class SentimentResult(BaseModel):
    """Result from Sentiment Agent"""
    emotion: Literal['angry', 'frustrated', 'neutral', 'satisfied', 'happy']
    score: float = Field(ge=-1.0, le=1.0)
    urgency: Literal['LOW', 'MEDIUM', 'HIGH']
    reasoning: Optional[str] = None

class ResolutionResult(BaseModel):
    """Result from Resolution Agent"""
    suggested_steps: List[str]
    assign_to: str
    estimated_time: str
    escalation_required: bool
    reasoning: Optional[str] = None

# ============================================================================
# Aggregated Analysis
# ============================================================================

class TicketAnalysis(BaseModel):
    """Complete ticket analysis from all agents"""
    ticket_id: str
    ticket: Ticket
    classification: ClassificationResult
    sentiment: SentimentResult
    resolution: ResolutionResult
    priority: Literal['P1', 'P2', 'P3', 'P4']
    customer_context: Optional[Dict[str, Any]] = None
    processing_time_ms: Optional[int] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ============================================================================
# Customer History
# ============================================================================

class CustomerHistory(BaseModel):
    """Customer history and context"""
    customer_id: str
    previous_tickets: List[str] = []
    sentiment_trend: List[float] = []
    account_type: Optional[str] = None
    churn_risk: Optional[Literal['LOW', 'MEDIUM', 'HIGH']] = None
    total_tickets: int = 0
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ============================================================================
# Agent Events
# ============================================================================

class AgentEvent(BaseModel):
    """Event published by agents"""
    event_type: str
    ticket_id: str
    agent_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data: Dict[str, Any] = {}

# ============================================================================
# State Models
# ============================================================================

class TicketState(BaseModel):
    """State stored for ticket processing"""
    ticket_id: str
    ticket: Ticket
    classification: Optional[ClassificationResult] = None
    sentiment: Optional[SentimentResult] = None
    resolution: Optional[ResolutionResult] = None
    status: Literal['pending', 'classifying', 'analyzing', 'resolving', 'complete', 'failed']
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ttl: Optional[int] = None  # Unix timestamp for DynamoDB TTL
