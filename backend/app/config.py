"""
Configuration settings for Receipt RAG System
"""
from pydantic_settings import BaseSettings
from pydantic import field_validator, model_validator
from pathlib import Path
from typing import Optional

class Settings(BaseSettings):
    """Application settings"""
    
    # Project paths
    PROJECT_ROOT: Path = Path(__file__).parent.parent.parent
    MODELS_DIR: Path = PROJECT_ROOT / "models"
    DATA_DIR: Path = PROJECT_ROOT / "data"
    
    # Model paths - will be converted to absolute paths
    VECTOR_STORE_PATH: str = "models/vector_store/receipts.index"
    METADATA_PATH: str = "models/vector_store/metadata.json"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    
    # Ollama configuration
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    OLLAMA_TIMEOUT: int = 30
    
    # API settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"
    DEBUG: bool = True
    
    # Retrieval settings
    TOP_K_RETRIEVAL: int = 5
    MAX_CONTEXT_RECEIPTS: int = 3
    
    # Generation settings
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 512
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"
    
    # CORS
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:5173"]
    
    @model_validator(mode='after')
    def resolve_paths(self):
        """Convert relative paths to absolute paths"""
        # Convert string paths to absolute Path objects
        vector_path = Path(self.VECTOR_STORE_PATH)
        if not vector_path.is_absolute():
            self.VECTOR_STORE_PATH = str(self.PROJECT_ROOT / self.VECTOR_STORE_PATH)
        
        metadata_path = Path(self.METADATA_PATH)
        if not metadata_path.is_absolute():
            self.METADATA_PATH = str(self.PROJECT_ROOT / self.METADATA_PATH)
        
        return self
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"

# Global settings instance
settings = Settings()