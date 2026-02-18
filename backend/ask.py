#!/usr/bin/env python3
import sys
import os
import json

# Add backend to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.core.rag_engine_enhanced import EnhancedRAGEngine
from app.utils.logger import get_logger

# Turn off noisy logs for CLI tool
import logging
logging.getLogger("app").setLevel(logging.ERROR)

def main():
    if len(sys.argv) < 2:
        print("Usage: python ask.py \"your query here\"")
        print("Example: python ask.py \"What items cost more than 50000?\"")
        sys.exit(1)

    query_text = sys.argv[1]
    
    print("\n🚀 Initializing Enhanced RAG Engine...")
    engine = EnhancedRAGEngine()
    
    print(f"\n🔎 Querying: \"{query_text}\"")
    result = engine.query(query_text)
    
    print("\n" + "="*50)
    print(f"💡 ANSWER:")
    print(result.get('answer'))
    print("\n" + "="*50)
    
    print(f"📊 RESULTS ({len(result.get('results', []))} matches):")
    for i, res in enumerate(result.get('results', []), 1):
        price = res.get('price')
        if isinstance(price, (int, float)):
            price_str = f" @ {price:,} KRW"
        else:
            price_str = f" @ {price}" if price else ""
        print(f"  {i}. {res['receipt_id']}{price_str}")
    
    print("\n📑 EVIDENCE:")
    print(result.get('evidence'))
    
    print("\n⚙️  PROCESSING:")
    proc = result.get('processing', {})
    print(f"  Used DSA (Deterministic): {proc.get('used_dsa')}")
    print(f"  Used LLM (Probabilistic): {proc.get('used_llm')}")
    print(f"  Used Vector Search: {proc.get('used_vector_search')}")
    print(f"  Confidence Score: {result.get('confidence')}")
    print("="*50 + "\n")

if __name__ == "__main__":
    main()
