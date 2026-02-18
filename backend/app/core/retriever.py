"""
FAISS-based retrieval system
"""
import faiss
import json
import numpy as np
from pathlib import Path
from typing import List, Dict
from app.config import settings
from app.core.embedder import Embedder
from app.utils.text_cleaner import clean_donut_text, clean_ocr_text
from app.utils.logger import get_logger

logger = get_logger()

class Retriever:
    """FAISS-based vector retrieval"""
    
    def __init__(self, embedder: Embedder):
        """
        Initialize retriever
        
        Args:
            embedder: Embedder instance for query encoding
        """
        self.embedder = embedder
        self.index = None
        self.metadata = None
        
        self._load_index()
        self._load_metadata()
    
    def _load_index(self):
        """Load FAISS index"""
        index_path = Path(settings.VECTOR_STORE_PATH) if isinstance(settings.VECTOR_STORE_PATH, str) else settings.VECTOR_STORE_PATH
        
        if not index_path.exists():
            logger.error(f"FAISS index not found at {index_path}")
            raise FileNotFoundError(f"FAISS index not found: {index_path}")
        
        logger.info(f"Loading FAISS index from {index_path}")
        
        try:
            self.index = faiss.read_index(str(index_path))
            logger.info(f"✓ FAISS index loaded: {self.index.ntotal} vectors")
        except Exception as e:
            logger.error(f"Failed to load FAISS index: {e}")
            raise
    
    def _load_metadata(self):
        """Load receipt metadata"""
        metadata_path = Path(settings.METADATA_PATH) if isinstance(settings.METADATA_PATH, str) else settings.METADATA_PATH
        
        if not metadata_path.exists():
            logger.error(f"Metadata not found at {metadata_path}")
            raise FileNotFoundError(f"Metadata not found: {metadata_path}")
        
        logger.info(f"Loading metadata from {metadata_path}")
        
        try:
            with open(metadata_path, 'r') as f:
                self.metadata = json.load(f)
            
            logger.info(f"✓ Metadata loaded: {len(self.metadata)} receipts")
        except Exception as e:
            logger.error(f"Failed to load metadata: {e}")
            raise
    
    def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Retrieve relevant receipts
        
        Args:
            query: Search query
            top_k: Number of results to return
            
        Returns:
            List of retrieved receipts with scores
        """
        logger.info(f"Retrieving for query: '{query}' (top_k={top_k})")
        
        try:
            # Encode query
            query_embedding = self.embedder.encode(query, normalize=True)
            
            # Ensure 2D array for FAISS
            if query_embedding.ndim == 1:
                query_embedding = query_embedding.reshape(1, -1)
            
            # Search FAISS index
            distances, indices = self.index.search(query_embedding, top_k)
            
            # Format results
            results = []
            for rank, (score, idx) in enumerate(zip(distances[0], indices[0]), 1):
                if idx < len(self.metadata):
                    receipt = self.metadata[idx]
                    
                    results.append({
                        'rank': rank,
                        'score': float(score),
                        'receipt_id': receipt['id'],
                        'text': clean_ocr_text(receipt['text']),
                        'raw_text': receipt['text'],
                        'split': receipt.get('split', 'unknown')
                    })
            
            logger.info(f"✓ Retrieved {len(results)} receipts")
            return results
            
        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            raise
    
    def get_stats(self) -> Dict:
        """Get retriever statistics"""
        return {
            'total_vectors': self.index.ntotal if self.index else 0,
            'total_receipts': len(self.metadata) if self.metadata else 0,
            'embedding_dimension': self.embedder.get_dimension()
        }