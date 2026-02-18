from typing import List, Dict, Tuple, Optional
from app.preprocessing.reciept_parser import StructuredReceipt
import operator

class DSAStore:
    """
    Fast, deterministic numeric store for receipts.
    Uses pure Python logic (O(n) for now, can be optimized to O(log n))
    to bypass LLM for numeric filtering.
    """
    
    def __init__(self):
        self.receipt_map: Dict[str, StructuredReceipt] = {}
        # all_items = [(receipt_id, price), ...]
        self.all_items: List[Tuple[str, int]] = []
        
        self.operators = {
            ">": operator.gt,
            "<": operator.lt,
            ">=": operator.ge,
            "<=": operator.le,
            "==": operator.eq,
            "!=": operator.ne
        }

    def add_receipt(self, receipt: StructuredReceipt):
        """Add a structured receipt to the store and index its items."""
        self.receipt_map[receipt.receipt_id] = receipt
        for item in receipt.items:
            if item.price is not None:
                self.all_items.append({
                    "receipt_id": receipt.receipt_id,
                    "price": item.price,
                    "unit_price": item.unit_price or item.price,
                    "is_inferred": item.is_inferred,
                    "is_total": item.is_total,
                    "name": item.name
                })
        
        # Keep items sorted by price for potential binary search optimization
        self.all_items.sort(key=lambda x: x["price"])

    def filter_by_price(self, op_str: str, threshold: int, field: str = "price") -> List[Dict]:
        """
        Filter items based on price criteria.
        Returns list of details for items that match.
        """
        op_func = self.operators.get(op_str)
        if not op_func:
            return []
            
        results = []
        for item in self.all_items:
            if op_func(item.get(field, item["price"]), threshold):
                results.append(item)
        return results

    def get_receipt(self, receipt_id: str) -> Optional[StructuredReceipt]:
        """Retrieve a structured receipt by ID."""
        return self.receipt_map.get(receipt_id)

    def get_all_receipts(self) -> List[StructuredReceipt]:
        """Retrieve all structured receipts."""
        return list(self.receipt_map.values())
