"""
Main RAG engine combining retrieval and generation
"""
from typing import Dict, List, Optional
from app.core.embedder import Embedder
from app.core.retriever import Retriever
from app.core.generator import Generator
from app.utils.logger import get_logger

logger = get_logger()

class RAGEngine:
    """Main RAG engine orchestrating retrieval + generation"""
    
    def __init__(self):
        """Initialize RAG engine"""
        logger.info("Initializing RAG engine...")
        
        try:
            # Initialize components
            self.embedder = Embedder()
            self.retriever = Retriever(self.embedder)
            self.generator = Generator()
            
            logger.info("✅ RAG engine initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize RAG engine: {e}")
            raise
    
    def query(
        self, 
        question: str, 
        top_k: int = 5,
        generate_answer: bool = True
    ) -> Dict:
        """
        Process RAG query
        
        Args:
            question: User question
            top_k: Number of receipts to retrieve
            generate_answer: Whether to generate answer (True) or just retrieve (False)
            
        Returns:
            Dictionary with query results
        """
        logger.info(f"Processing query: '{question}' (top_k={top_k}, generate={generate_answer})")
        
        try:
            # Step 1: Retrieve relevant receipts
            retrieved_receipts = self.retriever.retrieve(question, top_k=top_k)
            
            result = {
                'query': question,
                'retrieved_receipts': retrieved_receipts,
                'num_retrieved': len(retrieved_receipts)
            }
            
            # Step 2: Generate answer if requested
            if generate_answer and retrieved_receipts:
                answer = self.generator.generate(question, retrieved_receipts)
                result['answer'] = answer
            else:
                result['answer'] = None
            
            logger.info("✓ Query processed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Query processing failed: {e}")
            raise
    
    def retrieve_only(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Retrieval only (no generation)
        
        Args:
            query: Search query
            top_k: Number of results
            
        Returns:
            List of retrieved receipts
        """
        return self.retriever.retrieve(query, top_k=top_k)
    
    def get_health(self) -> Dict:
        """
        Get health status of all components
        
        Returns:
            Health status dictionary
        """
        try:
            retriever_stats = self.retriever.get_stats()
            generator_health = self.generator.check_health()
            
            return {
                'status': 'healthy',
                'retriever': {
                    'status': 'healthy',
                    'total_vectors': retriever_stats['total_vectors'],
                    'total_receipts': retriever_stats['total_receipts'],
                    'embedding_dimension': retriever_stats['embedding_dimension']
                },
                'generator': generator_health
            }
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e)
            }