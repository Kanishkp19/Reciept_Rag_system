"""
Metrics API endpoints — expose live evaluation stats.
"""
from fastapi import APIRouter
from app.core.metrics_tracker import get_metrics_tracker
from app.utils.logger import get_logger

logger = get_logger()
router = APIRouter(prefix="/metrics", tags=["Metrics"])


@router.get("/")
async def get_metrics():
    """
    Return aggregated RAG evaluation metrics.

    Includes:
    - total_queries, avg_latency_ms, avg_confidence
    - cache_hit_rate, structured_bypass_rate
    - route_breakdown (DIRECT_LOOKUP / STRUCTURED_SEARCH / SEMANTIC_RAG)
    - precision_proxy_at_k (% queries with confidence >= 0.7)
    - hallucination_risk_rate
    """
    tracker = get_metrics_tracker()
    return {
        "status": "ok",
        "metrics": tracker.get_summary(),
        "cache_stats": _get_cache_stats(),
    }


@router.get("/recent")
async def get_recent_queries(n: int = 20):
    """Return the last N query records (default 20)."""
    tracker = get_metrics_tracker()
    return {
        "status": "ok",
        "queries": tracker.get_recent_queries(n),
    }


@router.post("/reset")
async def reset_metrics():
    """Reset all metrics counters."""
    tracker = get_metrics_tracker()
    tracker.reset()
    logger.info("Metrics reset via API")
    return {"status": "ok", "message": "Metrics reset successfully"}


def _get_cache_stats() -> dict:
    """Pull cache stats from the RAG engine's QueryCache."""
    try:
        from app.main import rag_engine
        if rag_engine and hasattr(rag_engine, "cache"):
            return rag_engine.cache.get_stats()
    except Exception:
        pass
    return {}
