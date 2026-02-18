import sys
import os

# Add backend to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.core.rag_engine_enhanced import EnhancedRAGEngine
from app.preprocessing.reciept_parser import ReceiptParser

def test_normalization():
    print("Testing Normalization...")
    parser = ReceiptParser()
    
    # Test cases: (input, expected_integer)
    test_cases = [
        ("100,000", 100000),
        ("1,00,000", 100000),
        ("100.000,00", 100000),
        ("55.500", 55500),
        ("50,000.50", 50000),
    ]
    
    for inp, exp in test_cases:
        res = parser._parse_number(inp)
        print(f"Input: {inp} | Expected: {exp} | Got: {res}")
        assert res == exp
    print("Normalization tests passed!\n")

def test_numeric_query():
    print("Testing Numeric Query...")
    # Mock some metadata for the engine
    # In a real test, we'd use actual files or more complex mocks
    engine = EnhancedRAGEngine()
    
    # Manually inject a receipt for testing if metadata is empty
    from app.preprocessing.reciept_parser import LineItem, StructuredReceipt
    
    test_receipt = StructuredReceipt(
        receipt_id="test_001",
        items=[
            LineItem(name="Expensive Item", price=100000),
            LineItem(name="Cheap Item", price=1000)
        ],
        total=101000
    )
    engine.structured_receipts["test_001"] = test_receipt
    engine.dsa_store.add_receipt(test_receipt)
    
    # Test query
    query = "What items cost more than 50000?"
    # Query with larger top_k to find our test item among many others
    response = engine.query(query, top_k=100)
    
    print(f"Query: {query}")
    print(f"Response: {response}")
    
    assert response['query'] == query
    assert len(response['results']) > 0
    
    # Check if our test item is present in the results
    found_test_item = any(r['receipt_id'] == "test_001" and r['price'] == 100000 for r in response['results'])
    assert found_test_item, f"Test item (test_001, 100000) not found in results: {response['results']}"
    
    assert response['processing']['used_dsa'] == True
    assert response['processing']['used_vector_search'] == False
    print("Numeric query tests passed!\n")

if __name__ == "__main__":
    try:
        test_normalization()
        test_numeric_query()
        print("ALL TESTS PASSED!")
    except Exception as e:
        print(f"TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
