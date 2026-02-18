"""
Structured Receipt Parser
FIXES: Issue #2 (Lack of structured understanding)
"""
import re
import math
from typing import List, Dict, Optional
from dataclasses import dataclass
from app.preprocessing.text_processor import AdvancedTextProcessor
from app.utils.logger import get_logger

logger = get_logger()

@dataclass
class LineItem:
    """Individual line item on receipt"""
    name: str
    price: Optional[float] = None
    quantity: Optional[int] = None
    unit_price: Optional[float] = None
    
    is_inferred: bool = False
    is_total: bool = False
    
    def to_dict(self) -> Dict:
        return {
            'name': self.name,
            'price': self.price,
            'quantity': self.quantity,
            'unit_price': self.unit_price,
            'is_inferred': self.is_inferred,
            'is_total': self.is_total
        }

@dataclass
class StructuredReceipt:
    """Structured receipt with parsed fields"""
    receipt_id: str
    items: List[LineItem]
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None
    currency: str = "KRW"  # Korean Won default
    
    # Precomputed analytics
    max_price: int = 0
    all_prices: List[int] = None
    
    def __post_init__(self):
        if self.all_prices is None:
            self.all_prices = [item.price for item in self.items if item.price is not None]
        if self.all_prices:
            self.max_price = max(self.all_prices)
    
    # Quality metrics
    confidence: float = 0.0
    extraction_quality: str = "unknown"  # low, medium, high
    
    def to_dict(self) -> Dict:
        return {
            'receipt_id': self.receipt_id,
            'items': [item.to_dict() for item in self.items],
            'subtotal': self.subtotal,
            'tax': self.tax,
            'total': self.total,
            'currency': self.currency,
            'item_count': len(self.items),
            'max_price': self.max_price,
            'all_prices': self.all_prices,
            'confidence': self.confidence,
            'extraction_quality': self.extraction_quality
        }

class ReceiptParser:
    """
    Parse receipt text into structured data
    
    Strategy:
    1. Clean text (using AdvancedTextProcessor)
    2. Extract line items
    3. Extract totals/subtotals
    4. Validate consistency
    5. Assign confidence scores
    """
    
    def __init__(self):
        self.text_processor = AdvancedTextProcessor()
        
        # Patterns for field extraction
        self.patterns = {
            'item_line': r'Item:\s*([^,|]+?)(?:,\s*Price:\s*([0-9,.]+))?(?:,\s*Qty:\s*(\d+))?',
            'total': r'(?:Total|TOTAL|ITEMS|Amount|AMOUNT|NET|Net|Payable|QTY|QT|Rp\.?|KRW)\s*[:.]?\s*([0-9,.]+)',
            'subtotal': r'(?:Subtotal|SUBTOTAL|Sub\s*Total|Sub-Total)\s*[:.]?\s*([0-9,.]+)',
            'tax': r'(?:Tax|TAX|V\.?A\.?T\.?|GST|PPN)\s*[:.]?\s*([0-9,.]+)',
        }
    
    def _is_total_line(self, text: str) -> bool:
        """Heuristic check if a line looks like a total/subtotal instead of an item"""
        if not text:
            return False
        upper = text.upper()
        # Aggressive keywords that strongly indicate a terminal total (including OCR truncations)
        return any(kw in upper for kw in ["TOTAL", "SUBTOTAL", "SUM", "AMOUNT", "GRAND TOTAL", "BELANJA", "TTL", "TAL", "AMT"])

    def parse(self, receipt_id: str, raw_text: str) -> StructuredReceipt:
        """
        Parse receipt into structured format
        
        Args:
            receipt_id: Receipt identifier
            raw_text: Raw receipt text
            
        Returns:
            StructuredReceipt object
        """
        # Step 1: Clean text
        cleaned_text = self.text_processor.process(raw_text)
        
        # Check text quality
        quality = self.text_processor.get_text_quality_score(cleaned_text)
        
        # Step 2: Extract items (with strict deduplication)
        items = self._extract_items(cleaned_text)
        
        # Step 3: Extract totals
        totals = self._extract_totals(cleaned_text)

        # Step 3.5: HEURISTIC SALVAGE (Receipt Fallback)
        # "Your system never returns empty receipts unless truly empty"
        if not items:
             # ONLY salvage if we have strong provenance (Total keyword or Currency)
             all_numbers = self.text_processor.extract_clean_numbers(cleaned_text)
             
             # Provenance check: Does a "Total"-like keyword appear NEAR one of these numbers?
             # Or if we have a direct value in the 'totals' dict (which uses specific regexes)
             has_strong_provenance = False
             potential_total = totals.get('total')
             
             if potential_total:
                  has_strong_provenance = True
                  heuristic_price = potential_total
             else:
                  # Search for "TOTAL" or "RP" within 15 chars of any number
                  for n in all_numbers:
                       n_str = str(int(n))
                       # Find position in text
                       pos = cleaned_text.find(n_str)
                       if pos != -1:
                            surrounding = cleaned_text[max(0, pos-20):pos+len(n_str)+10].upper()
                            if any(kw in surrounding for kw in ["TOTAL", "RP", "KRW", "SUM", "AMOUNT"]):
                                 has_strong_provenance = True
                                 heuristic_price = n
                                 break
             
             if has_strong_provenance and heuristic_price:
                 logger.info(f"Salvaged receipt {receipt_id} with strong context: {heuristic_price}")
                 items.append(LineItem(
                     name="TOTAL_ONLY",
                     price=heuristic_price,
                     quantity=1,
                     unit_price=heuristic_price,
                     is_inferred=True,
                     is_total=True
                 ))

        # Step 4: Validate and calculate confidence (Data-Driven)
        # We assume total number of lines in receipt roughly equals newlines
        total_lines = len(cleaned_text.split('\n'))
        confidence, extraction_quality = self._calculate_confidence(
            items, totals, quality, total_lines
        )
        
        # Infer total if missing but items exist
        overall_total = totals.get('total')
        if overall_total is None and items:
            valid_prices = [it.price for it in items if it.price is not None]
            if valid_prices:
                overall_total = max(valid_prices)
                logger.debug(f"Inferred total {overall_total} from max item price for {receipt_id}")

        receipt = StructuredReceipt(
            receipt_id=receipt_id,
            items=items,
            subtotal=totals.get('subtotal'),
            tax=totals.get('tax'),
            total=overall_total,
            confidence=confidence,
            extraction_quality=extraction_quality
        )
        
        logger.info(
            f"Parsed {receipt_id}: {len(items)} items, "
            f"total={totals.get('total')}, confidence={confidence:.2f}"
        )
        
        return receipt
    
    def _extract_items(self, text: str) -> List[LineItem]:
        """Extract line items from text with strict cleaning and deduplication"""
        items = []
        seen_items = set() # For deduplication
        
        # Method 1: Structured extraction from Donut format
        pattern = self.patterns['item_line']
        matches = re.finditer(pattern, text)
        
        for match in matches:
            name_raw = match.group(1).strip() if match.group(1) else None
            price_str = match.group(2)
            qty_str = match.group(3)
            
            # STRICT CLEANING: Validate item name
            clean_name = self.text_processor.clean_item_name(name_raw)
            if not clean_name:
                continue
            
            # Parse price
            price = self._parse_number(price_str) if price_str else None
            
            # Skip if no valid price (DSA requirement)
            if price is None:
                continue

            # Parse quantity
            quantity = int(qty_str) if qty_str else 1
            
            # Calculate unit price
            unit_price = None
            if price and quantity and quantity > 0:
                unit_price = price / quantity
            
            # DEDUPLICATION: Check if we've seen this item
            is_total = self._is_total_line(name_raw)
            item_key = (price, clean_name)
            if item_key in seen_items:
                continue
            
            seen_items.add(item_key)
            
            item = LineItem(
                name=clean_name,
                price=price,
                quantity=quantity,
                unit_price=unit_price,
                is_total=is_total
            )
            items.append(item)
        
        # Method 2: Fallback - simple line-by-line extraction
        if not items:
            items = self._extract_items_fallback(text)
        
        return items
    
    def _extract_items_fallback(self, text: str) -> List[LineItem]:
        """Fallback method for item extraction, supports multi-item lines"""
        items = []
        # Create a list of lines, handling both newlines and pipe separators
        lines = text.replace('|', '\n').split('\n')
        
        for line in lines:
            line = line.strip()
            if not line or len(line) < 3:
                continue
            
            # Extract ALL numbers in the line
            numbers = self.text_processor.extract_clean_numbers(line)
            
            if not numbers:
                continue

            # Strategy: Partition line by numbers
            # If line is long or has multiple numbers, try to extract multiple items
            # "Item A 1000 Item B 2000" -> Item A: 1000, Item B: 2000
            
            # Find all number occurrences in the text to locate split points
            # This is tricky with clean numbers vs raw text. 
            # Simplified approach: If multiple numbers, split assuming "Name Price" structure
            
            if len(numbers) > 1 and len(line) > 50:
                 # Complex case: Multi-item line splitting
                 # Split on potential price boundaries
                 price_pattern = r'\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?'
                 match_objs = list(re.finditer(price_pattern, line))
                 
                 if len(match_objs) > 1:
                      last_pos = 0
                      sub_items = []
                      for m in match_objs:
                           val = self._parse_number(m.group())
                           if val and val > 100: # Only salvage reasonable prices
                                name_part = line[last_pos:m.start()].strip()
                                # Soft normalization applied inside clean_item_name
                                clean_name = self.text_processor.clean_item_name(name_part) or "Inferred item"
                                sub_items.append(LineItem(
                                     name=clean_name, 
                                     price=val, 
                                     quantity=1,
                                     unit_price=val,
                                     is_inferred=(clean_name == "Inferred item"),
                                     is_total=self._is_total_line(name_part)
                                ))
                                last_pos = m.end()
                      
                      if sub_items:
                           # Provenance check for split lines: If the line is pure numeric noise, discard
                           # Stricter Latin character check: [a-zA-Z]
                           latin_letters = len(re.findall(r'[a-zA-Z]', line))
                           has_anchor = any(curr in line.upper() for curr in ["RP", "KRW", "IDR", "USD", "TOTAL", "AMOUNT"])
                           
                           if latin_letters < 2 and not has_anchor:
                                logger.warning(f"Discarding low-provenance split line (noise): {line[:30]}...")
                                continue

                           # SAFETY: If we found too many items in ONE line, it's likely a parsing artifact (dots, etc)
                           if len(sub_items) > 10:
                               logger.warning(f"Ignoring excessive sub-items ({len(sub_items)}) on noisy line: {line[:30]}...")
                               sub_items = sub_items[:10]

                           logger.info(f"Split long line into {len(sub_items)} items: {line[:30]}...")
                           items.extend(sub_items)
                           continue

            # Standard Fallback: Take the last number as the price of this line
            price = numbers[-1]
            
            # Regex to find the last number in the line
            match = re.search(r'([0-9,.]+)\s*$', line)
            name_raw = line[:match.start()].strip() if match else line
            
            # STRICT CLEANING even in fallback (now with SOFT NORMALIZATION)
            clean_name = self.text_processor.clean_item_name(name_raw) or "Inferred item"
            
            # PROVENANCE & SANITY CHECK (MANDATORY)
            # 1. Reject absurdly large prices (Fake Price Bug)
            if price >= 1_000_000:
                logger.debug(f"Discarding fake large price: {price}")
                continue

            # 2. Inferred Items/Generic names must have Anchor Evidence OR linguistic context
            # A valid line item should almost always have some Latin characters (the name)
            is_generic = clean_name in ["Inferred item", "Unidentified Item", "TOTAL_ONLY"]
            has_anchor = any(curr in line.upper() for curr in ["RP", "KRW", "IDR", "USD", "TOTAL", "AMOUNT"])
            is_total = self._is_total_line(line)
            
            # Stricter Latin character check: [a-zA-Z] - avoid matching numeric noise or random symbols
            latin_letters = len(re.findall(r'[a-zA-Z]', line))
            has_letters = latin_letters >= 2
            
            if is_generic and not has_anchor:
                # Discard inferred items without explicit currency/total evidence
                continue
                
            if not has_letters and not has_anchor:
                # Discard lines that are just numbers/noise without ANY linguistic context
                logger.debug(f"Discarding pure numeric noise: {line}")
                continue
            
            # 2.5 Logic Fix: Discard numbers that are likely from repeating sludge
            if re.search(r'(\d{3,})\1+', str(int(price))):
                 logger.debug(f"Discarding sludge price: {price}")
                 continue

            # 3. Add valid item
            items.append(LineItem(
                name=clean_name,
                price=price,
                quantity=1,
                unit_price=price,  # In fallback, we assume qty 1
                is_inferred=(clean_name == "Inferred item"),
                is_total=is_total
            ))
        
        return items
    
    def _extract_totals(self, text: str) -> Dict[str, Optional[float]]:
        """Extract total, subtotal, tax from text"""
        totals = {
            'total': None,
            'subtotal': None,
            'tax': None
        }
        
        for field, pattern in [
            ('total', self.patterns['total']),
            ('subtotal', self.patterns['subtotal']),
            ('tax', self.patterns['tax'])
        ]:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                totals[field] = self._parse_number(match.group(1))
        
        return totals
    
    def _parse_number(self, text: str) -> Optional[int]:
        """
        Parse number from text string and normalize to integer.
        Handles:
        - 1,00,000 (Indian)
        - 100,000.00 (Standard)
        - 100.000,00 (European - simplified check)
        """
        if not text:
            return None
            
        try:
            # Clean OCR artifacts like spaces or multiple separators
            clean_text = text.strip()
            
            # Heuristic: If there's a dot or comma followed by exactly 3 digits at the end
            # and no other separators, it's likely a thousand separator (e.g., 55.500)
            if re.search(r'[.,]\d{3}$', clean_text) and clean_text.count('.') + clean_text.count(',') == 1:
                clean_text = clean_text.replace('.', '').replace(',', '')
            
            # Detect format (heuristic)
            elif '.' in clean_text and ',' in clean_text:
                if clean_text.find('.') < clean_text.find(','):
                    # European: 1.000,00 -> 1000.00
                    clean_text = clean_text.replace('.', '').replace(',', '.')
                else:
                    # Standard: 1,000.00 -> 1000.00
                    clean_text = clean_text.replace(',', '')
            elif ',' in clean_text:
                # Could be 1,00,000 or 1000,00
                # If comma is followed by 2 digits at the end, it's likely decimal
                if re.search(r',\d{2}$', clean_text):
                    clean_text = clean_text.replace(',', '.')
                else:
                    clean_text = clean_text.replace(',', '')
            
            # Remove any remaining non-numeric except dot for float conversion
            clean_text = re.sub(r'[^\d.]', '', clean_text)
            
            if not clean_text:
                return None
                
            num_float = float(clean_text)
            
            # Safety checks for infinity and range before int conversion
            # Strictly excluding 1,000,000 as requested
            if math.isinf(num_float) or math.isnan(num_float) or num_float >= 1_000_000:
                logger.warning(f"Invalid or out-of-range number: {num_float}")
                return None
                
            # Normalize to integer (we treat inputs as base units)
            num_int = int(num_float)
            
            return num_int
        except (ValueError, AttributeError):
            return None
    
    def _calculate_confidence(
        self,
        items: List[LineItem],
        totals: Dict,
        quality: Dict,
        total_lines: int
    ) -> tuple[float, str]:
        """
        Calculate extraction confidence using data-driven metrics
        
        Returns:
            (confidence_score, quality_label)
        """
        confidence = 0.0
        
        # 1. Item Count Score (Parsing Reliability)
        # Ideally, a receipt has N lines, M are items. 
        item_count_score = 0
        if total_lines > 0:
            item_density = len(items) / total_lines
            if item_density > 0.1: item_count_score = 100
            elif item_density > 0.05: item_count_score = 50
        
        # 2. Price Validity Score
        items_with_prices = sum(1 for item in items if item.price)
        price_validity_score = 0
        if len(items) > 0:
            price_coverage = items_with_prices / len(items)
            price_validity_score = price_coverage * 100
        
        # 3. Name Quality Score
        # We can approximate this by how many items have non-heuristic names
        valid_items = sum(1 for item in items if "Heuristic" not in item.name)
        name_quality_score = 0
        if len(items) > 0:
             name_quality_score = (valid_items / len(items)) * 100

        # 4. Format/Total Score (Total Verification)
        format_score = 0
        if totals.get('total'):
             format_score = 100
             if items:
                item_sum = sum(item.price for item in items if item.price)
                if abs(item_sum - totals['total']) / (totals['total'] + 1) < 0.1:
                    format_score = 100
                else:
                    format_score = 50 # Total exists but mismatch

        # User Requested Formula:
        # (item_count_score * 0.4 + price_validity_score * 0.3 + name_quality_score * 0.2 + format_score * 0.1)
        raw_confidence = (
            item_count_score * 0.4 +
            price_validity_score * 0.3 +
            name_quality_score * 0.2 +
            format_score * 0.1
        )
        
        confidence = raw_confidence / 100.0

        # PENALTIES (MANDATORY for Truth-First Calibration)
        # 1. Heuristic Penalty: Aggressive 0.6x multiplier for inferred guessing
        # "Never keep confidence high when guessing"
        inferred_count = sum(1 for item in items if "Inferred" in item.name or "TOTAL_ONLY" in item.name or "Unidentified" in item.name)
        if inferred_count > 0:
             confidence *= 0.6
             
        # 2. Noise Penalty: If quality issues were found by text processor
        if quality.get('issues'):
             confidence -= (len(quality['issues']) * 0.05)

        # Clamp as requested: [0.3 - 0.85]
        confidence = max(0.3, min(0.85, confidence))
        
        # Prevent 0.0 confidence if we have ANY data
        if confidence < 0.3 and (len(items) > 0 or totals.get('total')):
            confidence = 0.3
        
        # Determine label
        if confidence >= 0.8:
            quality_label = "high"
        elif confidence >= 0.5:
            quality_label = "medium"
        else:
            quality_label = "low"
            
        return confidence, quality_label
    
    def validate_receipt(self, receipt: StructuredReceipt) -> Dict:
        """
        Validate receipt for consistency
        
        Returns:
            Validation results
        """
        issues = []
        
        # Check: has items
        if not receipt.items:
            issues.append("no_items_found")
        
        # Check: has total
        if not receipt.total:
            issues.append("no_total_found")
        
        # Check: item prices reasonable
        for item in receipt.items:
            if item.price and item.price > 1_000_000:
                issues.append(f"suspicious_price_{item.name}")
        
        # Check: items sum to total (approximately)
        if receipt.items and receipt.total:
            item_sum = sum(item.price for item in receipt.items if item.price)
            if item_sum > 0:
                diff_ratio = abs(item_sum - receipt.total) / receipt.total
                if diff_ratio > 0.2:  # More than 20% difference
                    issues.append("items_dont_match_total")
        
        return {
            'valid': len(issues) == 0,
            'issues': issues,
            'confidence': receipt.confidence
        }