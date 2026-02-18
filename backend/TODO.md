# TODO: Improve Answer Verification System

## 1. Enhance Answer Verifier
- [x] Add fact-checking for dates, items, and cross-referencing with multiple receipts
- [x] Implement validation against structured data fields
- [x] Improve numeric verification with better margin handling

## 2. Improve Evidence Builder
- [x] Add direct source attribution with text excerpts
- [x] Implement clearer citations and per-fact confidence scores
- [x] Enhance evidence formatting for better readability

## 3. Update Generator Prompts
- [x] Make prompts more restrictive to only use provided data
- [x] Require citations in generated answers
- [x] Add instructions to avoid hallucination

## 4. Integrate Verification in RAG Engine
- [x] Run verification post-generation
- [x] Implement regeneration logic if confidence is low
- [x] Update answer generation to use verified results

## 5. Better Price-Based Retrieval
- [x] Add item-level price filtering in metadata service
- [x] Ensure retrieved receipts contain relevant items

## 6. Improved OCR Post-Processing
- [x] Add OCR artifact fixes for common misreads
- [x] Enhance number cleaning for comma-separated numbers
- [x] Fix spacing issues in numbers

## Followup Steps
- [x] Test the updated verification pipeline
- [x] Run queries to validate accuracy improvements
