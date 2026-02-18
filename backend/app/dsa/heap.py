"""
Heap-based Top-K Selection
Complexity: O(n log k) vs O(n log n) for full sort
"""
import heapq
from typing import List, Tuple, Any

class TopKSelector:
    """
    Efficient top-K selection using min-heap
    
    Use Case: When you need top K results from large dataset
    Advantage: O(n log k) instead of O(n log n) for sorting all
    
    Example: Finding top 5 receipts from 10,000 receipts
    - Full sort: O(10000 log 10000) ≈ 132,877 operations
    - Heap method: O(10000 log 5) ≈ 23,219 operations
    """
    
    def __init__(self, k: int):
        """
        Initialize top-K selector
        
        Args:
            k: Number of top results to maintain
        """
        self.k = k
        self.heap: List[Tuple[float, Any]] = []
    
    def add(self, score: float, item: Any) -> None:
        """
        Add item with score
        
        Args:
            score: Item score (higher is better)
            item: Item data
            
        Time Complexity: O(log k)
        """
        # Use negative score for max-heap behavior with min-heap
        if len(self.heap) < self.k:
            heapq.heappush(self.heap, (score, item))
        elif score > self.heap[0][0]:
            # Replace minimum if new score is higher
            heapq.heapreplace(self.heap, (score, item))
    
    def get_top_k(self) -> List[Tuple[float, Any]]:
        """
        Get top K items sorted by score (descending)
        
        Returns:
            List of (score, item) tuples
            
        Time Complexity: O(k log k)
        """
        # Sort heap in descending order
        return sorted(self.heap, reverse=True)
    
    def get_scores(self) -> List[float]:
        """Get just the scores"""
        return [score for score, _ in self.get_top_k()]
    
    def get_items(self) -> List[Any]:
        """Get just the items"""
        return [item for _, item in self.get_top_k()]
    
    def clear(self) -> None:
        """Clear the heap"""
        self.heap.clear()

class BottomKSelector:
    """
    Efficient bottom-K selection using max-heap
    
    Use Case: Finding K smallest/cheapest items
    """
    
    def __init__(self, k: int):
        """
        Initialize bottom-K selector
        
        Args:
            k: Number of bottom results to maintain
        """
        self.k = k
        self.heap: List[Tuple[float, Any]] = []
    
    def add(self, score: float, item: Any) -> None:
        """
        Add item with score
        
        Args:
            score: Item score (lower is better)
            item: Item data
            
        Time Complexity: O(log k)
        """
        # Use negative score for max-heap behavior
        if len(self.heap) < self.k:
            heapq.heappush(self.heap, (-score, item))
        elif score < -self.heap[0][0]:
            # Replace maximum if new score is lower
            heapq.heapreplace(self.heap, (-score, item))
    
    def get_bottom_k(self) -> List[Tuple[float, Any]]:
        """
        Get bottom K items sorted by score (ascending)
        
        Returns:
            List of (score, item) tuples
        """
        # Convert negative scores back and sort
        return sorted([(-score, item) for score, item in self.heap])
    
    def get_scores(self) -> List[float]:
        """Get just the scores"""
        return [score for score, _ in self.get_bottom_k()]
    
    def get_items(self) -> List[Any]:
        """Get just the items"""
        return [item for _, item in self.get_bottom_k()]

def merge_sorted_results(
    results_a: List[Tuple[float, Any]],
    results_b: List[Tuple[float, Any]],
    k: int
) -> List[Tuple[float, Any]]:
    """
    Merge two sorted result lists and return top K
    
    Use Case: Combining vector search + filtered search results
    
    Args:
        results_a: First sorted list (score, item)
        results_b: Second sorted list (score, item)
        k: Number of top results
        
    Returns:
        Merged top K results
        
    Time Complexity: O(k log k) using heap
    """
    selector = TopKSelector(k)
    
    for score, item in results_a:
        selector.add(score, item)
    
    for score, item in results_b:
        selector.add(score, item)
    
    return selector.get_top_k()