#!/usr/bin/env python3
"""
Rebuild Vector Store with Improved Preprocessing
Uses ReceiptParser and ReceiptChunker to create clean, structured metadata
"""
import json
import faiss
import numpy as np
from pathlib import Path
from typing import List, Dict
from tqdm import tqdm

# Setup paths
PROJECT_ROOT = Path(__file__).parent.parent
MODELS_DIR = PROJECT_ROOT / "models" / "vector_store"
DATA_DIR = PROJECT_ROOT / "data"

# Import preprocessing components
import sys
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.preprocessing.reciept_parser import ReceiptParser, StructuredReceipt
from app.preprocessing.receipt_chunker import ReceiptChunker
from app.core.embedder import Embedder
from app.utils.logger import get_logger

logger = get_logger()

def load_raw_metadata(path: str) -> List[Dict]:
    """Load existing metadata with raw OCR text"""
    with open(path, 'r') as f:
        return json.load(f)

def parse_and_process_receipts(raw_metadata: List[Dict], parser: ReceiptParser, chunker: ReceiptChunker) -> List[Dict]:
    """Parse raw receipts into structured format and generate clean chunks"""
    processed_receipts = []
    
    for item in tqdm(raw_metadata, desc="Processing receipts"):
        receipt_id = item['id']
        raw_text = item['text']
        split = item.get('split', 'unknown')
        
        try:
            # Parse with the new ReceiptParser
            structured = parser.parse(receipt_id, raw_text)
            
            # Generate clean chunks with ReceiptChunker
            chunks = chunker.chunk_receipt(structured)
            
            # Build clean text for embedding (combine chunks)
            clean_text_parts = []
            for chunk in chunks:
                clean_text_parts.append(chunk['text'])
            clean_text = " | ".join(clean_text_parts)
            
            # Create processed metadata entry
            processed_item = {
                'id': receipt_id,
                'split': split,
                'text': clean_text,  # Clean text for embedding
                'raw_text': raw_text,  # Keep original for reference
                'structured': structured.to_dict(),  # Full structured data
                'chunks': chunks,
                'confidence': structured.confidence,
                'extraction_quality': structured.extraction_quality,
                'max_price': structured.max_price,
                'total': structured.total,
                'item_count': len(structured.items)
            }
            
            processed_receipts.append(processed_item)
            
        except Exception as e:
            logger.warning(f"Failed to process {receipt_id}: {e}")
            # Fallback: use cleaned raw text
            processed_item = {
                'id': receipt_id,
                'split': split,
                'text': raw_text[:500],  # Truncate for safety
                'raw_text': raw_text,
                'confidence': 0.0,
                'extraction_quality': 'failed'
            }
            processed_receipts.append(processed_item)
    
    return processed_receipts

def build_faiss_index(processed_receipts: List[Dict], embedder: Embedder) -> faiss.Index:
    """Build FAISS index from processed receipts"""
    logger.info("Building FAISS index...")
    
    # Extract texts for embedding
    texts = [r['text'] for r in processed_receipts]
    
    # Generate embeddings
    embeddings = embedder.encode_batch(texts)
    
    # Normalize embeddings for cosine similarity
    faiss.normalize_L2(embeddings)
    
    # Create index
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)  # Inner product (cosine after normalization)
    index.add(embeddings)
    
    logger.info(f"✓ FAISS index built: {index.ntotal} vectors, dim={dimension}")
    
    return index

def save_new_vector_store(index: faiss.Index, processed_receipts: List[Dict], output_dir: Path):
    """Save new FAISS index and metadata"""
    # Save FAISS index
    index_path = output_dir / "receipts.index"
    faiss.write_index(str(index_path), str(index_path))
    logger.info(f"✓ Saved FAISS index to {index_path}")
    
    # Save metadata (without full structured data to keep file size manageable)
    metadata_path = output_dir / "metadata.json"
    
    # Create simplified metadata for retrieval
    simplified_metadata = []
    for r in processed_receipts:
        simplified = {
            'id': r['id'],
            'split': r['split'],
            'text': r['text'],
            'confidence': r.get('confidence', 0.0),
            'extraction_quality': r.get('extraction_quality', 'unknown'),
            'total': r.get('total'),
            'max_price': r.get('max_price', 0),
            'item_count': r.get('item_count', 0)
        }
        simplified_metadata.append(simplified)
    
    with open(metadata_path, 'w') as f:
        json.dump(simplified_metadata, f, indent=2)
    logger.info(f"✓ Saved metadata to {metadata_path}")
    
    # Save full structured metadata separately (for debugging)
    full_metadata_path = output_dir / "metadata_full.json"
    with open(full_metadata_path, 'w') as f:
        json.dump(processed_receipts, f, indent=2)
    logger.info(f"✓ Saved full metadata to {full_metadata_path}")

def main():
    """Main function to rebuild vector store"""
    logger.info("="*60)
    logger.info("🔄 Rebuilding Vector Store with Improved Preprocessing")
    logger.info("="*60)
    
    # Paths
    input_metadata_path = MODELS_DIR / "metadata.json"
    output_dir = MODELS_DIR
    
    if not input_metadata_path.exists():
        logger.error(f"Input metadata not found: {input_metadata_path}")
        return
    
    # Step 1: Load raw metadata
    logger.info(f"\n📂 Loading raw metadata from {input_metadata_path}")
    raw_metadata = load_raw_metadata(str(input_metadata_path))
    logger.info(f"   Loaded {len(raw_metadata)} receipts")
    
    # Step 2: Initialize preprocessing components
    logger.info("\n⚙️  Initializing preprocessing components...")
    parser = ReceiptParser()
    chunker = ReceiptChunker()
    embedder = Embedder()
    logger.info("   ✓ ReceiptParser, ReceiptChunker, Embedder initialized")
    
    # Step 3: Process all receipts
    logger.info("\n🔨 Processing receipts with improved parser...")
    processed_receipts = parse_and_process_receipts(raw_metadata, parser, chunker)
    
    # Summary
    high_quality = sum(1 for r in processed_receipts if r.get('extraction_quality') == 'high')
    medium_quality = sum(1 for r in processed_receipts if r.get('extraction_quality') == 'medium')
    low_quality = sum(1 for r in processed_receipts if r.get('extraction_quality') == 'low')
    
    logger.info(f"\n📊 Processing Summary:")
    logger.info(f"   High quality:   {high_quality}")
    logger.info(f"   Medium quality: {medium_quality}")
    logger.info(f"   Low quality:    {low_quality}")
    
    # Step 4: Build FAISS index
    logger.info("\n📐 Building FAISS index...")
    index = build_faiss_index(processed_receipts, embedder)
    
    # Step 5: Save new vector store
    logger.info("\n💾 Saving new vector store...")
    save_new_vector_store(index, processed_receipts, output_dir)
    
    logger.info("\n" + "="*60)
    logger.info("✅ Vector store rebuild complete!")
    logger.info("="*60)
    
    # Show sample output
    logger.info("\n📝 Sample processed receipt:")
    if processed_receipts:
        sample = processed_receipts[0]
        logger.info(f"   ID: {sample['id']}")
        logger.info(f"   Quality: {sample.get('extraction_quality')}")
        logger.info(f"   Clean text: {sample['text'][:100]}...")

if __name__ == "__main__":
    main()

