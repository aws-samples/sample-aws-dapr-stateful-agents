# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Resolution Agent - Standalone FastAPI Service
"""
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pythonjsonlogger import jsonlogger
from pydantic import BaseModel
from .resolution_agent import ResolutionAgent
from .models import Ticket, ClassificationResult, SentimentResult, ResolutionResult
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

# Global agent instance
resolution_agent: ResolutionAgent = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app"""
    global resolution_agent
    logger.info('Starting Resolution Agent Service')
    resolution_agent = ResolutionAgent()
    yield
    logger.info('Shutting down Resolution Agent Service')

# Create FastAPI app
app = FastAPI(
    title='Resolution Agent',
    description='Suggests solutions and team assignment for support tickets',
    version='1.0.0',
    lifespan=lifespan
)

@app.get('/health')
async def health_check():
    """Health check endpoint"""
    return {
        'status': 'healthy',
        'service': 'resolution-agent',
        'version': '1.0.0'
    }

@app.get('/dapr/subscribe')
async def dapr_subscribe():
    """Dapr pub/sub subscription endpoint"""
    return [
        {
            'pubsubname': settings.PUBSUB_NAME,
            'topic': 'sentiment-analyzed',
            'route': '/events/sentiment-analyzed'
        }
    ]

class ResolutionRequest(BaseModel):
    """Request model for resolution suggestions"""
    ticket: Ticket
    classification: ClassificationResult
    sentiment: SentimentResult

@app.post('/suggest', response_model=ResolutionResult)
async def suggest_resolution(request: ResolutionRequest):
    """
    Suggest resolution for a support ticket
    
    Args:
        request: Contains ticket, classification, and sentiment
        
    Returns:
        ResolutionResult with suggested steps and assignment
    """
    try:
        logger.info(f'Received resolution request for ticket: {request.ticket.ticket_id}')
        
        # Suggest resolution
        result = await resolution_agent.suggest(
            request.ticket,
            request.classification,
            request.sentiment
        )
        
        logger.info(f'Resolution suggested: {len(result.suggested_steps)} steps')
        return result
        
    except Exception as e:
        logger.error(f'Error suggesting resolution: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/events/sentiment-analyzed')
async def handle_sentiment_analyzed(event: dict):
    """Handle sentiment analyzed events"""
    try:
        logger.info(f'Received sentiment-analyzed event: {event.get("id", "unknown")}')
        
        # Extract data from event
        data = event.get('data', {})
        ticket = Ticket(**data.get('ticket', {}))
        classification = ClassificationResult(**data.get('classification', {}))
        sentiment = SentimentResult(**data.get('sentiment', {}))
        
        # Check if already processed (idempotency)
        from .dapr_client import DaprClient
        dapr = DaprClient()
        
        state_key = f'resolution:{ticket.ticket_id}'
        existing_result = await dapr.get_state(settings.STATE_STORE_NAME, state_key)
        
        if existing_result:
            logger.info(f'Ticket {ticket.ticket_id} resolution already suggested, skipping')
            return {'status': 'SUCCESS'}
        
        # Suggest resolution
        result = await resolution_agent.suggest(ticket, classification, sentiment)
        
        # Save result to state
        await dapr.save_state(
            settings.STATE_STORE_NAME,
            state_key,
            result.model_dump(mode='json')
        )
        
        # Publish resolution-ready event
        await dapr.publish_event(
            settings.PUBSUB_NAME,
            'resolution-ready',
            {
                'ticket_id': ticket.ticket_id,
                'ticket': ticket.model_dump(mode='json'),
                'classification': classification.model_dump(mode='json'),
                'sentiment': sentiment.model_dump(mode='json'),
                'resolution': result.model_dump(mode='json')
            }
        )
        
        logger.info(f'Event-driven resolution complete: {result.assign_to}')
        return {'status': 'SUCCESS'}
        
    except Exception as e:
        logger.error(f'Error handling event: {str(e)}')
        return {'status': 'RETRY'}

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
        'resolution_main:app',
        host='0.0.0.0',
        port=settings.APP_PORT,
        log_level=settings.LOG_LEVEL.lower()
    )
