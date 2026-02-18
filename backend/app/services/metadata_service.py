"""
Metadata Service - Extract structured data from receipts
"""
import re
import json
from typing import Dict, List, Optional
from pathlib import Path
from app.config import settings
from app.dsa.trie import Trie
from app.dsa.binary_search import PriceIndex
from app.utils.logger import get_logger

logger = get_logger()

from app.preprocessing.reciept_parser import ReceiptParser

class ReceiptMetadata:
    """Structured receipt metadata"""
    
    def __init__(
        self,
        receipt_id: str,
        items: List[Dict],
        total: Optional[float] = None,
        subtotal: Optional[float] = None,
        item_count: int = 0
    ):
        self.receipt_id = receipt_id
        self.items = items
        self.total = total
        self.subtotal = subtotal
        self.item_count = item_count

class MetadataService:
    """Service for managing structured receipt metadata"""
    
    def __init__(self):
        """Initialize metadata service with DSA structures"""
        self.trie = Trie()
        self.price_index = PriceIndex()
        self.metadata: Dict[str, ReceiptMetadata] = {}
        self.loaded = False
        self.receipt_parser = ReceiptParser()
        
        logger.info("Metadata service initialized")
    
    def load_metadata(self, metadata_path: str = None) -> None:
        """
        Load and index receipt metadata
        
        Args:
            metadata_path: Path to metadata JSON file
        """
        if self.loaded:
            logger.info("Metadata already loaded")
            return
        
        path = Path(metadata_path or settings.METADATA_PATH)
        
        if not path.exists():
            logger.error(f"Metadata file not found: {path}")
            raise FileNotFoundError(f"Metadata not found: {path}")
        
        logger.info(f"Loading metadata from {path}")
        
        try:
            with open(path, 'r') as f:
                raw_metadata = json.load(f)
            
            logger.info(f"Processing {len(raw_metadata)} receipts...")
            
            for entry in raw_metadata:
                receipt_id = entry['id']
                text = entry['text']
                
                # Extract structured data using advanced parser
                structured = self.receipt_parser.parse(receipt_id, text)
                
                # Determine quality: Does it have a price? How many items?
                has_price = structured.total is not None
                item_count = len(structured.items)
                
                # Check if we already have a BETTER entry for this ID
                if receipt_id in self.metadata:
                    existing = self.metadata[receipt_id]
                    existing_has_price = existing.total is not None
                    existing_item_count = existing.item_count
                    
                    # Heuristic: Keep the one with a price; if both/neither, keep one with more items
                    if (not has_price and existing_has_price):
                        continue
                    if (has_price == existing_has_price and item_count <= existing_item_count):
                        # Use a stricter character count check as tie-breaker if same item count
                        if len(text) <= len(entry.get('text', '')): # This entry isn't obviously better
                            continue

                # Convert to ReceiptMetadata format
                metadata = ReceiptMetadata(
                    receipt_id=receipt_id,
                    items=[it.to_dict() for it in structured.items],
                    total=structured.total,
                    subtotal=structured.subtotal,
                    item_count=item_count
                )
                
                # Store metadata
                self.metadata[receipt_id] = metadata
                
                # Index items in Trie
                for item in structured.items:
                    if item.name and item.name != "TOTAL_ONLY":
                        self.trie.insert(item.name, receipt_id)
                
                # Index price
                if structured.total is not None:
                    self.price_index.add_receipt(receipt_id, structured.total)
            
            # Build price index
            self.price_index.build_index()
            
            self.loaded = True
            
            logger.info(f"✓ Metadata loaded: {len(self.metadata)} receipts")
            logger.info(f"✓ Trie stats: {self.trie.get_stats()}")
            logger.info(f"✓ Price stats: {self.price_index.get_stats()}")
            
        except Exception as e:
            logger.error(f"Failed to load metadata: {e}")
            raise
    
    def _parse_receipt_text(self, receipt_id: str, text: str) -> ReceiptMetadata:
        """Deprecated: use receipt_parser instead"""
        structured = self.receipt_parser.parse(receipt_id, text)
        return ReceiptMetadata(
            receipt_id=receipt_id,
            items=[it.to_dict() for it in structured.items],
            total=structured.total,
            subtotal=structured.subtotal,
            item_count=len(structured.items)
        )
    
    def _parse_number(self, text: str) -> Optional[float]:
        """Parse number from text (handle commas)"""
        try:
            return float(text.replace(',', ''))
        except:
            return None
    
    def get_receipt_metadata(self, receipt_id: str) -> Optional[ReceiptMetadata]:
        """Get metadata for specific receipt"""
        return self.metadata.get(receipt_id)
    
    def filter_by_price(
        self,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None
    ) -> List[str]:
        """
        Filter receipts by price range using binary search

        Args:
            min_price: Minimum price
            max_price: Maximum price

        Returns:
            List of receipt IDs

        Time Complexity: O(log n + k)
        """
        return self.price_index.find_in_range(min_price, max_price)

    def filter_by_item_price(
        self,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None
    ) -> List[str]:
        """
        Filter receipts by individual item prices (not just totals)

        Args:
            min_price: Minimum item price
            max_price: Maximum item price

        Returns:
            List of receipt IDs containing items in price range

        Time Complexity: O(n) where n = total items across all receipts
        """
        matching_receipts = set()

        for receipt_id, metadata in self.metadata.items():
            for item in metadata.items:
                if item.get('price'):
                    price = item['price']
                    if min_price and price > min_price:
                        matching_receipts.add(receipt_id)
                    elif max_price and price < max_price:
                        matching_receipts.add(receipt_id)
                    elif min_price is None and max_price is None:
                        # If no criteria, include all receipts with items
                        matching_receipts.add(receipt_id)

        return list(matching_receipts)
    
    def filter_by_items(self, item_names: List[str]) -> List[str]:
        """
        Filter receipts containing specific items using Trie
        
        Args:
            item_names: List of item names to search
            
        Returns:
            List of receipt IDs
            
        Time Complexity: O(m * l) where m = items, l = item length
        """
        return list(self.trie.get_receipt_ids_for_items(item_names))
    
    def get_top_expensive(self, k: int = 10) -> List[tuple]:
        """Get top K most expensive receipts"""
        return self.price_index.find_top_k(k)
    
    def get_top_cheap(self, k: int = 10) -> List[tuple]:
        """Get top K least expensive receipts"""
        return self.price_index.find_bottom_k(k)
    
    def search_item_prefix(self, prefix: str) -> List[Dict]:
        """Search items by prefix using Trie"""
        return self.trie.starts_with(prefix)
    
    def get_stats(self) -> Dict:
        """Get metadata statistics"""
        return {
            'total_receipts': len(self.metadata),
            'trie_stats': self.trie.get_stats(),
            'price_stats': self.price_index.get_stats()
        }