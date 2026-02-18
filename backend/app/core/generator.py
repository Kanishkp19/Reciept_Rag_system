"""
LLM-based answer generation using Ollama
"""
import requests
from typing import List, Dict, Optional
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger()

class Generator:
    """Ollama-based answer generator"""
    
    def __init__(self):
        """Initialize generator"""
        self.api_url = f"{settings.OLLAMA_HOST}/api/generate"
        self.model = settings.OLLAMA_MODEL
        logger.info(f"Generator initialized with model: {self.model}")
    
    def _build_prompt(self, query: str, context_receipts: List[Dict]) -> str:
        """
        Build prompt for LLM
        """
        # Build context from receipts
        context_parts = []
        for i, receipt in enumerate(context_receipts[:settings.MAX_CONTEXT_RECEIPTS], 1):
            context_parts.append(
                f"--- RECEIPT_ID: {receipt['receipt_id']} ---\n{receipt['text']}\n"
            )
        
        context = "\n".join(context_parts)
        
        # Create prompt
        prompt = f"""You are a specialized assistant for the "Receipt RAG System". Your goal is to analyze provided OCR text from receipts and answer the user question with 100% factual accuracy.

KNOWLEDGE BASE (Receipts):
{context}

USER QUESTION: {query}

CRITICAL INSTRUCTIONS:
1. CITATION: You MUST always refer to receipts by their full ID (e.g. receipt_00123). Never use generic names like "Receipt 1" or "the first receipt".
2. TRUTH-FIRST: If the OCR text is noisy/unclear and you cannot find the answer, state "I cannot find specific information in the provided receipts to answer this."
3. FORMATTING: Use bullet points for comparisons. Highlight prices in KRW.
4. CONCISION: Keep your response under 4 sentences unless a list is required.
5. NO HALLUCINATION: Do not invent names, dates, or items not explicitly visible in the text above.

FINAL RESPONSE:"""
        
        return prompt
    
    def generate(
        self, 
        query: str, 
        context_receipts: List[Dict],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Generate answer using Ollama
        
        Args:
            query: User query
            context_receipts: Retrieved receipts for context
            temperature: Sampling temperature (default from config)
            max_tokens: Max tokens to generate (default from config)
            
        Returns:
            Generated answer
        """
        logger.info(f"Generating answer for query: '{query}'")
        
        # Build prompt
        prompt = self._build_prompt(query, context_receipts)
        
        # Prepare request
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature or settings.LLM_TEMPERATURE,
                "num_predict": max_tokens or settings.LLM_MAX_TOKENS
            }
        }
        
        try:
            # Call Ollama API
            response = requests.post(
                self.api_url,
                json=payload,
                timeout=settings.OLLAMA_TIMEOUT
            )
            
            if response.status_code == 200:
                result = response.json()
                answer = result.get('response', '').strip()
                
                if answer:
                    logger.info("✓ Answer generated successfully")
                    return answer
                else:
                    logger.warning("Empty response from Ollama")
                    return "I couldn't generate an answer. Please try again."
            else:
                logger.error(f"Ollama API error: {response.status_code}")
                return f"Error: Ollama API returned status {response.status_code}"
                
        except requests.exceptions.ConnectionError:
            logger.error("Cannot connect to Ollama")
            return "⚠️ Ollama is not running. Please start Ollama with: ollama serve"
        except requests.exceptions.Timeout:
            logger.error("Ollama request timeout")
            return "⚠️ Request timeout. The query took too long to process."
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            return f"Error generating answer: {str(e)}"

    def generate_stream(
        self,
        query: str,
        context_receipts: List[Dict],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ):
        """
        Stream answer tokens from Ollama using the streaming API.

        Yields:
            str: Individual token chunks as they arrive from the LLM.
        """
        import json as _json

        prompt = self._build_prompt(query, context_receipts)
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": temperature or settings.LLM_TEMPERATURE,
                "num_predict": max_tokens or settings.LLM_MAX_TOKENS,
            },
        }

        try:
            with requests.post(
                self.api_url,
                json=payload,
                stream=True,
                timeout=settings.OLLAMA_TIMEOUT,
            ) as resp:
                if resp.status_code != 200:
                    yield f"⚠️ Ollama error: {resp.status_code}"
                    return
                for line in resp.iter_lines():
                    if line:
                        try:
                            chunk = _json.loads(line)
                            token = chunk.get("response", "")
                            if token:
                                yield token
                            if chunk.get("done"):
                                break
                        except _json.JSONDecodeError:
                            continue
        except requests.exceptions.ConnectionError:
            yield "⚠️ Ollama is not running. Please start Ollama with: ollama serve"
        except Exception as e:
            yield f"⚠️ Streaming error: {e}"

    def check_health(self) -> Dict:
        """
        Check if Ollama is running and accessible
        
        Returns:
            Health status dictionary
        """
        try:
            # Try to get model list
            response = requests.get(
                f"{settings.OLLAMA_HOST}/api/tags",
                timeout=5
            )
            
            if response.status_code == 200:
                models = response.json().get('models', [])
                model_names = [m['name'] for m in models]
                
                return {
                    'status': 'healthy',
                    'available_models': model_names,
                    'configured_model': self.model,
                    'model_loaded': self.model in model_names
                }
            else:
                return {
                    'status': 'unhealthy',
                    'error': f"Status code: {response.status_code}"
                }
                
        except requests.exceptions.ConnectionError:
            return {
                'status': 'down',
                'error': 'Cannot connect to Ollama. Is it running?'
            }
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e)
            }