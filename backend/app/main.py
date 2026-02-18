"""
FastAPI main application
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.core.rag_engine_v2 import EnhancedRAGEngine
from app.api.v1 import query, retrieve, health, metrics
from app.utils.logger import get_logger

logger = get_logger()

# Global RAG engine instance
rag_engine = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown"""
    # Startup
    global rag_engine
    logger.info("🚀 Starting Receipt RAG System...")
    
    try:
        rag_engine = EnhancedRAGEngine()
        logger.info("✅ RAG engine initialized successfully")
    except Exception as e:
        logger.error(f"❌ Failed to initialize RAG engine: {e}")
        rag_engine = None
    
    yield
    
    # Shutdown
    logger.info("👋 Shutting down Receipt RAG System...")

# Create FastAPI app
app = FastAPI(
    title="Receipt RAG API",
    description="RAG system for receipt understanding with Donut + FAISS + Ollama",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix=settings.API_PREFIX)
app.include_router(query.router, prefix=settings.API_PREFIX)
app.include_router(retrieve.router, prefix=settings.API_PREFIX)
app.include_router(metrics.router, prefix=settings.API_PREFIX)

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Receipt RAG API",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "docs": "/docs",
            "health": f"{settings.API_PREFIX}/health",
            "query": f"{settings.API_PREFIX}/query",
            "query_stream": f"{settings.API_PREFIX}/query/stream",
            "retrieve": f"{settings.API_PREFIX}/retrieve",
            "metrics": f"{settings.API_PREFIX}/metrics",
        }
    }

if __name__ == "__main__":
    import uvicorn
    
    logger.info("="*70)
    logger.info("🚀 Receipt RAG Server")
    logger.info("="*70)
    logger.info(f"📝 API docs: http://{settings.API_HOST}:{settings.API_PORT}/docs")
    logger.info(f"🔗 Base URL: http://{settings.API_HOST}:{settings.API_PORT}")
    logger.info("="*70)
    
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )