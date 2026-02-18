"""
QueryRouter — Formal retrieval routing layer.

Determines which retrieval strategy to use for a given query:
  - DIRECT_LOOKUP    → receipt_XXXXX ID found → bypass vector search
  - STRUCTURED_SEARCH → numeric filter / comparison → DSA price index
  - SEMANTIC_RAG     → everything else → hybrid vector + BM25 + LLM
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional
import re

from app.core.query_parser import QueryParser, QueryIntent, QueryType
from app.utils.logger import get_logger

logger = get_logger()


class RouteType(str, Enum):
    DIRECT_LOOKUP     = "DIRECT_LOOKUP"      # O(1) metadata fetch
    STRUCTURED_SEARCH = "STRUCTURED_SEARCH"  # DSA: BST price index / Trie
    SEMANTIC_RAG      = "SEMANTIC_RAG"       # Hybrid vector + LLM


@dataclass
class RouteDecision:
    """Result of routing a query."""
    route_type: RouteType
    intent: QueryIntent
    reason: str
    confidence: float = 1.0
    metadata: Dict = field(default_factory=dict)

    def __repr__(self) -> str:
        return (
            f"RouteDecision(route={self.route_type.value}, "
            f"intent={self.intent.query_type.value}, reason='{self.reason}')"
        )


class QueryRouter:
    """
    Formal retrieval router for the Receipt RAG system.

    Architecture:
        User Query
          → QueryRouter.route()
          → RouteDecision (DIRECT_LOOKUP | STRUCTURED_SEARCH | SEMANTIC_RAG)
          → Deterministic Engine  OR  Vector Retrieval
          → LLM Generator (optional)

    Routing priority (highest → lowest):
        1. Receipt ID present        → DIRECT_LOOKUP
        2. Numeric price filter      → STRUCTURED_SEARCH
        3. Comparison (most/cheapest)→ STRUCTURED_SEARCH
        4. Item name search (Trie)   → STRUCTURED_SEARCH
        5. Everything else           → SEMANTIC_RAG
    """

    # Regex to detect explicit receipt IDs
    _RECEIPT_ID_RE = re.compile(r'receipt_\d+', re.IGNORECASE)

    def __init__(self):
        self.query_parser = QueryParser()
        logger.info("QueryRouter initialised")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def route(self, query: str) -> RouteDecision:
        """
        Route a natural-language query to the appropriate retrieval strategy.

        Args:
            query: Raw user query string.

        Returns:
            RouteDecision with route_type, parsed intent, and human reason.
        """
        intent = self.query_parser.parse(query)
        return self._decide(query, intent)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _decide(self, query: str, intent: QueryIntent) -> RouteDecision:
        """Apply routing rules in priority order."""

        # Priority 1: Explicit receipt ID → direct metadata lookup
        if self._has_receipt_id(query):
            return RouteDecision(
                route_type=RouteType.DIRECT_LOOKUP,
                intent=intent,
                reason="Explicit receipt ID detected — bypassing vector search",
                confidence=1.0,
                metadata={"receipt_ids": intent.filters.get("receipt_ids", [])},
            )

        # Priority 2: Numeric price filter → DSA BST price index
        if intent.query_type == QueryType.PRICE_FILTER:
            return RouteDecision(
                route_type=RouteType.STRUCTURED_SEARCH,
                intent=intent,
                reason="Numeric price filter — using BST price index (O(log n))",
                confidence=0.95,
                metadata={"filters": intent.filters},
            )

        # Priority 3: Comparison query (most expensive / cheapest) → DSA
        if intent.query_type == QueryType.COMPARISON:
            return RouteDecision(
                route_type=RouteType.STRUCTURED_SEARCH,
                intent=intent,
                reason="Comparison query — using sorted price index",
                confidence=0.90,
                metadata={"sort": intent.filters},
            )

        # Priority 4: Item name search → Trie lookup
        if intent.query_type == QueryType.ITEM_SEARCH:
            return RouteDecision(
                route_type=RouteType.STRUCTURED_SEARCH,
                intent=intent,
                reason="Item name search — using Trie prefix index",
                confidence=0.85,
                metadata={"item_names": intent.filters.get("item_names", [])},
            )

        # Priority 5: Count query — can be answered from metadata
        if intent.query_type == QueryType.COUNT:
            return RouteDecision(
                route_type=RouteType.STRUCTURED_SEARCH,
                intent=intent,
                reason="Count query — answerable from metadata index",
                confidence=0.80,
            )

        # Default: Semantic RAG
        return RouteDecision(
            route_type=RouteType.SEMANTIC_RAG,
            intent=intent,
            reason="General semantic query — hybrid vector + BM25 + LLM",
            confidence=0.70,
        )

    @classmethod
    def _has_receipt_id(cls, query: str) -> bool:
        return bool(cls._RECEIPT_ID_RE.search(query))
