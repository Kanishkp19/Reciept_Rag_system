import time
from typing import Dict, List
import requests

from app.core.rag_engine import RAGEngine
from app.core.query_parser import QueryParser, QueryIntent
from app.core.query_router import QueryRouter, RouteType
from app.core.hybrid_retriever import HybridRetriever
from app.core.reranker import Reranker
from app.core.currency_normalizer import CurrencyNormalizer
from app.core.metrics_tracker import get_metrics_tracker
from app.services.metadata_service import MetadataService
from app.dsa.lru_cache import QueryCache
from app.utils.logger import get_logger
from app.config import settings
from app.postprocessing.answer_verifier import AnswerVerifier
from app.postprocessing.evidence_builder import EvidenceBuilder
from app.preprocessing.reciept_parser import StructuredReceipt, ReceiptParser

logger = get_logger()

class EnhancedRAGEngine(RAGEngine):
    """Phase 3 RAG with DSA optimizations"""
    
    def __init__(self):
        # Initialize Phase 2 components
        super().__init__()
        
        # Initialize Phase 3 components
        logger.info("Initializing Phase 3 enhancements...")
        
        self.query_parser = QueryParser()
        self.query_router = QueryRouter()          # ← Formal routing layer
        self.currency_normalizer = CurrencyNormalizer()  # ← Multi-currency
        self.metrics = get_metrics_tracker()       # ← Evaluation metrics
        self.metadata_service = MetadataService()
        self.metadata_service.load_metadata()
        
        self.hybrid_retriever = HybridRetriever(
            self.retriever,
            self.metadata_service,
            self.query_parser
        )
        
        self.reranker = Reranker()
        self.cache = QueryCache(capacity=100, default_ttl=3600)
        self.receipt_parser = ReceiptParser()
        self.answer_verifier = AnswerVerifier()
        self.evidence_builder = EvidenceBuilder()

        logger.info("✅ Phase 3 enhancements loaded (QueryRouter + MetricsTracker + CurrencyNormalizer)")
    
    def query(
        self,
        question: str,
        top_k: int = 5,
        generate_answer: bool = True,
        use_cache: bool = True,
        use_reranker: bool = True
    ) -> Dict:
        """Enhanced query with Phase 3 features"""
        
        t_start = time.monotonic()
        logger.info(f"Query called with generate_answer={generate_answer}")
        
        # ── Formal routing decision ────────────────────────────────────
        decision = self.query_router.route(question)
        intent = decision.intent
        logger.info(f"🗺  Route: {decision.route_type.value} — {decision.reason}")
        
        # SHORT-CIRCUIT: If retrieve_only, skip everything expensive
        if not generate_answer:
            logger.info("⚡ Retrieve-only mode: skipping reranker and generation")
            retrieved = self.retriever.retrieve(question, top_k=top_k)
            formatted_results = self._format_results_for_frontend(retrieved)
            return {
                'query': question,
                'results': formatted_results,
                'num_retrieved': len(retrieved),
                'skipped_generation': True,
                'route_type': decision.route_type.value,
                'processing': {
                    'used_llm': False,
                    'used_dsa': False,
                    'used_vector_search': True
                }
            }
        
        # Check cache first (only for full queries)
        cache_hit = False
        if use_cache:
            cached = self.cache.get_result(question)
            if cached:
                logger.info("✓ Cache hit")
                cache_hit = True
                latency_ms = (time.monotonic() - t_start) * 1000
                self.metrics.record_query(
                    query=question,
                    route_type=decision.route_type.value,
                    latency_ms=latency_ms,
                    confidence=cached.get('confidence', 0.0),
                    cache_hit=True,
                    num_results=len(cached.get('results', [])),
                )
                return cached
        
        # ── Retrieval (driven by route decision) ──────────────────────
        if decision.route_type == RouteType.DIRECT_LOOKUP:
            logger.info(f"🎯 Direct ID lookup: {intent.filters.get('receipt_ids')}")
            retrieved = []
            for rid in intent.filters.get('receipt_ids', []):
                meta = self.metadata_service.get_receipt_metadata(rid)
                if meta:
                    retrieved.append({
                        'receipt_id': rid,
                        'text': meta.text if hasattr(meta, 'text') else (meta.items[0]['name'] if meta.items else "Empty receipt"),
                        'score': 1.0,
                        'rank': 1
                    })
            use_reranker = False # No need to rerank direct ID lookups
        else:
            retrieved = self.hybrid_retriever.retrieve(
                question,
                top_k=top_k * 2  # Get more for reranking
            )
        
        # Re-rank if enabled
        if use_reranker and retrieved:
            retrieved = self.reranker.rerank(question, retrieved, top_k=top_k)
        elif not intent.query_type.value == 'id_search':
            retrieved = retrieved[:top_k]
        
        # Format results for frontend
        formatted_results = self._format_results_for_frontend(retrieved)
        
        result = {
            'query': question,
            'query_intent': {
                'type': intent.query_type.value,
                'filters': intent.filters
            },
            'route_type': decision.route_type.value,
            'route_reason': decision.reason,
            'results': formatted_results,
            'num_retrieved': len(retrieved),
            'processing': {
                'used_llm': decision.route_type == RouteType.SEMANTIC_RAG,
                'used_dsa': decision.route_type == RouteType.STRUCTURED_SEARCH,
                'used_vector_search': decision.route_type != RouteType.DIRECT_LOOKUP,
                'used_direct_lookup': decision.route_type == RouteType.DIRECT_LOOKUP,
            }
        }
        
        # Generate answer
        if generate_answer and retrieved:
            answer_data = self._generate_verified_answer(question, retrieved, intent)
            result.update(answer_data)
        
        # Cache result
        if use_cache:
            self.cache.cache_result(question, result)
        
        # Record metrics
        latency_ms = (time.monotonic() - t_start) * 1000
        self.metrics.record_query(
            query=question,
            route_type=decision.route_type.value,
            latency_ms=latency_ms,
            confidence=result.get('confidence', 0.0),
            cache_hit=False,
            num_results=len(retrieved),
        )
        
        return result

    def _format_results_for_frontend(self, retrieved: List[Dict]) -> List[Dict]:
        """Format retrieved receipts with metadata for frontend"""
        formatted = []
        for r in retrieved:
            # Get metadata for price
            metadata = self.metadata_service.get_receipt_metadata(r['receipt_id'])
            price_str = "Unknown"
            if metadata and metadata.total:
                price_str = f"{metadata.total:,.0f} KRW"
            
            formatted_result = {
                'receipt_id': r['receipt_id'],
                'score': r['score'],
                'rank': r['rank'],
                'text': r['text'],
                'price': price_str,
                'split': r.get('split', 'train')
            }
            formatted.append(formatted_result)
        return formatted
    
    def _generate_verified_answer(
        self,
        query: str,
        receipts: List[Dict],
        intent: QueryIntent
    ) -> Dict:
        """Generate answer using structured data extraction, not LLM hallucination"""
        
        # Convert receipts to StructuredReceipt objects
        structured_receipts = []
        for receipt in receipts:
            # Parse receipt text into structured data
            structured = self.receipt_parser.parse(
                receipt_id=receipt['receipt_id'],
                raw_text=receipt['text']
            )
            structured_receipts.append(structured)

        # For factual queries, extract answers directly from structured data
        if intent.query_type.value in ['price_filter', 'general', 'comparison']:
            extracted_answer = self._extract_answer_from_structured_data(query, structured_receipts, intent)
            
            # Always use structured extraction for factual queries - it's more reliable than LLM
            logger.info("Using structured data extraction for factual query")
            answer = extracted_answer['answer']
            verification_confidence = extracted_answer['confidence']
            verification_issues = []
        else:
            # For complex queries, use LLM with structured context
            answer = self._generate_with_structured_context(query, receipts, structured_receipts, intent)
            verification = self.answer_verifier.verify_answer(
                query, answer, structured_receipts, intent.query_type.value
            )
            verification_confidence = verification['confidence']
            verification_issues = verification['issues']

        # Extract price thresholds from intent for evidence filtering
        min_price_threshold = intent.filters.get('min_price')
        max_price_threshold = intent.filters.get('max_price')

        # Build evidence using the evidence builder
        evidence_result = self.evidence_builder.build_evidence(
            query, answer, structured_receipts,
            min_price_threshold=min_price_threshold,
            max_price_threshold=max_price_threshold
        )

        return {
            'answer': answer,
            'confidence': verification_confidence,
            'evidence': evidence_result['evidence'],
            'verification_issues': verification_issues
        }

    def _extract_answer_from_structured_data(
        self,
        query: str,
        structured_receipts: List,
        intent: QueryIntent
    ) -> Dict:
        """Extract answer directly from structured receipt data"""

        if intent.query_type.value == 'price_filter':
            return self._extract_price_filter_answer(query, structured_receipts, intent)
        elif intent.query_type.value == 'id_search':
            return self._extract_id_search_answer(query, structured_receipts, intent)
        elif intent.query_type.value == 'general':
            return self._extract_general_answer(query, structured_receipts, intent)
        else:
            return {'answer': 'Unable to extract answer from structured data', 'confidence': 0.0}

    def _extract_price_filter_answer(
        self,
        query: str,
        structured_receipts: List,
        intent: QueryIntent
    ) -> Dict:
        """Extract price filter answers directly from structured data"""

        # Extract price criteria
        min_price = intent.filters.get('min_price')
        max_price = intent.filters.get('max_price')

        matching_items = []

        for receipt in structured_receipts:
            for item in receipt.items:
                if item.price:
                    price = item.price

                    # Check if item matches price criteria
                    matches = (min_price is None or price >= min_price) and (max_price is None or price <= max_price)

                    if matches:
                        matching_items.append({
                            'receipt_id': receipt.receipt_id,
                            'item_name': item.name,
                            'price': price,
                            'confidence': item.confidence if hasattr(item, 'confidence') else receipt.confidence
                        })

        if not matching_items:
            return {
                'answer': f"No items found matching the price criteria in the retrieved receipts.",
                'confidence': 0.9  # High confidence that no items match
            }

        # Sort by confidence and price
        matching_items.sort(key=lambda x: (x['confidence'], x['price']), reverse=True)

        # Build answer from actual data
        response_lines = []
        response_lines.append(f"Found {len(matching_items)} item(s) matching your price criteria:")

        for item in matching_items[:5]:  # Limit to top 5
            clean_name = item['item_name'].strip()
            if len(clean_name) > 50:  # Truncate long names
                clean_name = clean_name[:47] + "..."

            response_lines.append(f"• {clean_name}: {item['price']:.0f} KRW (from {item['receipt_id']})")

        if len(matching_items) > 5:
            response_lines.append(f"...and {len(matching_items) - 5} more items")

        response_lines.append("\n⚠️ Note: These results are based on extracted receipt data.")

        answer = "\n".join(response_lines)

        # Calculate confidence based on data quality and matching strength
        avg_confidence = sum(item['confidence'] for item in matching_items) / len(matching_items)

        # Boost confidence if we have multiple matching items (stronger evidence)
        item_count_boost = min(len(matching_items) * 0.05, 0.15)  # Up to 15% boost for many items

        # Boost confidence if prices are clearly within bounds (not borderline)
        price_clarity_boost = 0.0
        if min_price and max_price:
            # For range queries, boost if items are well within bounds
            for item in matching_items:
                price = item['price']
                if price >= min_price + 1000 and price <= max_price - 1000:  # Well within range
                    price_clarity_boost = max(price_clarity_boost, 0.1)
        elif min_price:
            # For minimum queries, boost if items are significantly above threshold
            for item in matching_items:
                if item['price'] >= min_price + 5000:  # Well above minimum
                    price_clarity_boost = max(price_clarity_boost, 0.1)
        elif max_price:
            # For maximum queries, boost if items are significantly below threshold
            for item in matching_items:
                if item['price'] <= max_price - 5000:  # Well below maximum
                    price_clarity_boost = max(price_clarity_boost, 0.1)

        final_confidence = min(avg_confidence + item_count_boost + price_clarity_boost, 0.95)

        return {
            'answer': answer,
            'confidence': final_confidence
        }

    def _extract_general_answer(
        self,
        query: str,
        structured_receipts: List,
        intent: QueryIntent
    ) -> Dict:
        """Extract general answers from structured data"""

        query_lower = query.lower()

        if 'total' in query_lower or 'spent' in query_lower:
            # Calculate totals from structured data
            totals = []
            for receipt in structured_receipts:
                if receipt.total:
                    totals.append({
                        'receipt_id': receipt.receipt_id,
                        'total': receipt.total,
                        'confidence': receipt.confidence
                    })

            if totals:
                total_spent = sum(t['total'] for t in totals)
                avg_confidence = sum(t['confidence'] for t in totals) / len(totals)

                answer = f"Based on the retrieved receipts, the total amount spent is {total_spent:.0f} KRW across {len(totals)} receipt(s)."

                return {
                    'answer': answer,
                    'confidence': min(avg_confidence, 0.9)
                }

        return {'answer': 'Unable to extract specific information from the structured data.', 'confidence': 0.0}

    def _extract_id_search_answer(
        self,
        query: str,
        structured_receipts: List,
        intent: QueryIntent
    ) -> Dict:
        """Extract answer for specific receipt ID search"""
        if not structured_receipts:
            return {'answer': "Receipt not found in our records.", "confidence": 1.0}
        
        receipt = structured_receipts[0]
        response_lines = [f"Details for {receipt.receipt_id}:"]
        
        if receipt.total:
            response_lines.append(f"• Total Amount: {receipt.total:,.0f} KRW")
        
        if receipt.items:
            response_lines.append(f"• Items Found ({len(receipt.items)}):")
            for item in receipt.items[:10]:
                price_str = f"{item.price:,.0f} KRW" if item.price else "Price Unknown"
                response_lines.append(f"  - {item.name}: {price_str}")
            if len(receipt.items) > 10:
                response_lines.append(f"  ...and {len(receipt.items) - 10} more items.")
        
        if not receipt.total and not receipt.items:
            response_lines.append("⚠️ This receipt has poor OCR quality and no structured data could be extracted.")
            return {"answer": "\n".join(response_lines), "confidence": 0.4}

        return {
            "answer": "\n".join(response_lines),
            "confidence": 1.0
        }

    def _generate_with_structured_context(
        self,
        query: str,
        receipts: List[Dict],
        structured_receipts: List,
        intent: QueryIntent
    ) -> str:
        """Generate answer using LLM but with structured data context"""

        # Create enhanced context with structured data
        enhanced_receipts = []
        for receipt_dict, structured in zip(receipts, structured_receipts):
            enhanced_text = receipt_dict['text']

            # Add structured data summary
            if structured.total:
                enhanced_text += f"\n[EXTRACTED TOTAL: {structured.total} KRW]"

            if structured.items:
                item_summary = "\n[EXTRACTED ITEMS:"
                for item in structured.items[:3]:  # Top 3 items
                    if item.price:
                        item_summary += f" {item.name}: {item.price} KRW,"
                item_summary = item_summary.rstrip(',') + "]"
                enhanced_text += item_summary

            enhanced_receipts.append({
                'receipt_id': receipt_dict['receipt_id'],
                'text': enhanced_text
            })

        # Generate with enhanced context
        return self.generator.generate(query, enhanced_receipts)
    
    def _extract_evidence(self, receipts: List[Dict]) -> str:
        """Extract key evidence from receipts"""
        lines = []
        for i, receipt in enumerate(receipts[:3], 1):
            metadata = self.metadata_service.get_receipt_metadata(receipt['receipt_id'])
            if metadata and metadata.total:
                lines.append(
                    f"{i}. {receipt['receipt_id']}: Total={metadata.total:.0f}"
                )
        return "\n".join(lines)