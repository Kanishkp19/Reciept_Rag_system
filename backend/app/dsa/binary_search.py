"""
Binary Search for Price/Amount Filtering
Complexity: O(log n) for search, O(n log n) for initial sort
"""
from typing import List, Dict, Optional, Tuple
from bisect import bisect_left, bisect_right

class PriceIndex:
    """
    Sorted index for fast price range queries using binary search
    
    Time Complexity:
    - Build index: O(n log n)
    - Range query: O(log n + k) where k = results
    
    Space Complexity: O(n)
    """
    
    def __init__(self):
        # Sorted list of (price, receipt_id) tuples
        self.price_sorted: List[Tuple[float, str]] = []
        self.is_sorted = False
    
    def add_receipt(self, receipt_id: str, price: float) -> None:
        """
        Add receipt with its price
        
        Args:
            receipt_id: Receipt identifier
            price: Total price/amount
        """
        self.price_sorted.append((price, receipt_id))
        self.is_sorted = False
    
    def build_index(self) -> None:
        """Sort the index for binary search queries"""
        if not self.is_sorted:
            self.price_sorted.sort(key=lambda x: x[0])
            self.is_sorted = True
    
    def find_in_range(
        self, 
        min_price: Optional[float] = None,
        max_price: Optional[float] = None
    ) -> List[str]:
        """
        Find receipts with price in range using binary search
        
        Args:
            min_price: Minimum price (inclusive), None for no lower bound
            max_price: Maximum price (inclusive), None for no upper bound
            
        Returns:
            List of receipt IDs in price range
        
        Time Complexity: O(log n + k) where k = number of results
        """
        if not self.is_sorted:
            self.build_index()
        
        if not self.price_sorted:
            return []
        
        # Handle edge cases
        if min_price is None and max_price is None:
            return [receipt_id for _, receipt_id in self.price_sorted]
        
        # Binary search for range boundaries
        prices = [p for p, _ in self.price_sorted]
        
        # Find left boundary (first element >= min_price)
        if min_price is not None:
            left = bisect_left(prices, min_price)
        else:
            left = 0
        
        # Find right boundary (last element <= max_price)
        if max_price is not None:
            right = bisect_right(prices, max_price)
        else:
            right = len(prices)
        
        # Extract receipt IDs in range
        return [receipt_id for _, receipt_id in self.price_sorted[left:right]]
    
    def find_above(self, threshold: float) -> List[str]:
        """
        Find receipts with price above threshold
        
        Args:
            threshold: Minimum price (exclusive)
            
        Returns:
            List of receipt IDs
        """
        return self.find_in_range(min_price=threshold + 0.01)
    
    def find_below(self, threshold: float) -> List[str]:
        """
        Find receipts with price below threshold
        
        Args:
            threshold: Maximum price (exclusive)
            
        Returns:
            List of receipt IDs
        """
        return self.find_in_range(max_price=threshold - 0.01)
    
    def find_top_k(self, k: int) -> List[Tuple[str, float]]:
        """
        Find top K most expensive receipts
        
        Args:
            k: Number of results
            
        Returns:
            List of (receipt_id, price) tuples
        
        Time Complexity: O(k) after sorting
        """
        if not self.is_sorted:
            self.build_index()
        
        # Return last k elements (highest prices)
        return [(receipt_id, price) for price, receipt_id in self.price_sorted[-k:]][::-1]
    
    def find_bottom_k(self, k: int) -> List[Tuple[str, float]]:
        """
        Find bottom K least expensive receipts
        
        Args:
            k: Number of results
            
        Returns:
            List of (receipt_id, price) tuples
        """
        if not self.is_sorted:
            self.build_index()
        
        # Return first k elements (lowest prices)
        return [(receipt_id, price) for price, receipt_id in self.price_sorted[:k]]
    
    def get_percentile(self, percentile: float) -> Optional[float]:
        """
        Get price at given percentile
        
        Args:
            percentile: Percentile (0-100)
            
        Returns:
            Price at percentile
        """
        if not self.is_sorted:
            self.build_index()
        
        if not self.price_sorted:
            return None
        
        index = int(len(self.price_sorted) * (percentile / 100))
        index = min(index, len(self.price_sorted) - 1)
        return self.price_sorted[index][0]
    
    def get_stats(self) -> Dict:
        """Get price statistics"""
        if not self.is_sorted:
            self.build_index()
        
        if not self.price_sorted:
            return {}
        
        prices = [p for p, _ in self.price_sorted]
        
        return {
            'count': len(prices),
            'min': prices[0],
            'max': prices[-1],
            'median': prices[len(prices) // 2],
            'p25': self.get_percentile(25),
            'p75': self.get_percentile(75),
            'p90': self.get_percentile(90),
            'p95': self.get_percentile(95)
        }