import requests
import json

def run_query(query):
    url = "http://localhost:8000/api/v1/query/"
    payload = {
        "query": query,
        "top_k": 5,
        "retrieve_only": False
    }
    print(f"\n🔍 Query: {query}")
    try:
        response = requests.post(url, json=payload, timeout=30)
        if response.status_code == 200:
            result = response.json()
            print(f"🤖 Answer: {result.get('answer', 'No answer')}")
            print(f"📊 Confidence: {result.get('confidence', 0)*100:.1f}%")
            print(f"📄 Results: {len(result.get('results', []))} receipts found")
            for i, r in enumerate(result.get('results', []), 1):
                print(f"  #{i} ID: {r['receipt_id']}, Price: {r.get('price_str', 'Unknown')}")
        else:
            print(f"❌ Error: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ Failed: {e}")

if __name__ == "__main__":
    queries = [
        "Which receipt is most expensive?",
        "Find receipts with burger",
        "What items cost more than 50,000 KRW?",
        "Show me receipts from receipt_00096"
    ]
    for q in queries:
        run_query(q)
