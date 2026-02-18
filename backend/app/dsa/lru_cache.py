"""
LRU Cache for Query Result Caching
Complexity: O(1) for get/put operations
"""
from typing import Any, Optional, Dict
from collections import OrderedDict
import hashlib
import json
import time

class LRUCache:
    """
    Least Recently Used (LRU) Cache
    
    Time Complexity: O(1) for get and put
    Space Complexity: O(capacity)
    
    Use Case: Cache frequently accessed query results
    """
    
    def __init__(self, capacity: int = 100):
        """
        Initialize LRU cache
        
        Args:
            capacity: Maximum number of items to cache
        """
        self.capacity = capacity
        self.cache: OrderedDict = OrderedDict()
        self.hits = 0
        self.misses = 0
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None
            
        Time Complexity: O(1)
        """
        if key in self.cache:
            # Move to end (most recently used)
            self.cache.move_to_end(key)
            self.hits += 1
            return self.cache[key]['value']
        
        self.misses += 1
        return None
    
    def put(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """
        Put value in cache
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (optional)
            
        Time Complexity: O(1)
        """
        if key in self.cache:
            # Update existing
            self.cache.move_to_end(key)
        else:
            # Add new
            if len(self.cache) >= self.capacity:
                # Remove least recently used (first item)
                self.cache.popitem(last=False)
        
        # Store with metadata
        self.cache[key] = {
            'value': value,
            'timestamp': time.time(),
            'ttl': ttl
        }
    
    def is_valid(self, key: str) -> bool:
        """Check if cached value is still valid (not expired)"""
        if key not in self.cache:
            return False
        
        entry = self.cache[key]
        if entry['ttl'] is None:
            return True
        
        age = time.time() - entry['timestamp']
        return age < entry['ttl']
    
    def invalidate(self, key: str) -> bool:
        """
        Remove key from cache
        
        Args:
            key: Cache key
            
        Returns:
            True if key was found and removed
        """
        if key in self.cache:
            del self.cache[key]
            return True
        return False
    
    def clear(self) -> None:
        """Clear all cache entries"""
        self.cache.clear()
        self.hits = 0
        self.misses = 0
    
    def get_stats(self) -> Dict:
        """Get cache statistics"""
        total_requests = self.hits + self.misses
        hit_rate = self.hits / total_requests if total_requests > 0 else 0
        
        return {
            'capacity': self.capacity,
            'size': len(self.cache),
            'hits': self.hits,
            'misses': self.misses,
            'hit_rate': hit_rate,
            'utilization': len(self.cache) / self.capacity
        }

class QueryCache:
    """
    Specialized cache for RAG query results
    
    Features:
    - Automatic key generation from query
    - TTL support
    - Query normalization
    """
    
    def __init__(self, capacity: int = 100, default_ttl: int = 3600):
        """
        Initialize query cache
        
        Args:
            capacity: Maximum cached queries
            default_ttl: Default time-to-live in seconds (1 hour)
        """
        self.cache = LRUCache(capacity)
        self.default_ttl = default_ttl
    
    def _generate_key(self, query: str, filters: Dict = None) -> str:
        """
        Generate cache key from query and filters
        
        Args:
            query: Query string
            filters: Optional query filters
            
        Returns:
            Cache key (hash)
        """
        # Normalize query
        normalized_query = query.lower().strip()
        
        # Create key from query + filters
        key_data = {
            'query': normalized_query,
            'filters': filters or {}
        }
        
        # Generate hash
        key_string = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def get_result(self, query: str, filters: Dict = None) -> Optional[Any]:
        """
        Get cached query result
        
        Args:
            query: Query string
            filters: Query filters
            
        Returns:
            Cached result or None
        """
        key = self._generate_key(query, filters)
        
        # Check if valid (not expired)
        if not self.cache.is_valid(key):
            self.cache.invalidate(key)
            return None
        
        return self.cache.get(key)
    
    def cache_result(
        self, 
        query: str, 
        result: Any, 
        filters: Dict = None,
        ttl: Optional[int] = None
    ) -> None:
        """
        Cache query result
        
        Args:
            query: Query string
            result: Query result to cache
            filters: Query filters
            ttl: Custom TTL (uses default if None)
        """
        key = self._generate_key(query, filters)
        self.cache.put(key, result, ttl or self.default_ttl)
    
    def invalidate_query(self, query: str, filters: Dict = None) -> bool:
        """Invalidate specific query from cache"""
        key = self._generate_key(query, filters)
        return self.cache.invalidate(key)
    
    def clear(self) -> None:
        """Clear all cached queries"""
        self.cache.clear()
    
    def get_stats(self) -> Dict:
        """Get cache statistics"""
        return self.cache.get_stats()