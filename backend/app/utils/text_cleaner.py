"""
Text cleaning utilities for receipt text and OCR error correction
"""
import re
from typing import Optional

def clean_ocr_text(text: str) -> str:
    """
    Clean OCR-generated text by removing artifacts and errors
    
    Args:
        text: Raw text from OCR
        
    Returns:
        Cleaned text suitable for display
    """
    if not text:
        return ""
    
    # 1. Remove foreign character artifacts (from poor OCR)
    text = re.sub(r'[^\x00-\x7F]+', '', text)  # Remove non-ASCII
    
    # 2. Fix repeated digit patterns - ONLY when they're obviously corrupted
    # Pattern: 505050505... (alternating pattern) -> remove to single instance
    text = re.sub(r'(\d{1,2})\1{5,}', r'\1', text)  # Remove 6+ repeats like "050505050"
    
    # 3. Fix common OCR confusions
    text = text.replace('0O', '0').replace('O0', '0')  # O and 0 confusion
    text = text.replace('l1', '1').replace('1l', '1')  # l and 1 confusion  
    text = text.replace('S5', '5').replace('5S', '5')  # S and 5 confusion
    
    # 4. Clean up spacing and punctuation
    text = re.sub(r'\s+', ' ', text)  # Multiple spaces to single space
    text = re.sub(r',{2,}', ',', text)  # Multiple commas to single
    text = re.sub(r'\.{2,}', '.', text)  # Multiple periods to single
    
    # 5. Remove Donut special tokens if present
    text = re.sub(r'<s>|</s>|<pad>', '', text)
    text = re.sub(r'<sep/>', ' | ', text)
    text = re.sub(r'<s_[^>]+>|</s_[^>]+>', '', text)
    
    # 6. Final cleanup
    text = text.strip()
    
    return text

def clean_donut_text(text: str) -> str:
    """
    Clean Donut-generated text by removing special tokens
    
    Args:
        text: Raw text from Donut model
        
    Returns:
        Cleaned text suitable for display
    """
    return clean_ocr_text(text)

def extract_items_from_text(text: str) -> list[dict]:
    """
    Extract structured items from receipt text
    
    Args:
        text: Cleaned receipt text
        
    Returns:
        List of items with name, price, quantity
    """
    items = []
    
    # Pattern: Item: NAME, Price: PRICE, Qty: QTY
    pattern = r'Item:\s*([^,]+)(?:,\s*Price:\s*([0-9,]+))?(?:,\s*Qty:\s*(\d+))?'
    matches = re.finditer(pattern, text)
    
    for match in matches:
        item = {
            'name': match.group(1).strip() if match.group(1) else '',
            'price': match.group(2).strip() if match.group(2) else None,
            'quantity': match.group(3).strip() if match.group(3) else None
        }
        items.append(item)
    
    return items

def extract_total_from_text(text: str) -> Optional[str]:
    """
    Extract total amount from receipt text
    
    Args:
        text: Cleaned receipt text
        
    Returns:
        Total amount as string or None
    """
    # Pattern: Total: AMOUNT
    pattern = r'Total:\s*([0-9,]+)'
    match = re.search(pattern, text)
    
    if match:
        return match.group(1)
    
    return None

def truncate_text(text: str, max_length: int = 200, suffix: str = "...") -> str:
    """
    Truncate text to maximum length
    
    Args:
        text: Input text
        max_length: Maximum length
        suffix: Suffix to add if truncated
        
    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix