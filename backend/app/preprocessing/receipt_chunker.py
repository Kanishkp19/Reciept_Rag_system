from typing import List, Dict
from app.preprocessing.reciept_parser import StructuredReceipt

class ReceiptChunker:
    """
    Chunk receipts into semantic units
    
    Strategy:
    - Separate: items, totals, metadata
    - Embed each separately
    - More precise retrieval
    """
    
    def chunk_receipt(self, receipt: StructuredReceipt) -> List[Dict]:
        """
        Split receipt into semantic chunks
        
        Returns:
            List of chunks with text and metadata
        """
        chunks = []
        
        # Chunk 1: Summary
        summary_text = self._build_summary_chunk(receipt)
        chunks.append({
            'type': 'summary',
            'text': summary_text,
            'receipt_id': receipt.receipt_id
        })
        
        # Chunk 2: Items (if many, split further)
        if receipt.items:
            items_text = self._build_items_chunk(receipt.items)
            chunks.append({
                'type': 'items',
                'text': items_text,
                'receipt_id': receipt.receipt_id
            })
        
        # Chunk 3: Financial (totals)
        financial_text = self._build_financial_chunk(receipt)
        chunks.append({
            'type': 'financial',
            'text': financial_text,
            'receipt_id': receipt.receipt_id
        })
        
        return chunks
    
    def _build_summary_chunk(self, receipt: StructuredReceipt) -> str:
        """Build summary chunk"""
        parts = [f"Receipt {receipt.receipt_id}"]
        
        if receipt.total:
            parts.append(f"Total: {receipt.total:.0f} KRW")
        
        if receipt.items:
            parts.append(f"Items: {len(receipt.items)}")
        
        return ", ".join(parts)
    
    def _build_items_chunk(self, items: List) -> str:
        """Build items chunk"""
        item_texts = []
        for item in items[:10]:  # Limit to 10
            if item.name and item.price:
                item_texts.append(f"{item.name} ({item.price:.0f} KRW)")
            elif item.name:
                item_texts.append(item.name)
        
        return "Items: " + ", ".join(item_texts)
    
    def _build_financial_chunk(self, receipt: StructuredReceipt) -> str:
        """Build financial chunk"""
        parts = []
        
        if receipt.subtotal:
            parts.append(f"Subtotal: {receipt.subtotal:.0f}")
        if receipt.tax:
            parts.append(f"Tax: {receipt.tax:.0f}")
        if receipt.total:
            parts.append(f"Total: {receipt.total:.0f}")
        
        return ", ".join(parts) + " KRW"