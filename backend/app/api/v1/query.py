"""
Query API endpoints
"""
import json
import time
from typing import List, AsyncIterator
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from app.models.schemas import QueryRequest, QueryResponse, ErrorResponse
from app.core.rag_engine import RAGEngine
from app.core.metrics_tracker import get_metrics_tracker
from app.utils.logger import get_logger

logger = get_logger()
router = APIRouter(prefix="/query", tags=["Query"])

# Dependency to get RAG engine
def get_rag_engine():
    """Dependency to inject RAG engine"""
    from app.main import rag_engine
    if rag_engine is None:
        raise HTTPException(status_code=503, detail="RAG engine not initialized")
    return rag_engine

@router.post("/", response_model=QueryResponse, responses={500: {"model": ErrorResponse}})
async def query_rag(
    request: QueryRequest,
    rag: RAGEngine = Depends(get_rag_engine)
):
    """
    Full RAG query: Retrieval + Generation
    
    This endpoint retrieves relevant receipts and generates a natural language answer.
    
    - **query**: Your question about the receipts
    - **top_k**: Number of receipts to retrieve (default: 5)
    - **retrieve_only**: Set to true to skip answer generation
    
    Example:
    ```json
    {
        "query": "What items cost more than 50000?",
        "top_k": 5,
        "retrieve_only": false
    }
    ```
    """
    logger.info(f"Received query: '{request.query}'")
    
    try:
        result = rag.query(
            question=request.query,
            top_k=request.top_k,
            generate_answer=not request.retrieve_only
        )
        
        return QueryResponse(**result)
        
    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/batch", response_model=List[QueryResponse])
async def query_batch(
    queries: List[str],
    top_k: int = 5,
    rag: RAGEngine = Depends(get_rag_engine)
):
    """
    Batch query processing
    
    Process multiple queries in a single request.
    
    Example:
    ```json
    {
        "queries": [
            "What items cost more than 50000?",
            "Find receipts with burger"
        ],
        "top_k": 5
    }
    ```
    """
    logger.info(f"Received batch query: {len(queries)} queries")
    
    try:
        results = []
        for query in queries:
            result = rag.query(question=query, top_k=top_k, generate_answer=True)
            results.append(QueryResponse(**result))
        
        return results
        
    except Exception as e:
        logger.error(f"Batch query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
async def query_stream(
    request: QueryRequest,
    rag: RAGEngine = Depends(get_rag_engine),
):
    """
    Streaming RAG query — Server-Sent Events (SSE).

    Streams 4 event types:
    - `routing`    — which route was chosen (DIRECT_LOOKUP / STRUCTURED_SEARCH / SEMANTIC_RAG)
    - `retrieving` — list of receipt IDs found
    - `generating` — LLM token chunks (real-time)
    - `done`       — final confidence + evidence

    Usage (curl):
    ```
    curl -N -X POST http://localhost:8000/api/v1/query/stream \\
      -H "Content-Type: application/json" \\
      -d '{"query": "What items cost more than 50000 KRW?", "top_k": 5}'
    ```
    """
    logger.info(f"Streaming query: '{request.query}'")

    async def event_stream():
        import asyncio

        def _sse(event: str, data: dict) -> str:
            return f"event: {event}\ndata: {json.dumps(data)}\n\n"

        try:
            # ── Step 1: Route ──────────────────────────────────────────
            from app.core.query_router import QueryRouter
            router_inst = QueryRouter()
            decision = router_inst.route(request.query)
            yield _sse("routing", {
                "route_type": decision.route_type.value,
                "reason": decision.reason,
                "intent": decision.intent.query_type.value,
            })

            # ── Step 2: Retrieve ───────────────────────────────────────
            result = rag.query(
                question=request.query,
                top_k=request.top_k,
                generate_answer=False,  # retrieval only first
            )
            receipt_ids = [r["receipt_id"] for r in result.get("results", [])]
            yield _sse("retrieving", {
                "receipt_ids": receipt_ids,
                "num_retrieved": len(receipt_ids),
            })

            # ── Step 3: Generate (streaming) ───────────────────────────
            if not request.retrieve_only and receipt_ids:
                # Build context from retrieved receipts
                context_receipts = result.get("results", [])
                full_answer = ""
                for token in rag.generator.generate_stream(request.query, context_receipts):
                    full_answer += token
                    yield _sse("generating", {"token": token})
                    await asyncio.sleep(0)  # yield control to event loop

                # ── Step 4: Done ───────────────────────────────────────
                yield _sse("done", {
                    "answer": full_answer,
                    "confidence": result.get("confidence", 0.0),
                    "num_results": len(receipt_ids),
                    "route_type": decision.route_type.value,
                })
            else:
                yield _sse("done", {
                    "answer": result.get("answer", ""),
                    "confidence": result.get("confidence", 0.0),
                    "num_results": len(receipt_ids),
                    "route_type": decision.route_type.value,
                    "skipped_generation": True,
                })

        except Exception as e:
            logger.error(f"Streaming query failed: {e}")
            yield _sse("error", {"message": str(e)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
