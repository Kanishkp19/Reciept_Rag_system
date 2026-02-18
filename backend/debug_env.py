import re
import sys
import os

# Add backend to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.core.query_parser import QueryParser

print(f"Python version: {sys.version}")
print(f"re module file: {re.__file__}")

p = r'(?:more than|over|above|greater than|>\s*)(\d+)'
q = "what items cost more than 50000?"

print(f"Manual test in script: {re.search(p, q)}")

parser = QueryParser()
intent = parser.parse(q)
