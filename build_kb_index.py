"""
Quick script to build KB embeddings
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.kb.retriever import KBRetriever
from app.core.config import settings

def main():
    print('Building KB embeddings...')
    
    retriever = KBRetriever()
    
    # Load documents
    print(f"Loading documents from: {settings.KB_DOCUMENTS_PATH}")
    if not retriever.load_documents():
        print("ERROR: Failed to load KB documents")
        return
    
    print(f"Loaded {len(retriever.documents)} documents")
    
    # Build index
    print("Building FAISS index (this may take a few minutes)...")
    if retriever.build_index():
        print(f"KB index built successfully!")
        print(f"Total vectors: {retriever.index.ntotal}")
        print(f"Index saved to: {settings.KB_INDEX_PATH}")
    else:
        print("ERROR: Failed to build index")

if __name__ == "__main__":
    main()
