"""
Text embedding using SentenceTransformers
"""
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List, Union
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger()

class Embedder:
    """Text embedder using SentenceTransformers"""
    
    def __init__(self):
        """Initialize embedding model"""
        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        
        try:
            self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
            self.dimension = self.model.get_sentence_embedding_dimension()
            
            logger.info(f"✓ Embedding model loaded (dimension: {self.dimension})")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise
    
    def encode(
        self, 
        texts: Union[str, List[str]], 
        batch_size: int = 32,
        normalize: bool = True
    ) -> np.ndarray:
        """
        Encode texts to embeddings
        
        Args:
            texts: Single text or list of texts
            batch_size: Batch size for encoding
            normalize: Whether to L2 normalize embeddings
            
        Returns:
            Numpy array of embeddings
        """
        if isinstance(texts, str):
            texts = [texts]
        
        try:
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                normalize_embeddings=normalize,
                show_progress_bar=False
            )
            
            return embeddings.astype('float32')
            
        except Exception as e:
            logger.error(f"Encoding failed: {e}")
            raise
    
    def get_dimension(self) -> int:
        """Get embedding dimension"""
        return self.dimension