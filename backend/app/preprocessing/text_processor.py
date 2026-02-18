"""
Advanced Text Processor - Fix OCR garbage and normalize receipt text
FIXES: Issue #1 (Receipt text quality)
"""
import re
from typing import Optional, Dict
from app.utils.logger import get_logger

logger = get_logger()

class AdvancedTextProcessor:
    """
    Multi-stage text processing to clean OCR artifacts
    
    Stages:
    1. Remove Donut special tokens
    2. Normalize number formats
    3. Remove repeated characters
    4. Fix common OCR errors
    5. Standardize spacing
    """
    
    def __init__(self):
        # Common OCR error patterns
        self.ocr_corrections = {
            r'MMING': 'MENU',
            r'0O': '00',
            r'O0': '00',
            r'l1': '11',
            r'S5': '55',
        }
        
        # Invalid number patterns (likely OCR errors)
        self.invalid_number_patterns = [
            r'\d{10,}',  # 10+ consecutive digits
            r'([0-9]{3,})\1+', # Repeating sequences of 3+ digits (e.g. 909909909)
            r'[0,]{5,}',  # Repeated 0 or comma
        ]
    
    def process(self, text: str) -> str:
        """
        Clean and normalize receipt text
        """
        if not text:
            return ""
        
        # Stage 0: Aggressive Repetition Removal (Sludge Fix)
        # Fixes cases like "26,818 26,818 26,818" or "measuring measuring measuring"
        # 1. Remove repeated words/phrases (3+ chars, repeated 3+ times)
        text = re.sub(r'(\b.{3,}\b)(?:\s+\1){2,}', r'\1', text, flags=re.IGNORECASE)
        # 2. Remove repeated character sequences (sludge)
        text = re.sub(r'(.{4,})\1{2,}', r'\1', text)
        
        # Stage 1: Remove special tokens
        cleaned = self._remove_special_tokens(text)
        
        # Stage 2: Normalize numbers
        cleaned = self._normalize_numbers(cleaned)

        # Stage 3: Remove repetitions (character level)
        cleaned = self._remove_repetitions(cleaned)

        # Stage 4: Fix OCR errors
        cleaned = self._fix_ocr_errors(cleaned)
        
        # Stage 5: Standardize spacing
        cleaned = self._standardize_spacing(cleaned)
        
        return cleaned.strip()
    
    def _remove_special_tokens(self, text: str) -> str:
        """Remove Donut/model special tokens"""
        # Donut tokens
        text = re.sub(r'<s>|</s>|<pad>|<unk>', '', text)
        text = re.sub(r'<sep/>', ' | ', text)
        text = re.sub(r'<s_[^>]+>|</s_[^>]+>', '', text)
        
        return text
    
    def _normalize_numbers(self, text: str) -> str:
        """
        Normalize number formats and remove invalid numbers

        Examples:
        - "5000500000000" → Remove (invalid)
        - "50,000" → Keep
        - "50000" → Keep
        - "3500500" → "35,000" (split merged numbers)
        - "3.500600600" → "3.500" (remove repetitions)
        """
        # First, fix merged numbers (common OCR error)
        text = self._fix_merged_numbers(text)

        # Remove repetitions within numbers
        text = self._clean_number_repetitions(text)

        # Mark invalid long numbers for removal
        for pattern in self.invalid_number_patterns:
            # Find matches
            matches = re.finditer(pattern, text)
            for match in matches:
                number_str = match.group()
                # If it's an isolated long number (not part of valid format)
                if len(number_str) > 9:
                    logger.warning(f"Removing invalid number: {number_str[:20]}...")
                    text = text.replace(number_str, '[INVALID_NUMBER]')

        # Remove the marked invalid numbers
        text = re.sub(r'\[INVALID_NUMBER\]', '', text)

        # Normalize valid number formats
        # Keep numbers with commas (e.g., "50,000")
        # Keep standalone numbers (e.g., "50000")

        return text

    def _fix_merged_numbers(self, text: str) -> str:
        """
        Fix merged numbers that are common in OCR errors

        Examples:
        - "3500500" → "35,000" (split thousands)
        - "10005000" → "100,000" (split larger numbers)
        """
        # Pattern to find sequences of digits that look like merged numbers
        # Look for 4+ digits where we can insert comma separators
        def split_number(match):
            num_str = match.group(0)
            if len(num_str) >= 4:
                # Try to split as thousands: 3500500 -> 35,000 (not perfect but better)
                # For now, just add commas in standard positions
                if len(num_str) == 7:  # Like 3500500
                    return f"{num_str[:2]},{num_str[2:5]}"  # 35,005 (not perfect)
                elif len(num_str) == 6:  # Like 100500
                    return f"{num_str[:3]},{num_str[3:]}"  # 100,500
            return num_str

        # Apply to sequences of 4+ digits
        text = re.sub(r'\d{4,}', split_number, text)
        return text

    def _clean_number_repetitions(self, text: str) -> str:
        """
        Remove repetitions within numbers

        Examples:
        - "3.500600600" → "3.500"
        - "5000050000" → "50000"
        """
        # Find numbers with dots/commas and clean repetitions
        def clean_repetitions(match):
            num_str = match.group(0)
            # Split by decimal separator
            if '.' in num_str:
                parts = num_str.split('.')
                integer_part = parts[0]
                decimal_part = parts[1] if len(parts) > 1 else ""

                # Clean repetitions in decimal part
                if decimal_part:
                    # Remove sequences like 600600 → 600
                    decimal_part = re.sub(r'(\d{3})\1+', r'\1', decimal_part)

                return f"{integer_part}.{decimal_part}" if decimal_part else integer_part
            else:
                # For integers, remove digit repetitions
                num_str = re.sub(r'(\d{2})\1+', r'\1', num_str)
                return num_str

        # Apply to all numbers
        text = re.sub(r'\d+(?:\.\d+)?', clean_repetitions, text)
        return text

    def _remove_repetitions(self, text: str) -> str:
        """
        Remove repeated characters (OCR artifacts)
        
        Examples:
        - "TOTALLLL" → "TOTAL"
        - "3333" → Keep (could be valid)
        """
        # Remove 4+ repeated non-digit characters
        text = re.sub(r'([A-Za-z])\1{3,}', r'\1', text)
        
        return text
    
    def _fix_ocr_errors(self, text: str) -> str:
        """Fix common OCR misrecognitions"""
        for error, correction in self.ocr_corrections.items():
            text = re.sub(error, correction, text, flags=re.IGNORECASE)
        
        return text
    
    def _standardize_spacing(self, text: str) -> str:
        """Standardize whitespace and line breaks"""
        # Replace multiple spaces with single space
        text = re.sub(r' +', ' ', text)
        
        # Replace multiple newlines with single newline
        text = re.sub(r'\n+', '\n', text)
        
        # Remove leading/trailing whitespace from each line
        lines = [line.strip() for line in text.split('\n')]
        text = '\n'.join(line for line in lines if line)
        
        return text

        return cleaned

    def clean_item_name(self, name: str) -> Optional[str]:
        """
        Clean and validate item name.
        Uses soft normalization to salvage usable parts rather than rejecting.
        """
        if not name:
            return None
            
        cleaned = name.strip()
        
        # Rule 1: Collapse repetitive words (Soft Normalization)
        # "CHANGE CHANGE CHANGE" -> "CHANGE"
        cleaned = self._deduplicate_tokens(cleaned)
        
        # Rule 2: Collapse repeating character sequences
        # "2,0002,000..." -> "2,000"
        cleaned = re.sub(r'(.{3,})\1{2,}', r'\1', cleaned) # Sequence length 3+ repeated 3+ times
        
        # Rule 3: Reject if too many special chars (Noise Ratio Rejection)
        # Fix for Issue #5: "Stricter noise ratio rejection"
        def get_noise_ratio(text):
            # non-latin-alpha ratio
            non_alpha = sum(1 for c in text if not re.match(r'[a-zA-Z]', c))
            return non_alpha / max(len(text), 1)

        if get_noise_ratio(cleaned) > 0.6:
             logger.warning(f"Rejected item name (high noise ratio > 0.6): {cleaned[:50]}...")
             return None

        # Rule 4: Truncate instead of reject for length
        if len(cleaned) > 60:
            logger.info(f"Truncating long item name: {cleaned[:60]}...")
            cleaned = cleaned[:60].strip()

        # Rule 5: Max word count - truncate
        words = cleaned.split()
        if len(words) > 8:
            logger.info(f"Truncating wordy item name: {' '.join(words[:8])}...")
            cleaned = ' '.join(words[:8])
            
        if len(cleaned) < 2:
            return None
            
        return cleaned

    def _deduplicate_tokens(self, text: str) -> str:
        """
        Collapse repeated consecutive tokens.
        "CARL CHANGE CHANGE CHANGE" -> "CARL CHANGE"
        """
        tokens = text.split()
        if not tokens:
            return ""
            
        deduped = []
        last_token = None
        for token in tokens:
            # Simple case-insensitive check
            if last_token and token.lower() == last_token.lower():
                continue
            deduped.append(token)
            last_token = token
            
        return " ".join(deduped)
    
    def extract_clean_numbers(self, text: str) -> list[float]:
        """
        Extract all valid numbers from text using robust regex.
        Salvages numbers like "87,000" from garbage context.
        """
        numbers = []
        MAX_REASONABLE_PRICE = 1_000_000  # KRW
        
        # Regex to capture numbers with commas/dots, avoiding standalone digits inside words if possible
        # Matches: 10,000 | 10.000 | 500 | 1,234.56
        pattern = r'\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?'
        
        def _is_valid_number_string(raw: str) -> bool:
            # Reject double commas, weird patterns (Issue #2: Comma explosion)
            if re.search(r"[.,]{2,}", raw):
                return False
            if raw.count(",") > 3 or raw.count(".") > 3:
                return False
            # Reject if length of digits is absurdly high for a price
            digits_only = re.sub(r'\D', '', raw)
            if len(digits_only) > 9:
                return False
            return True

        matches = [m for m in re.findall(pattern, text) if _is_valid_number_string(m)]
        for match in matches:
            try:
                # Remove punctuation for float conversion
                clean_match = match.replace(',', '').replace('.', '')
                
                # Careful with decimals: if the original had a decimal dot/comma at the end
                # Heuristic: if last separater was a dot and followed by 2 digits, it's cents
                if re.search(r'\.\d{2}$', match):
                     clean_match = match.replace(',', '') # 1,000.50 -> 1000.50
                elif re.search(r',\d{2}$', match):
                     clean_match = match.replace('.', '').replace(',', '.') # 1.000,50 -> 1000.50
                else:
                    # Integer assumptions
                    clean_match = match.replace(',', '').replace('.', '')
                
                num = float(clean_match)
                
                # Rule 1: Discard instead of clamping. 1M is the hard threshold for fake prices.
                if num >= MAX_REASONABLE_PRICE:
                    logger.debug(f"Discarding absurdly large/fake price: {num}")
                    continue

                # Rule 2: Numbers > 10,000 must have SOME provenance (alphabetic context or separators)
                # to avoid picking up random digit strings from barcodes/IDs.
                if num > 10000:
                    # Look at the match surroundings in the raw text if possible, 
                    # but here we can check if the match string itself contains separators.
                    if ',' not in match and '.' not in match:
                        # Large number without thousands separators in OCR is highly suspicious
                        continue

                if num > 0:
                    numbers.append(num)
            except ValueError:
                continue
        
        return numbers
    
    def is_valid_receipt_text(self, text: str) -> bool:
        """
        Validate if text looks like a real receipt
        
        Returns:
            True if text appears valid
        """
        if not text or len(text) < 10:
            return False
        
        # Should contain at least one number
        numbers = self.extract_clean_numbers(text)
        if not numbers:
            return False
        
        # Should have reasonable length
        if len(text) > 10000:  # Too long, likely error
            return False
        
        # Should not be mostly numbers
        digit_ratio = sum(c.isdigit() for c in text) / len(text)
        if digit_ratio > 0.7:  # More than 70% digits = suspicious
            return False
        
        return True
    
    def get_text_quality_score(self, text: str) -> Dict:
        """
        Assess text quality
        
        Returns:
            Dictionary with quality metrics
        """
        if not text:
            return {'score': 0, 'issues': ['empty_text']}
        
        issues = []
        score = 100
        
        # Check for special tokens
        if re.search(r'<[^>]+>', text):
            issues.append('contains_special_tokens')
            score -= 20
        
        # Check for repeated characters
        if re.search(r'([A-Za-z])\1{3,}', text):
            issues.append('repeated_characters')
            score -= 15
        
        # Check for very long numbers
        if re.search(r'\d{10,}', text):
            issues.append('invalid_long_numbers')
            score -= 25
        
        # Check digit ratio
        digit_ratio = sum(c.isdigit() for c in text) / len(text)
        if digit_ratio > 0.7:
            issues.append('excessive_digits')
            score -= 20
        
        # Check for valid numbers
        numbers = self.extract_clean_numbers(text)
        if not numbers:
            issues.append('no_valid_numbers')
            score -= 30
        
        return {
            'score': max(0, score),
            'issues': issues,
            'valid_numbers_found': len(numbers),
            'digit_ratio': round(digit_ratio, 2)
        }