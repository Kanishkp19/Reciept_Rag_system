#!/usr/bin/env python3
"""
CLI tool for testing the RAG system
"""
import requests
import json
import sys
from typing import Optional

BASE_URL = "http://localhost:8000/api/v1"

def print_result(result: dict, show_receipts: bool = True):
    """Pretty print RAG result"""
    print("\n" + "="*70)
    print(f"📝 QUERY: {result.get('query', 'N/A')}")
    print("="*70)
    
    if 'answer' in result and result['answer']:
        print(f"\n💡 ANSWER:")
        print(f"{result['answer']}")
    
    if show_receipts:
        receipts = result.get('retrieved_receipts', [])
        print(f"\n📚 RETRIEVED RECEIPTS ({len(receipts)}):")
        print("-"*70)
        
        for receipt in receipts:
            print(f"\n  🧾 Rank {receipt['rank']} | Score: {receipt['score']:.3f}")
            print(f"     ID: {receipt['receipt_id']}")
            
            text = receipt['text']
            preview = text[:150] + "..." if len(text) > 150 else text
            print(f"     Preview: {preview}")
    
    print("\n" + "="*70)

def health_check():
    """Check system health"""
    try:
        response = requests.get(f"{BASE_URL}/health")
        response.raise_for_status()
        
        health = response.json()
        print("\n🏥 SYSTEM HEALTH")
        print("="*70)
        print(json.dumps(health, indent=2))
        print("="*70)
        
        return health['status'] == 'healthy'
    except Exception as e:
        print(f"\n❌ Health check failed: {e}")
        return False

def query_rag(question: str, top_k: int = 5, retrieve_only: bool = False):
    """Send query to RAG system"""
    try:
        payload = {
            "query": question,
            "top_k": top_k,
            "retrieve_only": retrieve_only
        }
        
        response = requests.post(f"{BASE_URL}/query/", json=payload, timeout=60)
        response.raise_for_status()
        
        result = response.json()
        print_result(result)
        
        return result
    except requests.exceptions.ConnectionError:
        print("\n❌ Cannot connect to server. Is it running?")
        print("   Start with: cd backend && python -m app.main")
    except Exception as e:
        print(f"\n❌ Query failed: {e}")

def run_examples():
    """Run example queries"""
    examples = [
        "What items cost more than 50000?",
        "Find receipts with burger items",
        "What are the most expensive receipts?",
        "Show me receipts with coffee or tea",
        "How many items are typically on each receipt?"
    ]
    
    print("\n🧪 RUNNING EXAMPLE QUERIES")
    print("="*70)
    
    for i, question in enumerate(examples, 1):
        print(f"\n[{i}/{len(examples)}] Testing: {question}")
        input("Press Enter to continue...")
        query_rag(question, top_k=3)

def interactive_mode():
    """Interactive query mode"""
    print("\n" + "="*70)
    print("🤖 Receipt RAG - Interactive Mode")
    print("="*70)
    print("\nCommands:")
    print("  - Type your question to query")
    print("  - 'retrieve <query>' for retrieval only")
    print("  - 'examples' to run test queries")
    print("  - 'health' to check system health")
    print("  - 'quit' to exit")
    print("\n" + "="*70)
    
    while True:
        try:
            user_input = input("\n💬 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("\n👋 Goodbye!")
                break
            
            elif user_input.lower() == 'health':
                health_check()
            
            elif user_input.lower() == 'examples':
                run_examples()
            
            elif user_input.lower().startswith('retrieve '):
                query = user_input[9:].strip()
                query_rag(query, top_k=5, retrieve_only=True)
            
            else:
                query_rag(user_input, top_k=3)
        
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")

def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "health":
            health_check()
        elif command == "examples":
            run_examples()
        elif command in ["interactive", "i"]:
            interactive_mode()
        else:
            # Treat as query
            query = " ".join(sys.argv[1:])
            query_rag(query, top_k=3)
    else:
        # Default to interactive mode
        # First check health
        print("Checking system health...")
        if health_check():
            print("\n✅ System is healthy!")
            interactive_mode()
        else:
            print("\n⚠️  System is not healthy. Please check the logs.")
            print("    Make sure:")
            print("    1. Backend server is running")
            print("    2. Ollama is running (ollama serve)")
            print("    3. Models are loaded")

if __name__ == "__main__":
    main()