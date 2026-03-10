"""
Knowledge Base Retriever Module
FAISS-based semantic search for KB documents.
"""

import os
import json
import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import faiss
from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.core.logging import logger


@dataclass
class KBDocument:
    """Knowledge Base document structure."""
    kb_id: str
    title: str
    problem: str
    resolution: str
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "kb_id": self.kb_id,
            "title": self.title,
            "problem": self.problem,
            "resolution": self.resolution,
            "metadata": self.metadata
        }


@dataclass
class SearchResult:
    """Search result with similarity score."""
    document: KBDocument
    similarity_score: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            **self.document.to_dict(),
            "similarity_score": round(self.similarity_score, 4)
        }


class KBRetriever:
    """
    Knowledge Base retriever using FAISS for semantic search.
    Embeds documents using sentence-transformers.
    """
    
    def __init__(self):
        self.documents: List[KBDocument] = []
        self.embeddings: Optional[np.ndarray] = None
        self.index: Optional[faiss.Index] = None
        self.id_mapping: Dict[int, str] = {}
        self.encoder: Optional[SentenceTransformer] = None
        self.is_loaded = False
    
    def _get_encoder(self) -> SentenceTransformer:
        """Lazy load the sentence transformer model."""
        if self.encoder is None:
            logger.info("Loading sentence transformer model...")
            self.encoder = SentenceTransformer('all-MiniLM-L6-v2')
        return self.encoder
    
    def load_documents(self) -> bool:
        """
        Load KB documents from JSON file.
        
        Returns:
            True if documents loaded successfully
        """
        try:
            if not os.path.exists(settings.KB_DOCUMENTS_PATH):
                logger.warning(f"KB documents not found at: {settings.KB_DOCUMENTS_PATH}")
                return False
            
            with open(settings.KB_DOCUMENTS_PATH, 'r', encoding='utf-8') as f:
                docs_data = json.load(f)
            
            self.documents = []
            for doc in docs_data:
                self.documents.append(KBDocument(
                    kb_id=doc['kb_id'],
                    title=doc['title'],
                    problem=doc['problem'],
                    resolution=doc['resolution'],
                    metadata=doc.get('metadata', {})
                ))
            
            logger.info(f"Loaded {len(self.documents)} KB documents")
            return True
        except Exception as e:
            logger.error(f"Error loading KB documents: {e}")
            return False
    
    def load_index(self) -> bool:
        """
        Load pre-built FAISS index and embeddings.
        
        Returns:
            True if index loaded successfully
        """
        try:
            embeddings_dir = settings.KB_EMBEDDINGS_PATH
            index_path = settings.KB_INDEX_PATH
            mapping_path = os.path.join(embeddings_dir, "kb_id_mapping.json")
            embeddings_path = os.path.join(embeddings_dir, "kb_embeddings.npy")
            
            if not all(os.path.exists(p) for p in [index_path, mapping_path, embeddings_path]):
                logger.warning("KB index files not found. Please build embeddings first.")
                return False
            
            # Load FAISS index
            self.index = faiss.read_index(index_path)
            
            # Load ID mapping
            with open(mapping_path, 'r') as f:
                self.id_mapping = {int(k): v for k, v in json.load(f).items()}
            
            # Load embeddings
            self.embeddings = np.load(embeddings_path)
            
            # Load documents if not already loaded
            if not self.documents:
                self.load_documents()
            
            self.is_loaded = True
            logger.info(f"KB index loaded with {self.index.ntotal} vectors")
            return True
        except Exception as e:
            logger.error(f"Error loading KB index: {e}")
            return False
    
    def build_index(self) -> bool:
        """
        Build FAISS index from KB documents.
        Creates embeddings and saves index to disk.
        
        Returns:
            True if index built successfully
        """
        try:
            # Load documents if not loaded
            if not self.documents:
                if not self.load_documents():
                    return False
            
            logger.info(f"Building embeddings for {len(self.documents)} documents...")
            
            encoder = self._get_encoder()
            
            # Create text for embedding (combine problem and title)
            texts = [f"{doc.title} {doc.problem}" for doc in self.documents]
            
            # Generate embeddings
            self.embeddings = encoder.encode(texts, show_progress_bar=True, convert_to_numpy=True)
            
            # Normalize embeddings for cosine similarity
            faiss.normalize_L2(self.embeddings)
            
            # Create FAISS index (using Inner Product for cosine similarity on normalized vectors)
            dimension = self.embeddings.shape[1]
            self.index = faiss.IndexFlatIP(dimension)
            self.index.add(self.embeddings)
            
            # Create ID mapping
            self.id_mapping = {i: doc.kb_id for i, doc in enumerate(self.documents)}
            
            # Save to disk
            embeddings_dir = settings.KB_EMBEDDINGS_PATH
            os.makedirs(embeddings_dir, exist_ok=True)
            
            faiss.write_index(self.index, settings.KB_INDEX_PATH)
            
            with open(os.path.join(embeddings_dir, "kb_id_mapping.json"), 'w') as f:
                json.dump(self.id_mapping, f)
            
            np.save(os.path.join(embeddings_dir, "kb_embeddings.npy"), self.embeddings)
            
            self.is_loaded = True
            logger.info(f"KB index built and saved with {len(self.documents)} documents")
            return True
        except Exception as e:
            logger.error(f"Error building KB index: {e}")
            return False
    
    def search(self, query: str, top_k: int = None) -> List[SearchResult]:
        """
        Search KB for similar documents.
        
        Args:
            query: Search query text
            top_k: Number of results to return (default from settings)
            
        Returns:
            List of SearchResult objects with similarity scores
        """
        if not self.is_loaded:
            if not self.load_index():
                logger.warning("KB index not available")
                return []
        
        top_k = top_k or settings.KB_TOP_K_RESULTS
        
        # Encode query
        encoder = self._get_encoder()
        query_embedding = encoder.encode([query], convert_to_numpy=True)
        faiss.normalize_L2(query_embedding)
        
        # Search
        scores, indices = self.index.search(query_embedding, min(top_k, len(self.documents)))
        
        results = []
        threshold = settings.KB_SIMILARITY_THRESHOLD
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and idx < len(self.documents) and float(score) >= threshold:
                results.append(SearchResult(
                    document=self.documents[idx],
                    similarity_score=float(score)
                ))
        
        raw_top_score = float(scores[0][0]) if len(scores[0]) > 0 else 0.0
        logger.info(f"KB search: top_score={raw_top_score:.4f}, threshold={threshold}, results={len(results)}")
        return results
    
    def get_document_by_id(self, kb_id: str) -> Optional[KBDocument]:
        """Get a specific KB document by ID."""
        if not self.documents:
            self.load_documents()
        
        for doc in self.documents:
            if doc.kb_id == kb_id:
                return doc
        return None


# Singleton instance
kb_retriever = KBRetriever()


def get_retriever() -> KBRetriever:
    """Get the singleton retriever instance."""
    return kb_retriever
