"""
Pydantic models for API requests and responses
"""
from pydantic import BaseModel, Field
from typing import Optional, List

# Request Models
class QueryRequest(BaseModel):
    """RAG query request"""
    query: str = Field(..., description="User query/question", min_length=1)
    top_k: Optional[int] = Field(5, description="Number of receipts to retrieve", ge=1, le=20)
    retrieve_only: Optional[bool] = Field(False, description="Only retrieve, don't generate answer")

class RetrieveRequest(BaseModel):
    """Retrieval-only request"""
    query: str = Field(..., description="Search query", min_length=1)
    top_k: Optional[int] = Field(5, description="Number of results", ge=1, le=20)

# Response Models
class ReceiptResult(BaseModel):
    """Single receipt result from vector search"""
    rank: int = Field(..., description="Result rank")
    score: float = Field(..., description="Similarity score")
    receipt_id: str = Field(..., description="Receipt ID")
    text: str = Field(..., description="Cleaned receipt text")
    split: Optional[str] = Field(None, description="Dataset split (train/validation/test)")

class EnhancedReceiptResult(BaseModel):
    """Single receipt result with formatted output"""
    receipt_id: str = Field(..., description="Receipt ID")
    price: str = Field(..., description="Formatted price string")

class ProcessingInfo(BaseModel):
    """Metadata about how the query was processed"""
    used_llm: bool
    used_dsa: bool
    used_vector_search: bool

class QueryResponse(BaseModel):
    """Enhanced RAG query response"""
    query: str = Field(..., description="Original query")
    answer: Optional[str] = Field(None, description="Generated answer/explanation")
    results: List[dict] = Field(default_factory=list, description="Retrieved receipts formatted for frontend")
    num_retrieved: int = Field(..., description="Number of retrieved results")
    query_intent: Optional[dict] = Field(None, description="Parsed query intent")
    skipped_generation: Optional[bool] = Field(False, description="Whether generation was skipped")
    confidence: float = Field(0.0, description="Verification confidence score")
    evidence: Optional[str] = Field(None, description="Formatted evidence string")
    processing: Optional[dict] = Field(None, description="Processing metadata")

class RetrieveResponse(BaseModel):
    """Retrieval-only response"""
    query: str = Field(..., description="Original query")
    results: List[ReceiptResult] = Field(..., description="Retrieved receipts")
    num_retrieved: int = Field(..., description="Number of results")

class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Overall status")
    retriever: Optional[dict] = Field(None, description="Retriever status")
    generator: Optional[dict] = Field(None, description="Generator status")

class ErrorResponse(BaseModel):
    """Error response"""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")