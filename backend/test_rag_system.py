#!/usr/bin/env python3
"""
Test script for the RAG system
Run this to test the RAG model directly without using the frontend
"""

import sys
import json
from typing import Dict, Any

def test_rag_system():
    """Test the RAG system with various queries"""

    try:
        # Import the enhanced RAG engine
        from app.core.rag_engine_v2 import EnhancedRAGEngine
        from app.preprocessing.reciept_parser import StructuredReceipt, LineItem

        print("🚀 Initializing Enhanced RAG Engine...")
        engine = EnhancedRAGEngine()
        print("✅ RAG Engine initialized successfully\n")

        # Test queries
        test_queries = [
            "What items cost more than 50000 KRW?",
            "Find receipts with burger",
            "What is the total amount spent?",
            "Show me expensive purchases over 100000 KRW",
            "Find coffee related items"
        ]

        print("🧪 Running test queries...\n")

        for i, query in enumerate(test_queries, 1):
            print(f"Query {i}: {query}")
            print("-" * 50)

            try:
                result = engine.query(
                    question=query,
                    top_k=3,
                    generate_answer=True
                )

                # Print results
                print(f"📄 Retrieved {result.get('num_retrieved', 0)} receipts")

                if 'answer' in result:
                    print(f"🤖 Answer: {result['answer'][:200]}..." if len(result['answer']) > 200 else f"🤖 Answer: {result['answer']}")

                if 'query_intent' in result:
                    intent = result['query_intent']
                    print(f"🎯 Intent: {intent.get('type', 'unknown')}")

                print("✅ Query successful\n")

            except Exception as e:
                print(f"❌ Query failed: {e}\n")

        # Test verification system
        print("🔍 Testing Answer Verification System...")
        verifier = engine.answer_verifier

        test_receipts = [
            StructuredReceipt(
                receipt_id='test_001',
                items=[LineItem(name='Burger', price=25000.0), LineItem(name='Fries', price=8000.0)],
                total=33000.0,
                confidence=0.9
            )
        ]

        test_answer = "The burger costs 25000 KRW and fries cost 8000 KRW, totaling 33000 KRW."
        verification = verifier.verify_answer(
            "What items are in the receipt?", test_answer, test_receipts, 'item'
        )

        print(f"✅ Verification result: verified={verification['verified']}, confidence={verification['confidence']:.2f}")
        if verification['issues']:
            print(f"⚠️ Issues found: {verification['issues']}")

        print("\n🎉 All tests completed!")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    return True

def test_api_endpoint():
    """Test the API endpoint directly"""

    try:
        import requests

        # Test the API
        api_url = "http://localhost:8000/api/v1/query/"
        test_query = {
            "query": "What items cost more than 50000 KRW?",
            "top_k": 3,
            "retrieve_only": False
        }

        print("🌐 Testing API endpoint...")
        response = requests.post(api_url, json=test_query, timeout=30)

        if response.status_code == 200:
            result = response.json()
            print("✅ API call successful")
            print(f"📄 Retrieved {result.get('num_retrieved', 0)} receipts")

            if 'answer' in result:
                answer = result['answer']
                print(f"🤖 Answer: {answer[:200]}..." if len(answer) > 200 else f"🤖 Answer: {answer}")

            return True
        else:
            print(f"❌ API call failed: {response.status_code}")
            print(response.text)
            return False

    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API. Make sure the server is running with: python -m uvicorn app.main:app --reload")
        return False
    except Exception as e:
        print(f"❌ API test failed: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("🧪 RAG System Test Suite")
    print("=" * 60)

    # Test 1: Direct RAG engine test
    print("\n1️⃣ Testing RAG Engine directly...")
    rag_success = test_rag_system()

    # Test 2: API endpoint test
    print("\n2️⃣ Testing API endpoint...")
    api_success = test_api_endpoint()

    print("\n" + "=" * 60)
    if rag_success and api_success:
        print("🎉 ALL TESTS PASSED!")
    elif rag_success:
        print("⚠️ RAG Engine tests passed, but API tests failed")
    else:
        print("❌ Some tests failed")
    print("=" * 60)

    # Usage instructions
    print("\n📖 Usage Instructions:")
    print("1. Start the server: python -m uvicorn app.main:app --reload")
    print("2. Run this test: python test_rag_system.py")
    print("3. Or test API directly: curl -X POST http://localhost:8000/api/v1/query/ -H 'Content-Type: application/json' -d '{\"query\": \"What items cost more than 50000 KRW?\"}'")

    sys.exit(0 if (rag_success and api_success) else 1)
