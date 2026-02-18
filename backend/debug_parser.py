import re

price_patterns = [
    (r'(?:over|above|more than|greater than|cost(?:ing)? more than|>\s*)(\d+(?:,\d+)*(?:\.\d+)?)', 'min_price'),
    (r'(?:under|below|less than|fewer than|cost(?:ing)? less than|<\s*)(\d+(?:,\d+)*(?:\.\d+)?)', 'max_price'),
    (r'between\s+(\d+(?:,\d+)*(?:\.\d+)?)\s+and\s+(\d+(?:,\d+)*(?:\.\d+)?)', 'price_range'),
]

query = "what items cost more than 50000?".lower()

for pattern, filter_type in price_patterns:
    match = re.search(pattern, query)
    if match:
        print(f"Match found! Type: {filter_type}, Value: {match.group(1)}")
    else:
        print(f"No match for pattern: {pattern}")
