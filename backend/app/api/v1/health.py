"""
Health check endpoints
"""
from fastapi import APIRouter, Depends
from app.models.schemas import HealthResponse
from app.core.rag_engine import RAGEngine

router = APIRouter(prefix="/health", tags=["Health"])

# Dependency to get RAG engine
def get_rag_engine():
    """Dependency to inject RAG engine"""
    from app.main import rag_engine
    return rag_engine

@router.get("/", response_model=HealthResponse)
async def health_check(rag: RAGEngine = Depends(get_rag_engine)):
    """
    System health check
    
    Returns the health status of all RAG components:
    - Retriever (FAISS, embeddings)
    - Generator (Ollama LLM)
    """
    if rag is None:
        return HealthResponse(
            status="initializing",
            retriever=None,
            generator=None
        )
    
    health = rag.get_health()
    return HealthResponse(**health)

@router.get("/ready")
async def readiness_check(rag: RAGEngine = Depends(get_rag_engine)):
    """
    Readiness check for load balancers
    
    Returns 200 if system is ready to accept requests.
    """
    if rag is None:
        return {"ready": False, "message": "System initializing"}
    
    health = rag.get_health()
    
    if health['status'] == 'healthy':
        return {"ready": True}
    else:
        return {"ready": False, "message": health.get('error', 'System unhealthy')}

@router.get("/live")
async def liveness_check():
    """
    Liveness check for container orchestration
    
    Returns 200 if the service is alive.
    """
    return {"alive": True}