from sentence_transformers import CrossEncoder
from typing import List, Dict
from app.utils.logger import get_logger

logger = get_logger()

class Reranker:
    """Re-rank retrieved results using cross-encoder"""
    
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        logger.info(f"Loading cross-encoder: {model_name}")
        self.model = CrossEncoder(model_name)
        logger.info("✓ Reranker loaded")
    
    def rerank(
        self, 
        query: str, 
        results: List[Dict], 
        top_k: int = None
    ) -> List[Dict]:
        """
        Re-rank results using cross-encoder scores
        
        Args:
            query: Original query
            results: Retrieved results
            top_k: Number of top results to return
            
        Returns:
            Re-ranked results
        """
        if not results:
            return results
        
        # Prepare pairs for cross-encoder
        pairs = [(query, r['text']) for r in results]
        
        # Get cross-encoder scores
        scores = self.model.predict(pairs)
        
        # Add scores to results
        for result, score in zip(results, scores):
            result['rerank_score'] = float(score)
            result['original_rank'] = result['rank']
        
        # Re-sort by rerank_score
        reranked = sorted(results, key=lambda x: x['rerank_score'], reverse=True)
        
        # Update ranks
        for i, result in enumerate(reranked, 1):
            result['rank'] = i
        
        logger.info(f"Re-ranked {len(results)} results")
        
        return reranked[:top_k] if top_k else reranked