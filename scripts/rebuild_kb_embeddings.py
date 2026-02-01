"""
Script: Rebuild KB Embeddings
Builds FAISS index from KB documents for semantic search.
"""

import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.kb.retriever import KBRetriever
from backend.app.core.config import settings


def main():
    """Build KB embeddings and FAISS index."""
    print("=" * 60)
    print("AURA Desk - Knowledge Base Embedding Builder")
    print("=" * 60)
    
    # Check KB documents exist
    if not os.path.exists(settings.KB_DOCUMENTS_PATH):
        print(f"ERROR: KB documents not found at {settings.KB_DOCUMENTS_PATH}")
        sys.exit(1)
    
    # Initialize retriever
    retriever = KBRetriever()
    
    # Load documents
    print(f"\nLoading documents from: {settings.KB_DOCUMENTS_PATH}")
    if not retriever.load_documents():
        print("ERROR: Failed to load KB documents")
        sys.exit(1)
    
    print(f"Loaded {len(retriever.documents)} documents")
    
    # Build index
    print("\nBuilding embeddings and FAISS index...")
    print("(This may take a few minutes for large document sets)")
    
    if retriever.build_index():
        print("\n" + "=" * 60)
        print("INDEX BUILD COMPLETE")
        print("=" * 60)
        print(f"\nIndex saved to: {settings.KB_INDEX_PATH}")
        print(f"Embeddings saved to: {settings.KB_EMBEDDINGS_PATH}")
        print(f"Total vectors: {retriever.index.ntotal}")
        print("=" * 60)
    else:
        print("ERROR: Failed to build index")
        sys.exit(1)


if __name__ == "__main__":
    main()
