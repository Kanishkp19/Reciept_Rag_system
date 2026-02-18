
# 🧾 Receipt RAG System
**High-Performance Retrieval-Augmented Generation for Receipt Intelligence**

![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/Frontend-React-61DAFB?logo=react&logoColor=black)
![FAISS](https://img.shields.io/badge/Vector%20Store-FAISS-00519A)
![TailwindCSS](https://img.shields.io/badge/UI-TailwindCSS-38B2AC)
![Ollama](https://img.shields.io/badge/LLM-Ollama-black)

---

## 📌 Overview

**Receipt RAG** is a production-style **Retrieval-Augmented Generation (RAG)** system designed to query, filter, and reason over large collections of receipt data.

Instead of sending every query directly to a language model, the system prioritizes **fast deterministic retrieval** using classical data structures and vector search, and invokes an LLM **only when explanation or reasoning is required**.

This approach ensures **speed, accuracy, and trustworthiness**.

---

## 🧠 Core Principle

> **Search first. Reason only when necessary.**

---

## ✨ Key Features

### 🚀 Performance & Optimization
- **Retrieve-Only Mode (~0.1s)** for instant factual queries
- **Early Termination Logic** to bypass LLM inference
- **LRU Cache** for repeated queries
- **Efficient DSAs** for metadata filtering

### 🔍 Hybrid Retrieval
- Semantic search using **sentence-transformers (all-MiniLM-L6)**
- **FAISS** vector store for fast similarity search
- Deterministic filtering:
  - Trie → item name lookup
  - Binary Search → price filtering
  - Heap → top-K selection

### 🧠 Intelligent RAG
- Local LLM via **Ollama (LLaMA 3.1:8B)**
- Cross-encoder re-ranking for better relevance
- Grounded answers generated only from retrieved receipts

### 🎨 Frontend Experience
- Modern UI built with **React + TailwindCSS**
- Dark theme with responsive layout
- Clear separation of:
  - Answers
  - Evidence
  - Confidence
  - Processing strategy

---

## 🏗️ Architecture

```mermaid
graph TD
    User((User)) -->|Query| UI[React Frontend]
    UI -->|REST API| API[FastAPI Backend]

    subgraph Backend Processing
        Parser[Query Parser]
        Router{Fast vs Full RAG}
        FAISS[(FAISS Vector Store)]
        Trie[Trie Search]
        BS[Binary Search]
        LLM[Ollama LLaMA 3.1]
    end

    API --> Parser --> Router
    Router -->|Fast| FAISS
    Router -->|Fast| Trie
    Router -->|Fast| BS
    Router -->|Full| LLM
````

---

## 🛠️ Tech Stack

| Layer        | Technology                            |
| ------------ | ------------------------------------- |
| Frontend     | React, Vite, TailwindCSS              |
| Backend      | FastAPI, Uvicorn                      |
| Embeddings   | sentence-transformers (all-MiniLM-L6) |
| Vector Store | FAISS                                 |
| LLM          | Ollama (LLaMA 3.1:8B)                 |
| Algorithms   | Trie, Binary Search, Heap, LRU Cache  |

---

## 🔄 System Workflow

1. User submits a natural-language query
2. Query is parsed for intent and constraints
3. Semantic retrieval fetches relevant receipts
4. DSA-based filters refine results deterministically
5. Early exit for retrieve-only queries
6. LLM generates explanation if required
7. Frontend renders results, evidence, and confidence

---

## 🚀 Getting Started

### Prerequisites

* Python 3.10+
* Node.js 18+
* Ollama installed and running

```bash
ollama pull llama3.1:8b
```

---

### Backend Setup

```bash
cd backend
pip install -r requirements.txt
PYTHONPATH=. python3 app/main.py
```

📘 API Docs:
`http://localhost:8000/docs`

---

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

🌐 Application URL:
`http://localhost:5173`

---

## 🔍 API Example

### `POST /api/v1/query/`

```json
{
  "query": "What items cost more than 50000?",
  "top_k": 5,
  "retrieve_only": true
}
```

* `retrieve_only: true` → instant retrieval
* `retrieve_only: false` → full RAG with explanation

---

## 📁 Project Structure

```text
receipt-rag-system/
├── backend/
│   ├── app/
│   │   ├── api/v1/        # Query, retrieve, health endpoints
│   │   ├── core/          # RAG engine & reranker
│   │   ├── dsa/           # Trie, Binary Search, Cache
│   │   └── services/      # Metadata handling
├── frontend/
│   ├── src/
│   │   ├── components/    # UI components
│   │   └── api.js         # API integration
└── models/
    └── vector_store/      # FAISS index & metadata
```

---

## 📈 Roadmap

* [ ] Streaming LLM responses
* [ ] Receipt image upload & OCR
* [ ] Advanced analytics dashboards
* [ ] Query history & sessions
* [ ] Multi-language support

---

## 🏁 Why This Project

This project demonstrates:

* Real-world RAG system design
* Efficient algorithmic thinking
* Responsible LLM usage
* Production-grade architecture

It is designed to be **fast, accurate, and verifiable**.

---

**Built with ❤️ and engineering discipline**

```

---

If you want next:
- 🔥 **Resume bullets**
- 🧠 **Design decisions section**
- 📊 **Benchmark & evaluation section**
- 🎤 **Interview explanation**

Just say the word.
```
