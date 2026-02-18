"""
Validators - Numeric validation and sanity checks
FIXES: Issue #4 (No numeric reasoning guardrails)
"""
from typing import Optional, Dict, List
from dataclasses import dataclass
from app.utils.logger import get_logger

logger = get_logger()

@dataclass
class ValidationResult:
    """Validation result"""
    valid: bool
    issues: List[str]
    warnings: List[str]
    confidence: float

class NumericValidator:
    """
    Validate numeric values in receipt data
    
    Rules:
    - Prices should be in reasonable ranges
    - Currency format should be consistent
    - Totals should match item sums (approximately)
    - No extreme outliers
    """
    
    def __init__(self):
        # Reasonable price ranges (in Korean Won)
        self.price_ranges = {
            'item_min': 100,           # 100 KRW minimum
            'item_max': 500_000,       # 500K KRW max for single item
            'total_min': 100,
            'total_max': 5_000_000,    # 5M KRW max for total
        }
        
        # Statistical thresholds
        self.outlier_std_threshold = 3  # 3 standard deviations
    
    def validate_price(
        self,
        price: float,
        field_type: str = 'item'
    ) -> ValidationResult:
        """
        Validate single price value
        
        Args:
            price: Price to validate
            field_type: 'item', 'total', 'subtotal'
            
        Returns:
            ValidationResult
        """
        issues = []
        warnings = []
        confidence = 1.0
        
        # Check: not None
        if price is None:
            issues.append("price_is_none")
            return ValidationResult(False, issues, warnings, 0.0)
        
        # Check: positive
        if price <= 0:
            issues.append("price_not_positive")
            confidence -= 0.5
        
        # Check: reasonable range
        if field_type == 'item':
            if price < self.price_ranges['item_min']:
                warnings.append(f"price_unusually_low_{price}")
                confidence -= 0.2
            elif price > self.price_ranges['item_max']:
                issues.append(f"price_too_high_{price}")
                confidence -= 0.4
        
        elif field_type in ['total', 'subtotal']:
            if price < self.price_ranges['total_min']:
                warnings.append(f"total_unusually_low_{price}")
                confidence -= 0.2
            elif price > self.price_ranges['total_max']:
                issues.append(f"total_too_high_{price}")
                confidence -= 0.4
        
        # Check: no suspicious patterns
        price_str = str(int(price))
        
        # All same digit (e.g., 5555555)
        if len(set(price_str)) == 1 and len(price_str) > 4:
            issues.append("suspicious_repeated_digit")
            confidence -= 0.3
        
        # Too many zeros (e.g., 5000000)
        zero_count = price_str.count('0')
        if zero_count > 5:
            issues.append("suspicious_many_zeros")
            confidence -= 0.3
        
        valid = len(issues) == 0
        confidence = max(0.0, confidence)
        
        return ValidationResult(valid, issues, warnings, confidence)
    
    def validate_item_list(
        self,
        items: List[Dict]
    ) -> ValidationResult:
        """
        Validate list of items
        
        Args:
            items: List of item dictionaries with 'price' field
            
        Returns:
            ValidationResult
        """
        issues = []
        warnings = []
        confidence = 1.0
        
        if not items:
            issues.append("no_items")
            return ValidationResult(False, issues, warnings, 0.0)
        
        # Validate each item
        prices = []
        for i, item in enumerate(items):
            price = item.get('price')
            if price:
                result = self.validate_price(price, 'item')
                if not result.valid:
                    issues.extend([f"item_{i}_{issue}" for issue in result.issues])
                    confidence = min(confidence, result.confidence)
                prices.append(price)
        
        # Check for outliers if we have enough data
        if len(prices) >= 3:
            outliers = self._detect_outliers(prices)
            if outliers:
                warnings.append(f"price_outliers_detected_{len(outliers)}")
                confidence -= 0.1
        
        valid = len(issues) == 0
        return ValidationResult(valid, issues, warnings, max(0.0, confidence))
    
    def validate_receipt_consistency(
        self,
        items: List[Dict],
        total: Optional[float],
        subtotal: Optional[float] = None
    ) -> ValidationResult:
        """
        Validate consistency between items and totals
        
        Args:
            items: List of items with prices
            total: Stated total
            subtotal: Stated subtotal (optional)
            
        Returns:
            ValidationResult
        """
        issues = []
        warnings = []
        confidence = 1.0
        
        # Calculate sum of items
        item_prices = [item.get('price', 0) for item in items if item.get('price')]
        items_sum = sum(item_prices)
        
        # Compare with total
        if total:
            if items_sum == 0:
                warnings.append("no_item_prices_to_verify")
                confidence -= 0.2
            else:
                diff = abs(items_sum - total)
                diff_ratio = diff / total
                
                if diff_ratio > 0.3:  # More than 30% difference
                    issues.append(
                        f"items_sum_mismatch_"
                        f"items={items_sum}_total={total}_diff={diff_ratio:.2%}"
                    )
                    confidence -= 0.5
                elif diff_ratio > 0.1:  # 10-30% difference
                    warnings.append(
                        f"items_sum_approximate_"
                        f"diff={diff_ratio:.2%}"
                    )
                    confidence -= 0.2
        
        # Check subtotal if present
        if subtotal and total:
            if subtotal > total:
                issues.append("subtotal_exceeds_total")
                confidence -= 0.3
        
        valid = len(issues) == 0
        return ValidationResult(valid, issues, warnings, max(0.0, confidence))
    
    def _detect_outliers(
        self,
        values: List[float],
        threshold: float = None
    ) -> List[int]:
        """
        Detect outliers using standard deviation method
        
        Args:
            values: List of numbers
            threshold: Number of std deviations (default: 3)
            
        Returns:
            Indices of outliers
        """
        if len(values) < 3:
            return []
        
        threshold = threshold or self.outlier_std_threshold
        
        # Calculate mean and std
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        std = variance ** 0.5
        
        if std == 0:
            return []
        
        # Find outliers
        outliers = []
        for i, value in enumerate(values):
            z_score = abs(value - mean) / std
            if z_score > threshold:
                outliers.append(i)
        
        return outliers
    
    def validate_query_filter(
        self,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None
    ) -> ValidationResult:
        """
        Validate price filter from query
        
        Args:
            min_price: Minimum price filter
            max_price: Maximum price filter
            
        Returns:
            ValidationResult
        """
        issues = []
        warnings = []
        confidence = 1.0
        
        # Check: min < max
        if min_price and max_price and min_price >= max_price:
            issues.append("min_not_less_than_max")
            confidence = 0.0
        
        # Check: reasonable ranges
        if min_price:
            if min_price < 0:
                issues.append("negative_min_price")
                confidence -= 0.5
            elif min_price > self.price_ranges['total_max']:
                warnings.append("min_price_very_high")
                confidence -= 0.2
        
        if max_price:
            if max_price < 0:
                issues.append("negative_max_price")
                confidence -= 0.5
            elif max_price > self.price_ranges['total_max'] * 10:
                issues.append("max_price_unreasonable")
                confidence -= 0.3
        
        valid = len(issues) == 0
        return ValidationResult(valid, issues, warnings, max(0.0, confidence))