import sys
from pathlib import Path

# Add the backend directory to the path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.dsa.trie import Trie
from app.dsa.binary_search import PriceIndex
from app.dsa.heap import TopKSelector

# Trie
trie = Trie()
trie.insert("burger", "receipt_001")
trie.insert("burger deluxe", "receipt_002")
print(trie.search("burger"))  # Should include receipt_001

# Binary Search
price_idx = PriceIndex()
price_idx.add_receipt("r1", 10000)
price_idx.add_receipt("r2", 60000)
price_idx.build_index()
print(price_idx.find_above(50000))  # Should find r2

# Heap
selector = TopKSelector(k=3)
selector.add(0.9, "item1")
selector.add(0.95, "item2")
selector.add(0.85, "item3")
print(selector.get_top_k())  # Sorted by score
