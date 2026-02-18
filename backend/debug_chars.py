import re

query = "what items cost more than 50000?".lower()
print(f"Query: {query}")
print(f"Chars: {[ord(c) for c in query]}")

pattern = r'more than (\d+)'
print(f"Pattern: {pattern}")
match = re.search(pattern, query)
if match:
    print(f"MATCH: {match.group(1)}")
else:
    print("FAIL")

# Try to find 'more than'
print(f"'more than' in query: {'more than' in query}")
