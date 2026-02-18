"""
Retrieval API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from app.models.schemas import RetrieveRequest, RetrieveResponse, ErrorResponse
from app.core.rag_engine import RAGEngine
from app.utils.logger import get_logger

logger = get_logger()
router = APIRouter(prefix="/retrieve", tags=["Retrieve"])

# Dependency to get RAG engine
def get_rag_engine():
    """Dependency to inject RAG engine"""
    from app.main import rag_engine
    if rag_engine is None:
        raise HTTPException(status_code=503, detail="RAG engine not initialized")
    return rag_engine

@router.post("/", response_model=RetrieveResponse, responses={500: {"model": ErrorResponse}})
async def retrieve_receipts(
    request: RetrieveRequest,
    rag: RAGEngine = Depends(get_rag_engine)
):
    """
    Retrieval only (no answer generation)
    
    Retrieve relevant receipts without generating an answer.
    Useful for exploring the dataset or testing retrieval quality.
    
    - **query**: Search query
    - **top_k**: Number of results to return (default: 5)
    
    Example:
    ```json
    {
        "query": "burger",
        "top_k": 3
    }
    ```
    """
    logger.info(f"Received retrieval request: '{request.query}'")
    
    try:
        results = rag.retrieve_only(query=request.query, top_k=request.top_k)
        
        return RetrieveResponse(
            query=request.query,
            results=results,
            num_retrieved=len(results)
        )
        
    except Exception as e:
        logger.error(f"Retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))