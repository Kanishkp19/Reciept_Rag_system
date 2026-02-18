"""
Hybrid Retriever - Combines vector search with structured filters
"""
from typing import List, Dict, Set, Optional
from app.core.retriever import Retriever
from app.core.query_parser import QueryParser, QueryIntent, QueryType
from app.services.metadata_service import MetadataService
from app.dsa.heap import merge_sorted_results
from app.utils.logger import get_logger

logger = get_logger()

class HybridRetriever:
    """
    Hybrid retrieval combining:
    1. Structured filters (DSA-based)
    2. Vector semantic search (FAISS)
    3. Smart merging of results
    """
    
    def __init__(
        self,
        vector_retriever: Retriever,
        metadata_service: MetadataService,
        query_parser: QueryParser
    ):
        """
        Initialize hybrid retriever
        
        Args:
            vector_retriever: FAISS-based retriever
            metadata_service: Metadata service with DSA structures
            query_parser: Query intent parser
        """
        self.vector_retriever = vector_retriever
        self.metadata_service = metadata_service
        self.query_parser = query_parser
        
        logger.info("Hybrid retriever initialized")
    
    def retrieve(
        self, 
        query: str, 
        top_k: int = 5,
        use_filters: bool = True
    ) -> List[Dict]:
        """
        Hybrid retrieval with intelligent filtering
        
        Strategy:
        1. Parse query to extract intent and filters
        2. Apply structured filters first (DSA-based)
        3. Perform vector search on filtered results
        4. Merge and re-rank final results
        
        Args:
            query: User query
            top_k: Number of results
            use_filters: Whether to apply structured filters
            
        Returns:
            List of retrieved receipts
        """
        logger.info(f"Hybrid retrieval for: '{query}'")
        
        # Step 1: Parse query intent
        intent = self.query_parser.parse(query)
        logger.info(f"Query intent: {intent}")
        
        # Step 2: Apply filters if present
        filtered_ids = None
        if use_filters and intent.filters:
            filtered_ids = self._apply_filters(intent)
            logger.info(f"Filters matched {len(filtered_ids) if filtered_ids else 0} receipts")
        
        # Step 3: Vector search
        if filtered_ids is not None and len(filtered_ids) > 0:
            # Search only within filtered results
            vector_results = self._filtered_vector_search(
                intent.semantic_query or intent.original_query,
                filtered_ids,
                top_k * 2  # Get more for better reranking
            )
        else:
            # No filters or empty filter results - use full vector search
            vector_results = self.vector_retriever.retrieve(
                intent.semantic_query or intent.original_query,
                top_k * 2
            )
        
        # Step 4: Apply quality filtering
        vector_results = self._apply_quality_filter(vector_results)

        # Step 5: Handle special query types
        if intent.query_type == QueryType.COMPARISON:
            vector_results = self._apply_sorting(vector_results, intent.filters)

        # Return top K
        return vector_results[:top_k]
    
    def _apply_filters(self, intent: QueryIntent) -> Set[str]:
        """
        Apply structured filters using DSA
        
        Args:
            intent: Parsed query intent
            
        Returns:
            Set of receipt IDs matching filters
        """
        filters = intent.filters
        matched_ids = None
        
        # Price filter (Binary Search)
        if 'min_price' in filters or 'max_price' in filters:
            price_ids = self.metadata_service.filter_by_price(
                min_price=filters.get('min_price'),
                max_price=filters.get('max_price')
            )
            matched_ids = set(price_ids) if price_ids else set()
            logger.info(f"Price filter: {len(matched_ids)} receipts")
        
        # Item filter (Trie)
        if 'item_names' in filters:
            item_ids = self.metadata_service.filter_by_items(filters['item_names'])
            item_set = set(item_ids) if item_ids else set()
            
            if matched_ids is not None:
                # Intersection with previous filters
                matched_ids = matched_ids.intersection(item_set)
            else:
                matched_ids = item_set
            
            logger.info(f"Item filter: {len(matched_ids)} receipts after intersection")
        
        return matched_ids if matched_ids is not None else set()
    
    def _filtered_vector_search(
        self,
        query: str,
        allowed_ids: Set[str],
        top_k: int
    ) -> List[Dict]:
        """
        Perform vector search restricted to specific receipt IDs
        
        Args:
            query: Search query
            allowed_ids: Set of allowed receipt IDs
            top_k: Number of results
            
        Returns:
            Filtered search results
        """
        # Get more results than needed for filtering
        all_results = self.vector_retriever.retrieve(query, top_k * 3)
        
        # Filter to only allowed IDs
        filtered = [
            r for r in all_results 
            if r['receipt_id'] in allowed_ids
        ]
        
        logger.info(f"Vector search: {len(filtered)} results after filtering")
        
        return filtered[:top_k]
    
    def _apply_sorting(self, results: List[Dict], filters: Dict) -> List[Dict]:
        """
        Apply sorting based on comparison queries
        
        Args:
            results: Search results
            filters: Query filters with sort info
            
        Returns:
            Sorted results
        """
        if 'sort_by' not in filters:
            return results
        
        sort_by = filters['sort_by']
        sort_order = filters.get('sort_order', 'desc')
        
        if sort_by == 'price':
            # Sort by price from metadata
            def get_price(result):
                metadata = self.metadata_service.get_receipt_metadata(result['receipt_id'])
                return metadata.total if metadata and metadata.total else 0
            
            reverse = (sort_order == 'desc')
            results = sorted(results, key=get_price, reverse=reverse)
            
            logger.info(f"Sorted by price ({sort_order})")
        
        return results

    def _apply_quality_filter(self, results: List[Dict]) -> List[Dict]:
        """
        Filter and prioritize results by data quality

        Args:
            results: Search results

        Returns:
            Quality-filtered results
        """
        if not results:
            return results

        # Get quality scores for each result
        quality_scored = []
        for result in results:
            quality_score = self._get_receipt_quality_score(result['receipt_id'])
            quality_scored.append((result, quality_score))

        # Sort by quality score (higher is better), then by original score
        quality_scored.sort(key=lambda x: (x[1], x[0].get('score', 0)), reverse=True)

        # Filter out very low quality receipts (below threshold)
        min_quality_threshold = 0.3  # Configurable threshold
        filtered_results = [
            result for result, quality in quality_scored
            if quality >= min_quality_threshold
        ]

        # If we filtered too much, include some lower quality ones
        if len(filtered_results) < len(results) * 0.5:  # Keep at least 50%
            # Add back some lower quality results
            additional_needed = int(len(results) * 0.5) - len(filtered_results)
            lower_quality = [
                result for result, quality in quality_scored[len(filtered_results):]
                if quality >= 0.1  # Very low threshold for additional results
            ][:additional_needed]
            filtered_results.extend(lower_quality)

        logger.info(f"Quality filter: {len(filtered_results)} results after filtering (from {len(results)})")

        return filtered_results

    def _get_receipt_quality_score(self, receipt_id: str) -> float:
        """
        Get quality score for a receipt based on metadata

        Args:
            receipt_id: Receipt identifier

        Returns:
            Quality score between 0.0 and 1.0
        """
        metadata = self.metadata_service.get_receipt_metadata(receipt_id)
        if not metadata:
            return 0.0

        # Base quality from metadata confidence
        base_quality = getattr(metadata, 'confidence', 0.5)

        # Bonus for having structured data
        if hasattr(metadata, 'total') and metadata.total:
            base_quality += 0.1

        if hasattr(metadata, 'items') and metadata.items:
            base_quality += 0.1

        # Penalty for very old or corrupted data
        if hasattr(metadata, 'extraction_quality'):
            if metadata.extraction_quality == 'low':
                base_quality *= 0.7
            elif metadata.extraction_quality == 'high':
                base_quality *= 1.1

        # Clamp to [0, 1]
        return max(0.0, min(1.0, base_quality))

    def get_explanation(self, query: str) -> Dict:
        """
        Explain how query would be processed (for debugging)
        
        Args:
            query: User query
            
        Returns:
            Explanation dictionary
        """
        intent = self.query_parser.parse(query)
        
        explanation = {
            'original_query': query,
            'query_type': intent.query_type.value,
            'semantic_query': intent.semantic_query,
            'filters_detected': intent.filters,
            'strategy': self._explain_strategy(intent)
        }
        
        return explanation
    
    def _explain_strategy(self, intent: QueryIntent) -> str:
        """Generate human-readable strategy explanation"""
        parts = []
        
        if intent.filters:
            if 'min_price' in intent.filters or 'max_price' in intent.filters:
                parts.append("Apply price filter using Binary Search")
            if 'item_names' in intent.filters:
                parts.append("Search items using Trie")
        
        parts.append("Perform vector similarity search")
        
        if intent.query_type == QueryType.COMPARISON:
            parts.append("Sort results by metadata")
        
        parts.append("Return top-K results")
        
        return " → ".join(parts)