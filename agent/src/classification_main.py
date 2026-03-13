# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Classification Agent - Standalone FastAPI Service
"""
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pythonjsonlogger import jsonlogger
from .classification_agent import ClassificationAgent
from .models import Ticket, ClassificationResult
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
classification_agent: ClassificationAgent = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app"""
    global classification_agent
    logger.info('Starting Classification Agent Service')
    classification_agent = ClassificationAgent()
    yield
    logger.info('Shutting down Classification Agent Service')

# Create FastAPI app
app = FastAPI(
    title='Classification Agent',
    description='Categorizes support tickets using AI',
    version='1.0.0',
    lifespan=lifespan
)

@app.get('/health')
async def health_check():
    """Health check endpoint"""
    return {
        'status': 'healthy',
        'service': 'classification-agent',
        'version': '1.0.0'
    }

@app.get('/dapr/subscribe')
async def dapr_subscribe():
    """Dapr pub/sub subscription endpoint"""
    return [
        {
            'pubsubname': settings.PUBSUB_NAME,
            'topic': 'ticket-submitted',
            'route': '/events/ticket-submitted'
        }
    ]

@app.post('/classify', response_model=ClassificationResult)
async def classify_ticket(ticket: Ticket):
    """
    Classify a support ticket
    
    Args:
        ticket: Ticket to classify
        
    Returns:
        ClassificationResult with category, subcategory, and confidence
    """
    try:
        logger.info(f'Received classification request for ticket: {ticket.ticket_id}')
        
        # Classify ticket
        result = await classification_agent.classify(ticket)
        
        logger.info(f'Classification complete: {result.category}/{result.subcategory}')
        return result
        
    except Exception as e:
        logger.error(f'Error classifying ticket: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/events/ticket-submitted')
async def handle_ticket_submitted(event: dict):
    """Handle ticket submitted events"""
    try:
        logger.info(f'Received ticket-submitted event: {event.get("id", "unknown")}')
        
        # Extract ticket data from event
        data = event.get('data', {})
        ticket = Ticket(**data)
        
        # Check if already processed (idempotency)
        from .dapr_client import DaprClient
        dapr = DaprClient()
        
        state_key = f'classification:{ticket.ticket_id}'
        existing_result = await dapr.get_state(settings.STATE_STORE_NAME, state_key)
        
        if existing_result:
            logger.info(f'Ticket {ticket.ticket_id} already classified, skipping')
            return {'status': 'SUCCESS'}
        
        # Classify ticket
        result = await classification_agent.classify(ticket)
        
        # Save result to state
        await dapr.save_state(
            settings.STATE_STORE_NAME,
            state_key,
            result.model_dump(mode='json')
        )
        
        # Publish ticket-classified event
        await dapr.publish_event(
            settings.PUBSUB_NAME,
            'ticket-classified',
            {
                'ticket_id': ticket.ticket_id,
                'ticket': ticket.model_dump(mode='json'),
                'classification': result.model_dump(mode='json')
            }
        )
        
        logger.info(f'Event-driven classification complete: {result.category}')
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
        'classification_main:app',
        host='0.0.0.0',
        port=settings.APP_PORT,
        log_level=settings.LOG_LEVEL.lower()
    )
