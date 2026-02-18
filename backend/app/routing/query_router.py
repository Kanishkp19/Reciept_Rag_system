"""
Query Router - Route queries to appropriate processing pipeline
FIXES: Issue #3 (Semantic retrieval for numeric logic)
        Issue #8 (Query intent not classified)
"""
from enum import Enum
from typing import Dict, List
from app.core.query_parser import QueryParser, QueryType
from app.utils.logger import get_logger

logger = get_logger()

class ProcessingStrategy(Enum):
    """How to process the query"""
    NUMERIC_FILTER = "numeric_filter"      # Use DSA filtering only
    SEMANTIC_SEARCH = "semantic_search"    # Use vector search only
    HYBRID = "hybrid"                      # Combine both
    AGGREGATION = "aggregation"            # Statistical queries
    DIRECT_LOOKUP = "direct_lookup"        # Exact match queries

class QueryRoute:
    """Query routing decision"""
    
    def __init__(
        self,
        query_type: QueryType,
        strategy: ProcessingStrategy,
        confidence: float,
        explanation: str,
        use_vector_search: bool = True,
        use_filters: bool = True,
        use_llm: bool = True
    ):
        self.query_type = query_type
        self.strategy = strategy
        self.confidence = confidence
        self.explanation = explanation
        self.use_vector_search = use_vector_search
        self.use_filters = use_filters
        self.use_llm = use_llm

class QueryRouter:
    """
    Intelligent query routing
    
    Decision Logic:
    - Numeric queries → Use DSA filtering, minimal semantic search
    - Semantic queries → Use vector search primarily
    - Hybrid queries → Use both with smart merging
    - Aggregation queries → Compute from metadata, no retrieval
    """
    
    def __init__(self):
        self.parser = QueryParser()
        
        # Keywords that indicate query types
        self.numeric_indicators = [
            'over', 'above', 'more than', 'greater than',
            'under', 'below', 'less than', 'fewer than',
            'between', 'range', 'from', 'to',
            'expensive', 'cheap', 'highest', 'lowest',
            'most', 'least', 'top', 'bottom'
        ]
        
        self.aggregation_indicators = [
            'average', 'mean', 'total', 'sum',
            'count', 'how many', 'number of',
            'statistics', 'distribution'
        ]
        
        self.semantic_indicators = [
            'similar', 'like', 'about', 'related to',
            'find', 'search', 'show', 'receipts with'
        ]
    
    def route(self, query: str) -> QueryRoute:
        """
        Determine how to process query
        
        Args:
            query: User query
            
        Returns:
            QueryRoute with strategy decision
        """
        # Parse query intent
        intent = self.parser.parse(query)
        query_lower = query.lower()
        
        # Count indicators
        num_numeric = sum(1 for ind in self.numeric_indicators if ind in query_lower)
        num_agg = sum(1 for ind in self.aggregation_indicators if ind in query_lower)
        num_semantic = sum(1 for ind in self.semantic_indicators if ind in query_lower)
        
        logger.info(
            f"Query indicators - numeric:{num_numeric}, "
            f"agg:{num_agg}, semantic:{num_semantic}"
        )
        
        # Decision tree
        # Rule 1: Numeric queries (price filters) take absolute priority
        if intent.filters.get('min_price') or intent.filters.get('max_price'):
            return self._route_numeric(intent, query, num_numeric, num_semantic)
            
        if num_agg > 0:
            return self._route_aggregation(intent, query)
        
        elif num_numeric > 0 and num_semantic == 0:
            return self._route_numeric(intent, query, num_numeric, num_semantic)
        
        elif num_semantic > 0 or not intent.filters:
            return self._route_semantic(intent, query)
        
        else:
            # Default: hybrid
            return self._route_hybrid(intent, query)
    
    def _route_numeric(
        self,
        intent,
        query: str,
        num_numeric: int,
        num_semantic: int
    ) -> QueryRoute:
        """Route numeric queries"""
        
        # Numeric query detected
        return QueryRoute(
            query_type=intent.query_type,
            strategy=ProcessingStrategy.NUMERIC_FILTER,
            confidence=0.95,
            explanation=(
                "Numeric query detected. Using DSA filtering "
                "for precise, deterministic results. "
                "Vector search is bypassed."
            ),
            use_vector_search=False,
            use_filters=True,
            use_llm=True
        )
    
    def _route_semantic(self, intent, query: str) -> QueryRoute:
        """Route semantic queries"""
        return QueryRoute(
            query_type=intent.query_type,
            strategy=ProcessingStrategy.SEMANTIC_SEARCH,
            confidence=0.85,
            explanation=(
                "Semantic query detected. Using vector similarity "
                "search (FAISS) for best matches."
            ),
            use_vector_search=True,
            use_filters=False,  # No structured filters needed
            use_llm=True
        )
    
    def _route_hybrid(self, intent, query: str) -> QueryRoute:
        """Route hybrid queries"""
        return QueryRoute(
            query_type=intent.query_type,
            strategy=ProcessingStrategy.HYBRID,
            confidence=0.7,
            explanation=(
                "Hybrid query. Combining structured filters "
                "and semantic search for comprehensive results."
            ),
            use_vector_search=True,
            use_filters=True,
            use_llm=True
        )
    
    def _route_aggregation(self, intent, query: str) -> QueryRoute:
        """Route aggregation/statistical queries"""
        return QueryRoute(
            query_type=QueryType.COUNT,
            strategy=ProcessingStrategy.AGGREGATION,
            confidence=0.95,
            explanation=(
                "Aggregation query. Computing statistics "
                "from metadata. No retrieval needed."
            ),
            use_vector_search=False,
            use_filters=False,
            use_llm=False  # LLM not needed for statistics
        )
    
    def explain_routing(self, query: str) -> Dict:
        """
        Get detailed routing explanation
        
        Args:
            query: User query
            
        Returns:
            Detailed routing information
        """
        route = self.route(query)
        
        return {
            'query': query,
            'query_type': route.query_type.value,
            'strategy': route.strategy.value,
            'confidence': route.confidence,
            'explanation': route.explanation,
            'processing_plan': {
                'use_vector_search': route.use_vector_search,
                'use_filters': route.use_filters,
                'use_llm': route.use_llm
            }
        }