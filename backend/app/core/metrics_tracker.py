"""
MetricsTracker — Thread-safe, in-memory evaluation metrics for the RAG system.

Tracks per-query:
  - Route type (DIRECT_LOOKUP / STRUCTURED_SEARCH / SEMANTIC_RAG)
  - Latency (ms)
  - Confidence score
  - Cache hit / miss
  - Number of results returned

Exposes aggregated stats:
  - Total queries, avg latency, confidence distribution
  - Structured query bypass rate (% routed away from LLM)
  - Cache hit rate
  - Route breakdown
  - Precision@k proxy (confidence > 0.7 treated as relevant)
"""
import time
import threading
from collections import defaultdict
from typing import Dict, List, Optional
from dataclasses import dataclass, field

from app.utils.logger import get_logger

logger = get_logger()


@dataclass
class QueryRecord:
    """Single query event record."""
    query: str
    route_type: str          # DIRECT_LOOKUP | STRUCTURED_SEARCH | SEMANTIC_RAG
    latency_ms: float
    confidence: float
    cache_hit: bool
    num_results: int
    timestamp: float = field(default_factory=time.time)


class MetricsTracker:
    """
    Thread-safe, in-memory metrics tracker.

    Designed for single-process FastAPI deployments.
    For multi-process / multi-worker setups, swap the in-memory
    store for Redis or a time-series DB.
    """

    def __init__(self, max_history: int = 1000):
        self._lock = threading.Lock()
        self._history: List[QueryRecord] = []
        self._max_history = max_history

        # Aggregate counters (updated on every record call for O(1) reads)
        self._total_queries = 0
        self._total_latency_ms = 0.0
        self._total_confidence = 0.0
        self._cache_hits = 0
        self._route_counts: Dict[str, int] = defaultdict(int)
        self._high_confidence_count = 0  # confidence >= 0.7 (proxy for precision)

        logger.info("MetricsTracker initialised (max_history=%d)", max_history)

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------

    def record_query(
        self,
        query: str,
        route_type: str,
        latency_ms: float,
        confidence: float,
        cache_hit: bool,
        num_results: int,
    ) -> None:
        """
        Record a completed query event.

        Args:
            query: Original user query.
            route_type: RouteType value string.
            latency_ms: End-to-end latency in milliseconds.
            confidence: Answer confidence score (0–1).
            cache_hit: Whether the result was served from cache.
            num_results: Number of receipts returned.
        """
        record = QueryRecord(
            query=query,
            route_type=route_type,
            latency_ms=latency_ms,
            confidence=confidence,
            cache_hit=cache_hit,
            num_results=num_results,
        )

        with self._lock:
            # Rolling window
            self._history.append(record)
            if len(self._history) > self._max_history:
                oldest = self._history.pop(0)
                # Subtract oldest from aggregates
                self._total_latency_ms -= oldest.latency_ms
                self._total_confidence -= oldest.confidence
                self._route_counts[oldest.route_type] -= 1
                if oldest.cache_hit:
                    self._cache_hits -= 1
                if oldest.confidence >= 0.7:
                    self._high_confidence_count -= 1
                self._total_queries -= 1

            # Add new record to aggregates
            self._total_queries += 1
            self._total_latency_ms += latency_ms
            self._total_confidence += confidence
            self._route_counts[route_type] += 1
            if cache_hit:
                self._cache_hits += 1
            if confidence >= 0.7:
                self._high_confidence_count += 1

        logger.debug(
            "Metrics recorded: route=%s latency=%.1fms confidence=%.2f cache_hit=%s",
            route_type, latency_ms, confidence, cache_hit,
        )

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------

    def get_summary(self) -> Dict:
        """
        Return aggregated metrics summary.

        Returns:
            Dict with all key metrics, safe to JSON-serialize.
        """
        with self._lock:
            n = self._total_queries
            if n == 0:
                return self._empty_summary()

            avg_latency = self._total_latency_ms / n
            avg_confidence = self._total_confidence / n
            cache_hit_rate = self._cache_hits / n
            precision_proxy = self._high_confidence_count / n  # confidence >= 0.7

            # Structured bypass rate = queries NOT going to SEMANTIC_RAG
            semantic_count = self._route_counts.get("SEMANTIC_RAG", 0)
            bypass_rate = 1.0 - (semantic_count / n)

            route_breakdown = dict(self._route_counts)
            route_pct = {
                k: round(v / n * 100, 1)
                for k, v in route_breakdown.items()
            }

            # Recent latency (last 10 queries)
            recent = self._history[-10:]
            recent_avg_latency = (
                sum(r.latency_ms for r in recent) / len(recent) if recent else 0
            )

            return {
                "total_queries": n,
                "avg_latency_ms": round(avg_latency, 1),
                "recent_avg_latency_ms": round(recent_avg_latency, 1),
                "avg_confidence": round(avg_confidence, 3),
                "cache_hit_rate": round(cache_hit_rate, 3),
                "cache_hits": self._cache_hits,
                "precision_proxy_at_k": round(precision_proxy, 3),
                "structured_bypass_rate": round(bypass_rate, 3),
                "route_breakdown": route_breakdown,
                "route_breakdown_pct": route_pct,
                "hallucination_risk_rate": round(1.0 - precision_proxy, 3),
            }

    def get_recent_queries(self, n: int = 20) -> List[Dict]:
        """Return the last n query records as dicts."""
        with self._lock:
            recent = self._history[-n:]
        return [
            {
                "query": r.query[:80],
                "route_type": r.route_type,
                "latency_ms": round(r.latency_ms, 1),
                "confidence": round(r.confidence, 3),
                "cache_hit": r.cache_hit,
                "num_results": r.num_results,
                "timestamp": r.timestamp,
            }
            for r in reversed(recent)
        ]

    def reset(self) -> None:
        """Reset all metrics counters."""
        with self._lock:
            self._history.clear()
            self._total_queries = 0
            self._total_latency_ms = 0.0
            self._total_confidence = 0.0
            self._cache_hits = 0
            self._route_counts.clear()
            self._high_confidence_count = 0
        logger.info("MetricsTracker reset")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _empty_summary() -> Dict:
        return {
            "total_queries": 0,
            "avg_latency_ms": 0,
            "recent_avg_latency_ms": 0,
            "avg_confidence": 0,
            "cache_hit_rate": 0,
            "cache_hits": 0,
            "precision_proxy_at_k": 0,
            "structured_bypass_rate": 0,
            "route_breakdown": {},
            "route_breakdown_pct": {},
            "hallucination_risk_rate": 0,
        }


# Module-level singleton — shared across the FastAPI app
_tracker: Optional[MetricsTracker] = None


def get_metrics_tracker() -> MetricsTracker:
    """Return the global MetricsTracker singleton."""
    global _tracker
    if _tracker is None:
        _tracker = MetricsTracker()
    return _tracker
