# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Sentiment Agent - Standalone FastAPI Service
"""
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pythonjsonlogger import jsonlogger
from .sentiment_agent import SentimentAgent
from .models import Ticket, SentimentResult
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
sentiment_agent: SentimentAgent = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app"""
    global sentiment_agent
    logger.info('Starting Sentiment Agent Service')
    sentiment_agent = SentimentAgent()
    yield
    logger.info('Shutting down Sentiment Agent Service')

# Create FastAPI app
app = FastAPI(
    title='Sentiment Agent',
    description='Analyzes customer emotion and urgency in support tickets',
    version='1.0.0',
    lifespan=lifespan
)

@app.get('/health')
async def health_check():
    """Health check endpoint"""
    return {
        'status': 'healthy',
        'service': 'sentiment-agent',
        'version': '1.0.0'
    }

@app.get('/dapr/subscribe')
async def dapr_subscribe():
    """Dapr pub/sub subscription endpoint"""
    return [
        {
            'pubsubname': settings.PUBSUB_NAME,
            'topic': 'ticket-classified',
            'route': '/events/ticket-classified'
        }
    ]

@app.post('/analyze', response_model=SentimentResult)
async def analyze_sentiment(ticket: Ticket):
    """
    Analyze sentiment of a support ticket
    
    Args:
        ticket: Ticket to analyze
        
    Returns:
        SentimentResult with emotion, score, and urgency
    """
    try:
        logger.info(f'Received sentiment analysis request for ticket: {ticket.ticket_id}')
        
        # Analyze sentiment
        result = await sentiment_agent.analyze(ticket)
        
        logger.info(f'Sentiment analysis complete: {result.emotion} ({result.score})')
        return result
        
    except Exception as e:
        logger.error(f'Error analyzing sentiment: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/events/ticket-classified')
async def handle_ticket_classified(event: dict):
    """Handle ticket classified events"""
    try:
        logger.info(f'Received ticket-classified event: {event.get("id", "unknown")}')
        
        # Extract data from event
        data = event.get('data', {})
        ticket_data = data.get('ticket', {})
        ticket = Ticket(**ticket_data)
        classification_data = data.get('classification', {})
        
        # Check if already processed (idempotency)
        from .dapr_client import DaprClient
        dapr = DaprClient()
        
        state_key = f'sentiment:{ticket.ticket_id}'
        existing_result = await dapr.get_state(settings.STATE_STORE_NAME, state_key)
        
        if existing_result:
            logger.info(f'Ticket {ticket.ticket_id} sentiment already analyzed, skipping')
            return {'status': 'SUCCESS'}
        
        # Analyze sentiment
        result = await sentiment_agent.analyze(ticket)
        
        # Save result to state
        await dapr.save_state(
            settings.STATE_STORE_NAME,
            state_key,
            result.model_dump(mode='json')
        )
        
        # Publish sentiment-analyzed event
        await dapr.publish_event(
            settings.PUBSUB_NAME,
            'sentiment-analyzed',
            {
                'ticket_id': ticket.ticket_id,
                'ticket': ticket.model_dump(mode='json'),
                'classification': classification_data,
                'sentiment': result.model_dump(mode='json')
            }
        )
        
        logger.info(f'Event-driven sentiment analysis complete: {result.emotion}')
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
        'sentiment_main:app',
        host='0.0.0.0',
        port=settings.APP_PORT,
        log_level=settings.LOG_LEVEL.lower()
    )
