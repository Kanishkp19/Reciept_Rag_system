from typing import List, Dict, Optional
from app.preprocessing.reciept_parser import StructuredReceipt

class EvidenceBuilder:
    """Build explicit evidence chains"""
    
    def build_evidence(
        self,
        question: str,
        answer: str,
        receipts: List[StructuredReceipt],
        min_price_threshold: Optional[float] = None,
        max_price_threshold: Optional[float] = None
    ) -> Dict:
        """
        Build structured evidence filtered by query context.
        """
        evidence_items = []
        
        for receipt in receipts[:5]:
            if receipt.confidence < 0.3:
                continue  # Skip low-quality receipts
            
            # Build evidence item
            item = {
                'receipt_id': receipt.receipt_id,
                'confidence': receipt.confidence,
                'data_quality': receipt.extraction_quality,
                'facts': []
            }
            
            # Add verifiable facts filtered by question context
            # Fix: If it's an item query, exclude the aggregate receipt total from evidence facts
            is_item_query = "item" in question.lower() or "cost" in question.lower()
            
            if receipt.total and not is_item_query:
                # Only show total if it matches the threshold or no threshold exists
                if min_price_threshold is None or receipt.total >= min_price_threshold:
                    item['facts'].append({
                        'field': 'total',
                        'value': receipt.total,
                        'verified': True
                    })
            
            if receipt.items:
                for line_item in receipt.items:
                    if line_item.price:
                        # FILTER 1: Truth-First Rejection (Inferred)
                        if line_item.is_inferred:
                            continue
                            
                        # FILTER 2: Totals != Items
                        if line_item.is_total:
                            continue

                        # FILTER 3: Evidence must support, not contradict, the answer
                        if min_price_threshold and line_item.price < min_price_threshold:
                            continue
                            
                        item['facts'].append({
                            'field': 'item',
                            'name': line_item.name,
                            'price': line_item.price,
                            'verified': True,
                            'confidence': line_item.confidence if hasattr(line_item, 'confidence') else receipt.confidence,
                            'source_text': line_item.raw_text if hasattr(line_item, 'raw_text') else f"{line_item.name}: {line_item.price}"
                        })
            
            if item['facts']:
                evidence_items.append(item)
        
        # Calculate evidence quality
        if evidence_items:
            avg_confidence = sum(e['confidence'] for e in evidence_items) / len(evidence_items)
            evidence_quality = avg_confidence
        else:
            evidence_quality = 0.0
        
        # Format evidence for display
        formatted_evidence = self._format_evidence(evidence_items)
        
        return {
            'answer': answer,
            'evidence': formatted_evidence,
            'evidence_quality': evidence_quality,
            'evidence_count': len(evidence_items)
        }
    
    def _format_evidence(self, evidence_items: List[Dict]) -> str:
        """Format evidence for human reading"""
        lines = ["**Evidence:**"]
        
        for i, item in enumerate(evidence_items, 1):
            lines.append(f"\n{i}. Receipt {item['receipt_id']} (confidence: {item['confidence']:.0%})")
            
            for fact in item['facts'][:3]:
                if fact['field'] == 'total':
                    lines.append(f"   - Total: {fact['value']:.0f} KRW")
                elif fact['field'] == 'item':
                    lines.append(f"   - {fact['name']}: {fact['price']:.0f} KRW")
        
        return "\n".join(lines)