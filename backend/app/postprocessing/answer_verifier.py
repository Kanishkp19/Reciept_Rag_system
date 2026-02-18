from typing import Dict, List, Optional
import re
from datetime import datetime
from app.preprocessing.reciept_parser import StructuredReceipt
from app.utils.logger import get_logger

logger = get_logger()

class AnswerVerifier:
    """Verify LLM answers against structured data"""

    def __init__(self):
        # Confidence thresholds
        self.min_confidence_for_numeric = 0.7
        self.min_confidence_for_facts = 0.6
        self.min_confidence_for_dates = 0.8
    
    def verify_answer(
        self,
        question: str,
        answer: str,
        receipts: List[StructuredReceipt],
        query_type: str
    ) -> Dict:
        """
        Verify answer against evidence
        
        Returns:
            {
                'verified': bool,
                'confidence': float,
                'issues': list,
                'corrected_answer': str (if needed)
            }
        """
        issues = []
        confidence = 1.0
        corrected_answer = answer
        
        # For price queries, verify if receipts actually contain matching items
        if 'price' in query_type:
            price_query_verification = self._verify_price_query_match(
                question, receipts
            )
            confidence *= price_query_verification['confidence']
            issues.extend(price_query_verification['issues'])

        # For numeric queries, verify numbers mentioned
        if 'price' in query_type or 'numeric' in query_type:
            numeric_verification = self._verify_numeric_claims(
                answer, receipts
            )
            confidence *= numeric_verification['confidence']
            issues.extend(numeric_verification['issues'])

            if numeric_verification['confidence'] < self.min_confidence_for_numeric:
                # Rewrite answer with verified data only
                corrected_answer = self._generate_safe_answer(
                    question, receipts, query_type
                )

        # Verify dates if mentioned in answer
        date_verification = self._verify_date_claims(answer, receipts)
        confidence *= date_verification['confidence']
        issues.extend(date_verification['issues'])

        # Verify item mentions against structured data
        item_verification = self._verify_item_claims(answer, receipts)
        confidence *= item_verification['confidence']
        issues.extend(item_verification['issues'])

        # Cross-reference facts across multiple receipts
        cross_verification = self._cross_verify_facts(answer, receipts)
        confidence *= cross_verification['confidence']
        issues.extend(cross_verification['issues'])

        # Check for speculation keywords
        speculation_keywords = [
            'might be', 'could be', 'possibly', 'maybe',
            'it seems', 'appears to', 'likely'
        ]
        has_speculation = any(kw in answer.lower() for kw in speculation_keywords)

        if has_speculation and confidence < 0.7:
            issues.append("answer_contains_speculation")
            # Replace with factual statement
            corrected_answer = self._remove_speculation(answer, receipts)
        
        # For price queries, be more lenient if we found matching items
        if ('price' in query_type or query_type == 'price_filter') and price_query_verification['confidence'] > 0.8:
            # If we verified that receipts contain items matching the price criteria,
            # be more accepting of the answer even with some verification issues
            verified = confidence >= 0.4  # Lower threshold for verified price matches
        else:
            verified = confidence >= 0.6 and len(issues) == 0

        return {
            'verified': verified,
            'confidence': confidence,
            'issues': issues,
            'corrected_answer': corrected_answer if not verified else answer
        }
    
    def _verify_numeric_claims(
        self,
        answer: str,
        receipts: List[StructuredReceipt]
    ) -> Dict:
        """Verify numeric claims in answer with improved margin handling"""
        import re

        issues = []
        confidence = 1.0

        # Extract numbers from answer, but exclude obvious non-price numbers
        numbers_in_answer = re.findall(r'\d+(?:,\d+)*', answer)

        # Filter out numbers that are likely not prices/counts we care about
        filtered_numbers = []
        for num_str in numbers_in_answer:
            num = int(num_str.replace(',', ''))
            # Skip very small numbers (likely counts, indices, etc.)
            if num < 10:
                continue
            # Skip very large numbers that might be IDs or other identifiers
            if num > 1000000:  # Over 1M is likely not a price
                continue
            filtered_numbers.append(num_str)

        # Extract all valid numbers from receipts with context
        valid_numbers = []
        for receipt in receipts:
            if receipt.total:
                valid_numbers.append({
                    'value': int(receipt.total),
                    'type': 'total',
                    'confidence': receipt.confidence
                })
            for item in receipt.items:
                if item.price:
                    valid_numbers.append({
                        'value': int(item.price),
                        'type': 'item',
                        'confidence': item.confidence if hasattr(item, 'confidence') else receipt.confidence
                    })

        # Check if mentioned numbers exist in data with adaptive margins
        for num_str in filtered_numbers:
            num = int(num_str.replace(',', ''))
            if not any(v['value'] == num for v in valid_numbers):
                # Adaptive margin based on number size and data quality
                found_close = False
                for valid in valid_numbers:
                    if valid['value'] > 0:
                        # Calculate adaptive margin
                        margin = self._calculate_adaptive_margin(num, valid)
                        if abs(num - valid['value']) / valid['value'] <= margin:
                            found_close = True
                            break

                if not found_close:
                    issues.append(f"unverified_number_{num}")
                    confidence -= 0.2  # Reduced penalty for filtered numbers

        return {'confidence': max(0.0, confidence), 'issues': issues}

    def _calculate_adaptive_margin(self, claimed_num: int, valid_entry: Dict) -> float:
        """
        Calculate adaptive margin for numeric verification based on context

        Returns margin as fraction (e.g., 0.1 = 10%)
        """
        base_margin = 0.1  # 10% base margin
        num_size = claimed_num

        # Larger margins for larger numbers (common in receipts)
        if num_size > 100000:  # > 100k KRW
            base_margin = 0.15  # 15%
        elif num_size > 50000:  # > 50k KRW
            base_margin = 0.12  # 12%
        elif num_size > 10000:  # > 10k KRW
            base_margin = 0.1   # 10%
        else:  # Small amounts
            base_margin = 0.05  # 5% (more precise for small amounts)

        # Adjust based on data confidence
        confidence_multiplier = 1.0
        if valid_entry['confidence'] < 0.5:
            confidence_multiplier = 1.5  # Larger margin for low confidence data
        elif valid_entry['confidence'] > 0.8:
            confidence_multiplier = 0.8  # Smaller margin for high confidence data

        # Adjust based on number type
        type_multiplier = 1.0
        if valid_entry['type'] == 'total':
            type_multiplier = 1.2  # Larger margin for totals (more likely to have rounding)
        elif valid_entry['type'] == 'item':
            type_multiplier = 0.9  # Smaller margin for items (should be more precise)

        final_margin = base_margin * confidence_multiplier * type_multiplier

        # Cap at reasonable limits
        return min(max(final_margin, 0.02), 0.25)  # Between 2% and 25%

    def _verify_price_query_match(
        self,
        question: str,
        receipts: List[StructuredReceipt]
    ) -> Dict:
        """Verify that receipts actually contain items matching price query criteria"""
        import re

        issues = []
        confidence = 1.0

        # Extract price thresholds from question
        # Look for patterns like "more than 50000", "over 50000", ">50000", etc.
        price_patterns = [
            r'more than (\d+(?:,\d+)*)',
            r'over (\d+(?:,\d+)*)',
            r'above (\d+(?:,\d+)*)',
            r'greater than (\d+(?:,\d+)*)',
            r'>(\d+(?:,\d+)*)',
            r'less than (\d+(?:,\d+)*)',
            r'under (\d+(?:,\d+)*)',
            r'below (\d+(?:,\d+)*)',
            r'<(\d+(?:,\d+)*)'
        ]

        min_threshold = None
        max_threshold = None

        for pattern in price_patterns:
            match = re.search(pattern, question.lower())
            if match:
                threshold = int(match.group(1).replace(',', ''))
                if 'more than' in pattern or 'over' in pattern or 'above' in pattern or 'greater than' in pattern or '>' in pattern:
                    min_threshold = threshold
                elif 'less than' in pattern or 'under' in pattern or 'below' in pattern or '<' in pattern:
                    max_threshold = threshold
                break

        if min_threshold is None and max_threshold is None:
            # No price criteria found, return high confidence
            return {'confidence': 1.0, 'issues': []}

        # Check if any receipt has items matching the criteria
        matching_items_found = False
        total_items_checked = 0

        for receipt in receipts:
            for item in receipt.items:
                if item.price:
                    total_items_checked += 1
                    price = item.price

                    if min_threshold and price > min_threshold:
                        matching_items_found = True
                    elif max_threshold and price < max_threshold:
                        matching_items_found = True

        if total_items_checked == 0:
            # No items found to check
            issues.append("no_items_found_in_receipts")
            confidence = 0.3
        elif not matching_items_found:
            # No items match the criteria
            issues.append("no_items_match_price_criteria")
            confidence = 0.2
        else:
            # Found matching items - high confidence
            confidence = 0.9

        return {'confidence': confidence, 'issues': issues}

    def _verify_date_claims(self, answer: str, receipts: List[StructuredReceipt]) -> Dict:
        """Verify date claims in answer"""
        import re
        from datetime import datetime

        issues = []
        confidence = 1.0

        # Extract dates from answer (various formats)
        date_patterns = [
            r'\d{4}-\d{2}-\d{2}',  # YYYY-MM-DD
            r'\d{2}/\d{2}/\d{4}',  # MM/DD/YYYY
            r'\d{2}-\d{2}-\d{4}',  # MM-DD-YYYY
        ]

        dates_in_answer = []
        for pattern in date_patterns:
            dates_in_answer.extend(re.findall(pattern, answer))

        # Extract valid dates from receipts
        valid_dates = set()
        for receipt in receipts:
            # Assuming receipts have date field - adjust based on actual structure
            if hasattr(receipt, 'date') and receipt.date:
                valid_dates.add(receipt.date)

        # Check if mentioned dates exist in data
        for date_str in dates_in_answer:
            try:
                # Parse date to validate format
                if '-' in date_str:
                    if len(date_str.split('-')[0]) == 4:  # YYYY-MM-DD
                        datetime.strptime(date_str, '%Y-%m-%d')
                    else:  # MM-DD-YYYY
                        datetime.strptime(date_str, '%m-%d-%Y')
                elif '/' in date_str:
                    datetime.strptime(date_str, '%m/%d/%Y')

                if date_str not in valid_dates:
                    issues.append(f"unverified_date_{date_str}")
                    confidence -= 0.4
            except ValueError:
                issues.append(f"invalid_date_format_{date_str}")
                confidence -= 0.3

        return {'confidence': max(0.0, confidence), 'issues': issues}

    def _verify_item_claims(self, answer: str, receipts: List[StructuredReceipt]) -> Dict:
        """Verify item mentions against structured data"""
        issues = []
        confidence = 1.0

        # Extract item names from receipts
        valid_items = set()
        for receipt in receipts:
            for item in receipt.items:
                valid_items.add(item.name.lower())

        # Check if answer mentions items that exist in receipts
        answer_lower = answer.lower()
        mentioned_items = []

        # Simple heuristic: look for capitalized words that might be item names
        words = re.findall(r'\b[A-Z][a-z]+\b', answer)
        for word in words:
            if word.lower() in valid_items:
                mentioned_items.append(word)

        # If items are mentioned but not found, reduce confidence
        if mentioned_items and len(mentioned_items) == 0:
            issues.append("mentioned_items_not_found")
            confidence -= 0.2

        return {'confidence': max(0.0, confidence), 'issues': issues}

    def _cross_verify_facts(self, answer: str, receipts: List[StructuredReceipt]) -> Dict:
        """Cross-reference facts across multiple receipts"""
        issues = []
        confidence = 1.0

        if len(receipts) < 2:
            return {'confidence': 1.0, 'issues': []}  # No cross-verification needed

        # Check for consistency across receipts
        totals = [r.total for r in receipts if r.total]
        if len(totals) > 1:
            # Check if totals are reasonably consistent
            avg_total = sum(totals) / len(totals)
            for total in totals:
                if abs(total - avg_total) / avg_total > 0.5:  # More than 50% difference
                    issues.append("inconsistent_totals_across_receipts")
                    confidence -= 0.3
                    break

        return {'confidence': max(0.0, confidence), 'issues': issues}

    def _generate_safe_answer(
        self,
        question: str,
        receipts: List[StructuredReceipt],
        query_type: str
    ) -> str:
        """Generate factual answer from structured data only"""

        if 'price' in query_type or query_type == 'price_filter':
            # Extract price criteria from question
            import re
            price_patterns = [
                r'more than (\d+(?:,\d+)*)',
                r'over (\d+(?:,\d+)*)',
                r'above (\d+(?:,\d+)*)',
                r'greater than (\d+(?:,\d+)*)',
                r'>(\d+(?:,\d+)*)',
                r'less than (\d+(?:,\d+)*)',
                r'under (\d+(?:,\d+)*)',
                r'below (\d+(?:,\d+)*)',
                r'<(\d+(?:,\d+)*)'
            ]

            min_threshold = None
            max_threshold = None

            for pattern in price_patterns:
                match = re.search(pattern, question.lower())
                if match:
                    threshold = int(match.group(1).replace(',', ''))
                    if 'more than' in pattern or 'over' in pattern or 'above' in pattern or 'greater than' in pattern or '>' in pattern:
                        min_threshold = threshold
                    elif 'less than' in pattern or 'under' in pattern or 'below' in pattern or '<' in pattern:
                        max_threshold = threshold
                    break

            # Find items matching criteria
            matching_items = []
            for receipt in receipts:
                for item in receipt.items:
                    if item.price:
                        if min_threshold and item.price > min_threshold:
                            matching_items.append({
                                'receipt_id': receipt.receipt_id,
                                'item': item.name,
                                'price': item.price,
                                'confidence': item.confidence if hasattr(item, 'confidence') else receipt.confidence
                            })
                        elif max_threshold and item.price < max_threshold:
                            matching_items.append({
                                'receipt_id': receipt.receipt_id,
                                'item': item.name,
                                'price': item.price,
                                'confidence': item.confidence if hasattr(item, 'confidence') else receipt.confidence
                            })

            if matching_items:
                # Sort by confidence and take top 3
                matching_items.sort(key=lambda x: x['confidence'], reverse=True)
                top_items = matching_items[:3]

                response = f"I found {len(matching_items)} items matching your price criteria:\n\n"
                for item in top_items:
                    response += f"• {item['item']}: {item['price']:.0f} KRW (from {item['receipt_id']})\n"

                if len(matching_items) > 3:
                    response += f"\n...and {len(matching_items) - 3} more items"

                response += "\n\n⚠️ Note: These results are based on available receipt data. Some items may have parsing errors due to OCR quality."
                return response
            else:
                return (
                    "I found receipts matching your query, but cannot "
                    "verify the price data with sufficient confidence. "
                    "The data quality is too low for a reliable answer."
                )

        return "I found some relevant receipts but cannot provide a confident answer due to data quality issues."
    
    def _remove_speculation(
        self,
        answer: str,
        receipts: List[StructuredReceipt]
    ) -> str:
        """Remove speculative language and replace with facts"""
        
        # Simple heuristic: if low confidence, say so
        avg_confidence = sum(r.confidence for r in receipts) / len(receipts)
        
        if avg_confidence < 0.5:
            return (
                "The retrieved receipts have low data quality. "
                "I cannot provide a reliable answer. "
                f"Data confidence: {avg_confidence:.0%}"
            )
        
        # Otherwise keep answer but add disclaimer
        return answer + "\n\n(Answer based on partial data)"
