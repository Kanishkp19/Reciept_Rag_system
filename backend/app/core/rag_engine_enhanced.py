from typing import Dict, List, Optional
from app.core.rag_engine import RAGEngine
from app.preprocessing.text_processor import AdvancedTextProcessor
from app.preprocessing.reciept_parser import ReceiptParser
from app.routing.query_router import QueryRouter
from app.validation.validator import NumericValidator
from app.postprocessing.answer_verifier import AnswerVerifier
from app.postprocessing.evidence_builder import EvidenceBuilder
from app.validation.confidence_scorer import ConfidenceScorer
from app.dsa.store import DSAStore
from app.routing.query_router import ProcessingStrategy
from app.utils.logger import get_logger

logger = get_logger()

class EnhancedRAGEngine(RAGEngine):
    """RAG with all 10 issues fixed"""
    
    def __init__(self):
        super().__init__()
        
        # Initialize all enhancement components
        self.text_processor = AdvancedTextProcessor()
        self.receipt_parser = ReceiptParser()
        self.query_router = QueryRouter()
        self.validator = NumericValidator()
        self.answer_verifier = AnswerVerifier()
        self.evidence_builder = EvidenceBuilder()
        self.confidence_scorer = ConfidenceScorer()
        # Initialize DSA store and structured data
        self.dsa_store = DSAStore()
        self.structured_receipts = {}
        
        # Parse all receipts into structured format
        self._parse_all_receipts()
    
    def _parse_all_receipts(self):
        """Parse and index all receipts for DSA"""
        for receipt_meta in self.retriever.metadata:
            receipt_id = receipt_meta['id']
            raw_text = receipt_meta['text']
            
            structured = self.receipt_parser.parse(receipt_id, raw_text)
            self.structured_receipts[receipt_id] = structured
            self.dsa_store.add_receipt(structured)
    
    def query(self, question: str, top_k: int = 5, generate_answer: bool = True) -> Dict:
        """
        Enhanced query with DSA filtering and Gold Standard output.
        LLM is only used for explanation, never for numeric logic.
        """
        
        # 1. Route query
        route = self.query_router.route(question)
        
        # 2. Execute based on route
        if route.strategy == ProcessingStrategy.NUMERIC_FILTER:
            # Use DSA filtering only
            results = self._numeric_query(question, route, top_k)
        elif route.strategy == ProcessingStrategy.AGGREGATION:
            # Compute from metadata
            results = self._aggregation_query(question, route)
        elif route.strategy == ProcessingStrategy.HYBRID:
            # Hybrid
            results = self._hybrid_query(question, route, top_k)
        else:
            # Fallback to standard retriever
            retrieved = self.retriever.retrieve(question, top_k=top_k)
            results = {'retrieved_receipts': retrieved}
        
        # 3. Get structured receipts
        structured_receipts = [
            self.structured_receipts[r['receipt_id']]
            for r in results['retrieved_receipts']
            if r['receipt_id'] in self.structured_receipts
        ]
        
        # 4. Generate answer (OPTIONAL LLM)
        answer = "No detailed explanation generated."
        intent = self.query_router.parser.parse(question)
        min_threshold = intent.filters.get('min_price')
        
        # OPTIMIZATION: If we have high confidence numeric results, we might SKIP the LLM
        # "DSA answer exists? Yes -> return"
        dsa_success = (route.strategy == ProcessingStrategy.NUMERIC_FILTER 
                      and len(results.get('retrieved_receipts', [])) > 0)
                      
        if dsa_success and generate_answer:
             # Create deterministic answer without LLM
             count = len(results['retrieved_receipts'])
             answer = f"Found {count} receipt(s) with items priced above {min_threshold:,} KRW. All results are verified through deterministic filtering."
             # Detail the first few matches
             for i, r in enumerate(results['retrieved_receipts'][:3]):
                 price = r.get('price', 'N/A')
                 answer += f"\n- Receipt {r['receipt_id']}: {price:,.0f} KRW"
             
             # We set route.use_llm to False for tracking
             route.use_llm = False
             
        if not dsa_success and route.strategy == ProcessingStrategy.NUMERIC_FILTER:
             answer = f"No receipts were found with items matching the numeric condition ({min_threshold:,} KRW)."
             route.use_llm = False

        # Only call LLM if we didn't purely rely on DSA or if semantic explanation is needed
        # AND it is not a pure numeric filter that already failed (Fail-Closed)
        if (not dsa_success or route.strategy == ProcessingStrategy.HYBRID) and route.use_llm and generate_answer:
            try:
                # STRICT LLM RULE: Filter context based on strategy
                if route.strategy in [ProcessingStrategy.NUMERIC_FILTER, ProcessingStrategy.HYBRID]:
                    clean_context = []
                    for r in results['retrieved_receipts']:
                        # Only pass what we have verified
                        filtered_item = {
                            'receipt_id': r.get('receipt_id'),
                            'price': r.get('price'),
                        }
                        
                        # Try to find the specific item name from structured data
                        if r.get('text') and isinstance(r['text'], dict):
                            items = r['text'].get('items', [])
                            for item in items:
                                if item.get('price') == r.get('price'):
                                    filtered_item['item_name'] = item.get('name')
                                    break
                        
                        # Create synthetic text for LLM (STRICT MODE)
                        item_display = filtered_item.get('item_name', 'Inferred item')
                        price_display = f"{filtered_item.get('price', 0):,.0f} KRW"
                        filtered_item['text'] = f"Item: {item_display}, Price: {price_display}"
                        
                        clean_context.append(filtered_item)
                    
                    answer = self.generator.generate(question, clean_context)
                else:
                    # Semantic search can see full context
                    answer = self.generator.generate(question, results['retrieved_receipts'])

            except Exception as e:
                logger.error(f"Generation failed: {e}")
        
        # 5. Verify answer
        verification = self.answer_verifier.verify_answer(
            question, answer, structured_receipts, route.query_type.value
        )
        
        # 6. Build evidence
        min_price = intent.filters.get('min_price')
        evidence = self.evidence_builder.build_evidence(
            question, verification['corrected_answer'], structured_receipts,
            min_price_threshold=min_price
        )
        
        # 7. Calculate confidence
        confidence_result = self.confidence_scorer.score_answer(
            question, answer, structured_receipts, route.__dict__
        )
        confidence = round(confidence_result['confidence'], 2) if isinstance(confidence_result, dict) else round(confidence_result, 2)

        # 8. Format Gold Standard Response
        formatted_results = []
        for r in results.get('retrieved_receipts', []):
            formatted_results.append({
                "receipt_id": r['receipt_id'],
                "price": f"{r.get('price', 0):,.0f} KRW"
            })

        # FINAL DISCIPLINE: Hard Confidence Floor (Issue #3)
        # If confidence is low, refuses to provide the potentially hallucinated answer.
        final_answer = answer
        final_results = formatted_results
        
        if confidence < 0.65:
            logger.warning(f"BLOCKING output due to low confidence: {confidence}")
            final_answer = "Insufficient confidence to provide a reliable answer for this query. The data quality or parsing reliability on the relevant receipts is too low."
            final_results = []
            # Optionally clear context for evidence
            evidence['evidence'] = "Evidence suppressed due to low confidence."

        return {
            "query": question,
            "answer": final_answer,
            "results": final_results,
            "evidence": evidence['evidence'],
            "confidence": confidence,
            "processing": {
                "used_llm": route.use_llm if confidence >= 0.65 else False,
                "used_dsa": (route.strategy == ProcessingStrategy.NUMERIC_FILTER or route.strategy == ProcessingStrategy.HYBRID) if confidence >= 0.65 else False,
                "used_vector_search": route.use_vector_search if confidence >= 0.65 else False
            }
        }

    def _numeric_query(self, question: str, route, top_k: int) -> Dict:
        """
        Execute numeric filtering using pure DSA with smart price selection.
        ENFORCES: Truth-First Contract (No Inferred, No Totals in Item search, No Duplicates)
        """
        intent = self.query_router.parser.parse(question)
        min_threshold = intent.filters.get('min_price', 0)
        
        all_matches = []
        # Use unit_price for threshold comparisons as requested
        filter_field = "unit_price" if ("item" in question.lower() or "cost" in question.lower()) else "price"
        
        if 'min_price' in intent.filters:
            all_matches.extend(self.dsa_store.filter_by_price(">", intent.filters['min_price'], field=filter_field))
        
        if 'max_price' in intent.filters:
            all_matches.extend(self.dsa_store.filter_by_price("<", intent.filters['max_price'], field=filter_field))
        
        # Rule 1 & 3: Filter matches by Truth Criteria
        # "Inferred items never reach output" & "Totals != Items"
        filtered_matches = []
        for m in all_matches:
            # 1. Reject Inferred
            if m.get('is_inferred'):
                continue
            # 2. Reject Totals (if we're looking for items)
            # Heuristic: Most price-related questions ("items cost > X") are about items.
            if m.get('is_total') and ("item" in question.lower() or "cost" in question.lower()):
                continue
            filtered_matches.append(m)

        # Rule 4: Deduplicate Results (ReceiptID + Price)
        receipt_groups = {}
        seen_keys = set()
        
        for m in filtered_matches:
            rid = m['receipt_id']
            price = m['price']
            key = (rid, price)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            
            if rid not in receipt_groups:
                receipt_groups[rid] = []
            receipt_groups[rid].append(price)
        
        retrieved = []
        for rid, prices in receipt_groups.items():
            # Select the Best match (already filtered for non-inferred/non-total)
            best_price = self._select_best_price(prices, min_threshold)
            
            structured = self.structured_receipts.get(rid)
            if not structured:
                continue
                
            # Rule 2: HARD CONFIDENCE FLOOR (Issue #3)
            # "Deterministic numeric answers must be high quality"
            if structured.confidence < 0.65:
                 logger.debug(f"Discarding {rid} due to low confidence: {structured.confidence}")
                 continue

            retrieved.append({
                'receipt_id': rid,
                'price': best_price,
                'score': 1.0,
                'text': structured.to_dict()
            })
            
        # Sort by price descending
        retrieved.sort(key=lambda x: x['price'], reverse=True)
        
        return {
            'retrieved_receipts': retrieved[:top_k]
        }

    def _select_best_price(self, prices: List[float], threshold: float) -> float:
        """
        Apply selection rules:
        1. Ignore absurd magnitudes (> 1M)
        2. Prefer prices near query threshold
        """
        valid_prices = [p for p in prices if p <= 1_000_000]
        if not valid_prices:
            return max(prices) if prices else 0
            
        # Prefer the one closest to threshold (but above it if min_threshold exists)
        # For "more than 50,000", if we have 50,500 and 65,000, 50,500 is often the target item
        # whereas 65,000 might be a misparsed total or other noise.
        # But if the user wants "items > x", they usually want the items.
        
        # Rule: Closest to threshold
        return min(valid_prices, key=lambda p: abs(p - threshold))

    def _hybrid_query(self, question: str, route, top_k: int) -> Dict:
        """Combine numeric filtering and semantic search"""
        # First filter numerically if possible
        numeric_results = self._numeric_query(question, route, top_k=100) # Get more candidates
        
        if numeric_results['retrieved_receipts']:
            # If we have numeric matches, semantic search among them would be ideal,
            # but for now we just return them or merge with vector search.
            return numeric_results
            
        # Fallback to pure semantic if no numeric filters matched
        retrieved = self.retriever.retrieve(question, top_k=top_k)
        return {'retrieved_receipts': retrieved}

    def _aggregation_query(self, question: str, route) -> Dict:
        """Compute statistical answers directly from DSA store"""
        receipts = [self.structured_receipts[rid] for rid in self.structured_receipts]
        
        if "average" in question.lower() or "mean" in question.lower():
            all_prices = []
            for r in receipts:
                for item in r.items:
                    if item.price:
                        all_prices.append(item.price)
            avg = sum(all_prices) / len(all_prices) if all_prices else 0
            return {
                'retrieved_receipts': [],
                'answer': f"The average item price is {avg:,.0f} KRW."
            }
        
        return {
            'retrieved_receipts': [],
            'answer': "I found information on several receipts."
        }

    def retrieve_only(self, query: str, top_k: int = 5) -> List[Dict]:
        """Retrieval only (no generation) for API compatibility"""
        return self.retriever.retrieve(query, top_k=top_k)

    def get_health(self) -> Dict:
        """Get health status of all components for API compatibility"""
        try:
            retriever_stats = self.retriever.get_stats()
            # Generator check might be slow
            generator_health = self.generator.check_health()
            
            return {
                "status": "healthy" if generator_health.get("status") == "active" else "degraded",
                "retriever": retriever_stats,
                "generator": generator_health
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e)
            }