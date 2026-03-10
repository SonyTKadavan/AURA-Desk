"""
Knowledge Base Service
Self-service resolution with semantic search and LLM summarization.
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.kb.retriever import KBRetriever, SearchResult
from app.kb.llm_client import OllamaClient, LLMResponse
from app.models import Ticket
from app.core.logging import log_audit, logger
from app.core.config import settings


class KBService:
    """
    Service for Knowledge Base operations.
    Provides self-service resolution through semantic search and LLM summarization.
    """
    
    def __init__(self, db: Session = None):
        self.db = db
        self.retriever = KBRetriever()
        self.llm_client = OllamaClient()
    
    def search_kb(
        self,
        query: str,
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base for similar issues.
        
        Args:
            query: Search query (ticket title + description)
            top_k: Number of results to return
            
        Returns:
            List of KB search results
        """
        top_k = top_k or settings.KB_TOP_K_RESULTS
        
        results = self.retriever.search(query, top_k)
        
        return [r.to_dict() for r in results]
    
    async def get_suggestions(
        self,
        ticket_text: str,
        top_k: int = None
    ) -> Dict[str, Any]:
        """
        Get KB suggestions for a ticket with LLM summarization.
        
        Args:
            ticket_text: Combined ticket title and description
            top_k: Number of KB results to consider
            
        Returns:
            Dictionary with KB results and LLM summary
        """
        # Step 1: Search KB
        kb_results = self.search_kb(ticket_text, top_k)
        
        # Step 2: Summarize with LLM (skip if no relevant articles found)
        if not kb_results:
            return {
                "kb_articles": [],
                "summary": None,
                "llm_success": False,
                "llm_error": "No relevant KB articles found"
            }
        
        llm_response = await self.llm_client.summarize_kb_results(
            user_query=ticket_text,
            kb_results=kb_results
        )
        
        return {
            "kb_articles": kb_results,
            "summary": llm_response.text if llm_response.success else None,
            "llm_success": llm_response.success,
            "llm_error": llm_response.error
        }
    
    def get_suggestions_sync(
        self,
        ticket_text: str,
        top_k: int = None
    ) -> Dict[str, Any]:
        """
        Synchronous version of get_suggestions.
        """
        # Step 1: Search KB
        kb_results = self.search_kb(ticket_text, top_k)
        
        # Step 2: Summarize with LLM (skip if no relevant articles found)
        if not kb_results:
            return {
                "kb_articles": [],
                "summary": None,
                "llm_success": False,
                "llm_error": "No relevant KB articles found"
            }
        
        llm_response = self.llm_client.summarize_kb_results_sync(
            user_query=ticket_text,
            kb_results=kb_results
        )
        
        return {
            "kb_articles": kb_results,
            "summary": llm_response.text if llm_response.success else None,
            "llm_success": llm_response.success,
            "llm_error": llm_response.error
        }
    
    async def get_ticket_suggestions(
        self,
        ticket: Ticket
    ) -> Dict[str, Any]:
        """
        Get KB suggestions for a ticket object.
        """
        ticket_text = f"{ticket.title} {ticket.description}"
        
        result = await self.get_suggestions(ticket_text)
        
        log_audit(
            action="KB_SEARCH",
            actor_type="SYSTEM",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Found {len(result['kb_articles'])} KB matches"
        )
        
        return result
    
    def get_ticket_suggestions_sync(
        self,
        ticket: Ticket
    ) -> Dict[str, Any]:
        """
        Synchronous version of get_ticket_suggestions.
        """
        ticket_text = f"{ticket.title} {ticket.description}"
        
        result = self.get_suggestions_sync(ticket_text)
        
        log_audit(
            action="KB_SEARCH",
            actor_type="SYSTEM",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Found {len(result['kb_articles'])} KB matches"
        )
        
        return result
    
    def initialize_index(self) -> bool:
        """
        Initialize/rebuild the KB index.
        Should be run during startup or after KB updates.
        """
        return self.retriever.build_index()
    
    def load_index(self) -> bool:
        """Load existing KB index."""
        return self.retriever.load_index()
    
    async def check_llm_health(self) -> bool:
        """Check if LLM (Ollama) is available."""
        return await self.llm_client.check_health()
    
    def get_kb_stats(self) -> Dict[str, Any]:
        """Get KB statistics."""
        if not self.retriever.documents:
            self.retriever.load_documents()
        
        return {
            "total_documents": len(self.retriever.documents),
            "index_loaded": self.retriever.is_loaded,
            "index_size": self.retriever.index.ntotal if self.retriever.index else 0
        }
