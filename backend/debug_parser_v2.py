import sys
import os

# Add backend to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.core.query_parser import QueryParser

parser = QueryParser()
query = "What items cost more than 50000?"
intent = parser.parse(query)

print(f"Query: {query}")
print(f"Intent type: {intent.query_type}")
print(f"Filters: {intent.filters}")

if not intent.filters:
    print("FAILED: No filters extracted")
    # Debug regex manually
    import re
    query_lower = query.lower()
    for pattern, filter_type in parser.price_patterns:
        match = re.search(pattern, query_lower)
        if match:
            print(f"MANUAL MATCH: {filter_type} -> {match.group(1)}")
        else:
            print(f"MANUAL FAIL: {pattern}")
else:
    print("SUCCESS: Filters extracted")
