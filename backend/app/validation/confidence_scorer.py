from typing import Dict, List
from app.preprocessing.reciept_parser import StructuredReceipt
from app.routing.query_router import ProcessingStrategy

class ConfidenceScorer:
    """Calculate and report confidence in answers"""
    
    def score_answer(
        self,
        question: str,
        answer: str,
        receipts: List[StructuredReceipt],
        query_route: Dict
    ) -> Dict:
        """
        Calculate overall confidence
        
        Returns:
            {
                'confidence': float (0-1),
                'factors': dict of contributing factors,
                'recommendation': str
            }
        """
        # 1. Data Quality (avg receipt confidence)
        data_quality = 0.0
        parsing_reliability = 0.0
        
        if receipts:
            data_quality = sum(r.confidence for r in receipts) / len(receipts)
            
            # Estimate parsing reliability from receipt metadata
            qualities = {'high': 1.0, 'medium': 0.7, 'low': 0.4, 'unknown': 0.5}
            parsing_scores = [qualities.get(r.extraction_quality, 0.5) for r in receipts]
            parsing_reliability = sum(parsing_scores) / len(receipts)
        elif query_route.get('strategy') == ProcessingStrategy.NUMERIC_FILTER:
            # If no receipts matched in DSA, we are confident in that "None" result 
            # if the router was confident (0.85+).
            data_quality = 0.85
            parsing_reliability = 0.85
            
        # 2. Filter Accuracy (DSA is 1.0)
        filter_accuracy = 1.0 if query_route.get('strategy') == ProcessingStrategy.NUMERIC_FILTER else 0.7
        
        # Weighted Score
        weights = {
            'data_quality': 0.4,
            'parsing_reliability': 0.3,
            'filter_accuracy': 0.3
        }
        
        overall = (
            data_quality * weights['data_quality'] +
            parsing_reliability * weights['parsing_reliability'] +
            filter_accuracy * weights['filter_accuracy']
        )
        
        factors = {
            'data_quality': data_quality,
            'parsing_reliability': parsing_reliability,
            'filter_accuracy': filter_accuracy
        }

        if overall >= 0.8:
            recommendation = "High confidence - answer is reliable"
        elif overall >= 0.6:
            recommendation = "Medium confidence - answer is likely correct"
        elif overall >= 0.4:
            recommendation = "Low confidence - verify answer independently"
        else:
            recommendation = "Very low confidence - answer may be unreliable"
        
        return {
            'confidence': overall,
            'factors': factors,
            'recommendation': recommendation
        }