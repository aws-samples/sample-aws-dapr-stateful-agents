# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
FastAPI Server - Main entry point for agent application
"""
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pythonjsonlogger import jsonlogger
from .coordinator_agent import CoordinatorAgent
from .models import Ticket, TicketAnalysis, ClassificationResult, SentimentResult, ResolutionResult
from .config import settings

# Configure JSON logging
log_handler = logging.StreamHandler(sys.stdout)
formatter = jsonlogger.JsonFormatter(
    '%(asctime)s %(name)s %(levelname)s %(message)s'
)
log_handler.setFormatter(formatter)
logger = logging.getLogger()
logger.addHandler(log_handler)
logger.setLevel(settings.LOG_LEVEL)

# Global coordinator instance
coordinator: CoordinatorAgent = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app"""
    global coordinator
    logger.info(f'Starting {settings.APP_NAME}')
    coordinator = CoordinatorAgent()
    yield
    logger.info(f'Shutting down {settings.APP_NAME}')

# Create FastAPI app
app = FastAPI(
    title='Dapr Ticket Analysis Agent',
    description='Multi-agent system for support ticket analysis',
    version='1.0.0',
    lifespan=lifespan
)

@app.get('/health')
async def health_check():
    """Health check endpoint"""
    return {
        'status': 'healthy',
        'app': settings.APP_NAME,
        'version': '1.0.0'
    }

@app.get('/dapr/config')
async def dapr_config():
    """Dapr actor configuration endpoint"""
    return {
        'entities': ['TicketCoordinator'],
        'actorIdleTimeout': f'{settings.ACTOR_IDLE_TIMEOUT_MINUTES}m',
        'actorScanInterval': '30s',
        'drainOngoingCallTimeout': '30s',
        'drainRebalancedActors': True
    }

@app.get('/dapr/subscribe')
async def dapr_subscribe():
    """Dapr pub/sub subscription endpoint"""
    return [
        {
            'pubsubname': settings.PUBSUB_NAME,
            'topic': 'resolution-ready',
            'route': '/events/resolution-ready'
        }
    ]

@app.post('/events')
async def handle_event(event: dict):
    """Handle pub/sub events"""
    try:
        logger.info(f'Received event: {event.get("type", "unknown")}')
        # Process event if needed
        return {'status': 'SUCCESS'}
    except Exception as e:
        logger.error(f'Error handling event: {str(e)}')
        return {'status': 'RETRY'}

@app.post('/events/resolution-ready')
async def handle_resolution_ready(event: dict):
    """Handle resolution-ready events and finalize ticket analysis"""
    try:
        logger.info(f'Received resolution-ready event: {event.get("id", "unknown")}')
        
        # Extract all data from event
        data = event.get('data', {})
        ticket = Ticket(**data.get('ticket', {}))
        classification = ClassificationResult(**data.get('classification', {}))
        sentiment = SentimentResult(**data.get('sentiment', {}))
        resolution = ResolutionResult(**data.get('resolution', {}))
        
        # Calculate priority
        def calculate_priority(sentiment_result, classification_result):
            if sentiment_result.urgency == 'HIGH' and sentiment_result.score < -0.5:
                return 'P1'
            if sentiment_result.urgency == 'HIGH' or sentiment_result.score < -0.7:
                return 'P2'
            if sentiment_result.urgency == 'MEDIUM':
                return 'P3'
            return 'P4'
        
        priority = calculate_priority(sentiment, classification)
        
        # Create final analysis
        from .models import TicketAnalysis
        analysis = TicketAnalysis(
            ticket_id=ticket.ticket_id,
            ticket=ticket,
            classification=classification,
            sentiment=sentiment,
            resolution=resolution,
            priority=priority,
            customer_context={},
            processing_time_ms=0  # Event-driven, no single processing time
        )
        
        # Save final analysis to state
        from .dapr_client import DaprClient
        dapr = DaprClient()
        
        analysis_key = f'ticket_analysis:{ticket.ticket_id}'
        await dapr.save_state(
            settings.STATE_STORE_NAME,
            analysis_key,
            analysis.model_dump(mode='json')
        )
        
        logger.info(f'Event-driven ticket analysis complete: {ticket.ticket_id} - {priority}')
        return {'status': 'SUCCESS'}
        
    except Exception as e:
        logger.error(f'Error handling resolution-ready event: {str(e)}')
        return {'status': 'RETRY'}

@app.post('/tickets/async', response_model=dict)
async def submit_ticket_async(ticket: Ticket):
    """
    Submit a support ticket for asynchronous event-driven analysis
    
    This endpoint publishes a ticket-submitted event and returns immediately.
    The ticket will be processed asynchronously through the event pipeline.
    
    Use GET /tickets/{ticket_id} to check the status.
    """
    try:
        logger.info(f'Received async ticket from customer_id={ticket.customer_id}')
        
        # Generate ticket ID if not provided
        if not ticket.ticket_id:
            import time
            ticket.ticket_id = f'ticket-{int(time.time() * 1000)}'
        
        # Publish ticket-submitted event
        from .dapr_client import DaprClient
        dapr = DaprClient()
        
        await dapr.publish_event(
            settings.PUBSUB_NAME,
            'ticket-submitted',
            ticket.model_dump(mode='json')
        )
        
        logger.info(f'Published ticket-submitted event for {ticket.ticket_id}')
        
        return {
            'ticket_id': ticket.ticket_id,
            'status': 'processing',
            'message': 'Ticket submitted for asynchronous processing'
        }
        
    except Exception as e:
        logger.error(f'Error submitting async ticket: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/tickets', response_model=TicketAnalysis)
async def submit_ticket(ticket: Ticket):
    """
    Submit a support ticket for analysis
    
    This endpoint processes the ticket through all agents:
    1. Classification Agent - categorizes the ticket
    2. Sentiment Agent - analyzes emotion and urgency
    3. Resolution Agent - suggests solutions
    
    Returns complete analysis with priority and customer context.
    """
    try:
        logger.info(f'Received ticket from customer_id={ticket.customer_id}')
        
        # Process ticket through coordinator
        analysis = await coordinator.process_ticket(ticket)
        
        return analysis
        
    except Exception as e:
        logger.error(f'Error processing ticket: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/actors/{actor_type}/{actor_id}/method/{method_name}')
async def invoke_actor_method(actor_type: str, actor_id: str, method_name: str, request_body: dict = None):
    """
    Dapr actor method invocation endpoint
    
    Handles actor method calls from Dapr runtime.
    """
    try:
        logger.info(f'Actor method invoked: {actor_type}/{actor_id}/{method_name}')
        
        if actor_type != 'TicketCoordinator':
            raise HTTPException(status_code=404, detail=f'Unknown actor type: {actor_type}')
        
        if method_name == 'processTicket':
            # Extract ticket data from request body
            ticket_data = request_body or {}
            ticket = Ticket(**ticket_data)
            
            # Process ticket through coordinator
            analysis = await coordinator.process_ticket(ticket)
            
            return analysis.model_dump(mode='json')
        
        else:
            raise HTTPException(status_code=404, detail=f'Unknown method: {method_name}')
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error invoking actor method: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/actors/{actor_type}/{actor_id}')
async def actor_activation(actor_type: str, actor_id: str):
    """
    Dapr actor activation callback (OnActivate)
    
    Called when an actor is activated by Dapr runtime.
    """
    logger.info(f'Actor activated: {actor_type}/{actor_id}')
    
    if actor_type != 'TicketCoordinator':
        raise HTTPException(status_code=404, detail=f'Unknown actor type: {actor_type}')
    
    try:
        # Load actor state from Dapr if exists
        from .dapr_client import DaprClient
        dapr = DaprClient()
        
        state_key = f'ticket_state:{actor_id}'
        state_data = await dapr.get_state(settings.STATE_STORE_NAME, state_key)
        
        if state_data:
            logger.info(f'Loaded existing state for actor {actor_id}')
        else:
            logger.info(f'No existing state for actor {actor_id}')
        
        return {'status': 'activated'}
        
    except Exception as e:
        logger.error(f'Error activating actor: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.delete('/actors/{actor_type}/{actor_id}')
async def actor_deactivation(actor_type: str, actor_id: str):
    """
    Dapr actor deactivation callback (OnDeactivate)
    
    Called when an actor is deactivated by Dapr runtime.
    """
    logger.info(f'Actor deactivated: {actor_type}/{actor_id}')
    
    if actor_type != 'TicketCoordinator':
        raise HTTPException(status_code=404, detail=f'Unknown actor type: {actor_type}')
    
    try:
        # State is automatically persisted by Dapr
        logger.info(f'Actor {actor_id} deactivated successfully')
        
        return {'status': 'deactivated'}
        
    except Exception as e:
        logger.error(f'Error deactivating actor: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

async def get_ticket_status(ticket_id: str):
    """Get ticket processing status"""
    try:
        # Load ticket state from Dapr
        from .dapr_client import DaprClient
        dapr = DaprClient()

        # Try ticket_analysis first (event-driven flow)
        analysis_key = f'ticket_analysis:{ticket_id}'
        state_data = await dapr.get_state(settings.STATE_STORE_NAME, analysis_key)

        if state_data:
            return state_data

        # Fall back to ticket_state (synchronous flow)
        state_key = f'ticket_state:{ticket_id}'
        state_data = await dapr.get_state(settings.STATE_STORE_NAME, state_key)

        if not state_data:
            raise HTTPException(status_code=404, detail='Ticket not found')

        return state_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error getting ticket status: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    """Global exception handler"""
    logger.error(f'Unhandled exception: {str(exc)}', exc_info=True)
    return JSONResponse(
        status_code=500,
        content={'detail': 'Internal server error'}
    )

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(
        'main:app',
        host='127.0.0.1',
        port=settings.APP_PORT,
        log_level=settings.LOG_LEVEL.lower()
    )
