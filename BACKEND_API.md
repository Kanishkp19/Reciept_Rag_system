# Receipt RAG Backend API Documentation

This document describes the structure and endpoints of the Receipt RAG backend to facilitate frontend development.

## Base URL
Default: `http://localhost:8000`
API Prefix: `/api/v1`

## Authentication
Currently, no authentication is required for internal development.

---

## Endpoints

### 1. `POST /api/v1/query/`
The primary endpoint for asking questions about receipts. It uses the Enhanced RAG Engine to route queries between Deterministic (DSA) and Probabilistic (Ollama) paths.

**Request Body (`QueryRequest`):**
```json
{
  "query": "string",       // The question (e.g., "What items cost more than 50000?")
  "top_k": 5,              // Optional: Number of receipts to consider (default: 5)
  "retrieve_only": false   // Optional: If true, skips LLM answer generation
}
```

**Response Body (`QueryResponse`):**
```json
{
  "query": "string",       // Original query
  "answer": "string",      // Natural language explanation
  "results": [             // List of matched items
    {
      "receipt_id": "string",
      "price": "string"    // Formatted price (e.g., "55,000 KRW")
    }
  ],
  "evidence": "string",    // Markdown-formatted evidence chain for verification
  "confidence": 0.85,      // System confidence score (0.0 to 1.0)
  "processing": {          // Metadata about the processing strategy used
    "used_llm": false,
    "used_dsa": true,
    "used_vector_search": false
  }
}
```

### 2. `POST /api/v1/retrieve/`
Used for raw semantic search across receipt texts without any filtering or reasoning.

**Request Body (`RetrieveRequest`):**
```json
{
  "query": "string",
  "top_k": 5
}
```

**Response Body (`RetrieveResponse`):**
```json
{
  "query": "string",
  "results": [
    {
      "rank": 1,
      "score": 0.89,
      "receipt_id": "receipt_001",
      "text": "CLEANED_OCR_TEXT",
      "split": "train"
    }
  ],
  "num_retrieved": 1
}
```

### 3. `GET /api/v1/health/`
Checks the health of internal components.

**Response Body:**
```json
{
  "status": "healthy",
  "retriever": { "status": "active", "index_size": 1000 },
  "generator": { "status": "active", "model": "llama3.1:8b" }
}
```

---

## Quality & Truth-First Rules
The frontend should respect the following system guarantees:
- **Confidence Gating**: The backend enforces a hard floor of **0.65** for structured answers. If confidence is lower, the result list will be empty or results will be omitted.
- **Truth-First Evidence**: Always display the `evidence` field next to or below the `answer` to allow users to verify the data points.
- **Is Inferred Flag**: (Internal) Items that are "guessed" by the system are currently hidden from the final API output to ensure 100% accuracy in structured results.

## Suggested Frontend Features
1. **Query Input**: A search bar for natural language questions.
2. **Answer Display**: A primary area for the `answer` text.
3. **Evidence Card**: A sidebar or collapsible section rendered as Markdown from the `evidence` field.
4. **Results Interactive List**: A list of receipts with their IDs and prices. Clicking a receipt ID could potentially trigger a more detailed retrieval.
5. **Confidence Indicator**: A progress bar or badge showing the `confidence` score.
6. **Processing Badges**: Visual indicators (pill-style badges) for `Used DSA`, `Used LLM`, etc.
