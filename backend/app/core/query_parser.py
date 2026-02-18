"""
Query Parser - Extract structured intent from natural language queries
"""
import re
from typing import Dict, Optional, List
from enum import Enum
from app.utils.logger import get_logger

logger = get_logger()

class QueryType(Enum):
    """Query type classification"""
    PRICE_FILTER = "price_filter"      # "items over 50000"
    ITEM_SEARCH = "item_search"        # "receipts with burger"
    AMOUNT_RANGE = "amount_range"      # "total between 10000 and 50000"
    COMPARISON = "comparison"          # "most expensive", "cheapest"
    COUNT = "count"                    # "how many items"
    ID_SEARCH = "id_search"            # "receipt_00123"
    GENERAL = "general"                # Generic semantic search

class QueryIntent:
    """Parsed query intent with filters"""
    
    def __init__(
        self,
        original_query: str,
        query_type: QueryType,
        semantic_query: str,
        filters: Dict = None
    ):
        self.original_query = original_query
        self.query_type = query_type
        self.semantic_query = semantic_query
        self.filters = filters or {}
    
    def __repr__(self):
        return f"QueryIntent(type={self.query_type.value}, filters={self.filters})"

class QueryParser:
    """Parse natural language queries into structured intent"""
    
    def __init__(self):
        # Price patterns
        self.price_patterns = [
            (r'(?:more than|over|above|greater than|costing more than|>\s*)\s*(\d+(?:,\d+)*(?:\.\d+)?)', 'min_price'),
            (r'(?:less than|under|below|fewer than|costing less than|<\s*)\s*(\d+(?:,\d+)*(?:\.\d+)?)', 'max_price'),
            (r'between\s+(\d+(?:,\d+)*(?:\.\d+)?)\s+and\s+(\d+(?:,\d+)*(?:\.\d+)?)', 'price_range'),
        ]
        
        # Comparison keywords
        self.comparison_keywords = {
            'most expensive': ('price', 'desc'),
            'highest price': ('price', 'desc'),
            'expensive': ('price', 'desc'),
            'cheapest': ('price', 'asc'),
            'lowest price': ('price', 'asc'),
            'cheap': ('price', 'asc'),
        }
        
        # Item keywords (for Trie search)
        self.item_keywords = ['item', 'product', 'with', 'containing', 'has']
    
    def parse(self, query: str) -> QueryIntent:
        """
        Parse query into structured intent
        
        Args:
            query: Natural language query
            
        Returns:
            QueryIntent object with extracted filters
        """
        query_lower = query.lower()
        filters = {}
        query_type = QueryType.GENERAL
        semantic_query = query
        
        # 1. Check for price filters
        price_filter = self._extract_price_filter(query_lower)
        if price_filter:
            filters.update(price_filter)
            query_type = QueryType.PRICE_FILTER
            # Remove price mentions from semantic query
            semantic_query = self._remove_price_mentions(query)
            logger.info(f"Detected price filter: {price_filter}")
        
        # 2. Check for comparison queries
        comparison = self._extract_comparison(query_lower)
        if comparison:
            filters['sort_by'] = comparison[0]
            filters['sort_order'] = comparison[1]
            query_type = QueryType.COMPARISON
            logger.info(f"Detected comparison: sort by {comparison[0]} {comparison[1]}")
        
        # 3. Check for item search
        item_names = self._extract_item_names(query_lower)
        if item_names:
            filters['item_names'] = item_names
            query_type = QueryType.ITEM_SEARCH
            logger.info(f"Detected item search: {item_names}")
        
        # 5. Check for ID search
        receipt_ids = re.findall(r'receipt_(\d+)', query_lower)
        if receipt_ids:
            filters['receipt_ids'] = [f"receipt_{rid}" for rid in receipt_ids]
            query_type = QueryType.ID_SEARCH
            logger.info(f"Detected ID search: {filters['receipt_ids']}")
        
        intent = QueryIntent(
            original_query=query,
            query_type=query_type,
            semantic_query=semantic_query.strip(),
            filters=filters
        )
        
        logger.info(f"Parsed query: {intent}")
        return intent
    
    def _extract_price_filter(self, query: str) -> Optional[Dict]:
        """Extract price constraints from query"""
        filters = {}
        for pattern_str, filter_type in self.price_patterns:
            match = re.search(pattern_str, query)
            if match:
                try:
                    if filter_type == 'price_range':
                        filters['min_price'] = int(match.group(1).replace(',', ''))
                        filters['max_price'] = int(match.group(2).replace(',', ''))
                    elif filter_type == 'min_price':
                        filters['min_price'] = int(match.group(1).replace(',', ''))
                    elif filter_type == 'max_price':
                        filters['max_price'] = int(match.group(1).replace(',', ''))
                    
                    return filters
                except (ValueError, IndexError):
                    continue
        
        return None
    
    def _extract_comparison(self, query: str) -> Optional[tuple]:
        """Extract comparison intent"""
        for keyword, sort_info in self.comparison_keywords.items():
            if keyword in query:
                return sort_info
        return None
    
    def _extract_item_names(self, query: str) -> List[str]:
        """Extract potential item names for Trie search"""
        # Look for quoted strings
        quoted = re.findall(r'"([^"]+)"', query)
        if quoted:
            return quoted
        
        # Look for keywords followed by item names
        items = []
        for keyword in self.item_keywords:
            pattern = f'{keyword}\\s+([a-zA-Z]+(?:\\s+[a-zA-Z]+)?)'
            matches = re.findall(pattern, query)
            items.extend(matches)
        
        return [item.strip() for item in items if len(item.strip()) > 2]
    
    def _is_count_query(self, query: str) -> bool:
        """Check if query asks for counting"""
        count_keywords = ['how many', 'count', 'number of', 'total number']
        return any(keyword in query for keyword in count_keywords)
    
    def _remove_price_mentions(self, query: str) -> str:
        """Remove price-related text from query for semantic search"""
        # Remove common price patterns
        cleaned = re.sub(r'(?:over|above|more than|greater than|>\s*)\d+(?:,\d+)*', '', query, flags=re.IGNORECASE)
        cleaned = re.sub(r'(?:under|below|less than|fewer than|<\s*)\d+(?:,\d+)*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'between\s+\d+(?:,\d+)*\s+and\s+\d+(?:,\d+)*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'\s+', ' ', cleaned)
        return cleaned.strip()