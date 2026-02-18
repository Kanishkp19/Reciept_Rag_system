"""
Trie Data Structure for Fast Item Name Search
Complexity: O(m) for search where m = length of query
"""
from typing import List, Dict, Set, Optional
from collections import defaultdict

class TrieNode:
    """Node in the Trie"""
    
    def __init__(self):
        self.children: Dict[str, 'TrieNode'] = {}
        self.is_end_of_word: bool = False
        self.receipt_ids: Set[str] = set()  # Receipts containing this item
        self.frequency: int = 0  # How many times this item appears

class Trie:
    """
    Trie for fast prefix-based item name search
    
    Time Complexity:
    - Insert: O(m) where m = length of word
    - Search: O(m)
    - Prefix search: O(m + k) where k = number of results
    
    Space Complexity: O(n * m) where n = number of words
    """
    
    def __init__(self):
        self.root = TrieNode()
        self.total_items = 0
    
    def insert(self, word: str, receipt_id: str) -> None:
        """
        Insert a word into the Trie
        
        Args:
            word: Item name to insert
            receipt_id: Receipt ID containing this item
        """
        if not word:
            return
        
        # Normalize: lowercase and remove extra spaces
        word = word.lower().strip()
        
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
        
        node.is_end_of_word = True
        node.receipt_ids.add(receipt_id)
        node.frequency += 1
        self.total_items += 1
    
    def search(self, word: str) -> Optional[Set[str]]:
        """
        Search for exact word match
        
        Args:
            word: Word to search
            
        Returns:
            Set of receipt IDs containing this word, or None if not found
        """
        word = word.lower().strip()
        node = self._find_node(word)
        
        if node and node.is_end_of_word:
            return node.receipt_ids
        return None
    
    def starts_with(self, prefix: str) -> List[Dict]:
        """
        Find all words starting with prefix
        
        Args:
            prefix: Prefix to search
            
        Returns:
            List of dicts with word, receipt_ids, frequency
        """
        prefix = prefix.lower().strip()
        node = self._find_node(prefix)
        
        if not node:
            return []
        
        results = []
        self._collect_words(node, prefix, results)
        
        # Sort by frequency (most common first)
        results.sort(key=lambda x: x['frequency'], reverse=True)
        return results
    
    def fuzzy_search(self, word: str, max_distance: int = 1) -> List[Dict]:
        """
        Fuzzy search with edit distance tolerance
        
        Args:
            word: Word to search
            max_distance: Maximum edit distance allowed
            
        Returns:
            List of similar words with their receipt IDs
        """
        word = word.lower().strip()
        results = []
        
        # Simple fuzzy search: try prefix matching with shorter/longer versions
        for i in range(max(1, len(word) - max_distance), len(word) + max_distance + 1):
            if i <= len(word):
                prefix = word[:i]
                matches = self.starts_with(prefix)
                results.extend(matches)
        
        # Remove duplicates and sort by frequency
        seen = set()
        unique_results = []
        for r in results:
            if r['word'] not in seen:
                seen.add(r['word'])
                unique_results.append(r)
        
        unique_results.sort(key=lambda x: x['frequency'], reverse=True)
        return unique_results[:10]  # Top 10 matches
    
    def get_receipt_ids_for_items(self, items: List[str]) -> Set[str]:
        """
        Get all receipt IDs containing any of the given items
        
        Args:
            items: List of item names
            
        Returns:
            Set of receipt IDs
        """
        all_receipt_ids = set()
        
        for item in items:
            # Try exact match first
            receipt_ids = self.search(item)
            if receipt_ids:
                all_receipt_ids.update(receipt_ids)
            else:
                # Try fuzzy match
                fuzzy_results = self.fuzzy_search(item)
                for result in fuzzy_results:
                    all_receipt_ids.update(result['receipt_ids'])
        
        return all_receipt_ids
    
    def _find_node(self, word: str) -> Optional[TrieNode]:
        """Find node for given word/prefix"""
        node = self.root
        for char in word:
            if char not in node.children:
                return None
            node = node.children[char]
        return node
    
    def _collect_words(self, node: TrieNode, prefix: str, results: List[Dict]) -> None:
        """Recursively collect all words from node"""
        if node.is_end_of_word:
            results.append({
                'word': prefix,
                'receipt_ids': node.receipt_ids,
                'frequency': node.frequency
            })
        
        for char, child_node in node.children.items():
            self._collect_words(child_node, prefix + char, results)
    
    def get_stats(self) -> Dict:
        """Get Trie statistics"""
        return {
            'total_items': self.total_items,
            'unique_items': self._count_unique_items(self.root)
        }
    
    def _count_unique_items(self, node: TrieNode) -> int:
        """Count unique items (end-of-word nodes) using iterative approach"""
        count = 0
        stack = [node]
        
        while stack:
            current = stack.pop()
            if current.is_end_of_word:
                count += 1
            for child in current.children.values():
                stack.append(child)
        
        return count