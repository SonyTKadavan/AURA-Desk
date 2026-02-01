"""
LLM Client Module
Ollama integration for KB summarization.
LLM is used ONLY for summarization of retrieved KB content.
"""

import httpx
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import logger


@dataclass
class LLMResponse:
    """Response from LLM."""
    text: str
    model: str
    success: bool
    error: Optional[str] = None


class OllamaClient:
    """
    Client for Ollama LLM API.
    Used exclusively for summarizing KB content.
    """
    
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT
    
    async def generate(self, prompt: str, system_prompt: str = None) -> LLMResponse:
        """
        Generate text using Ollama.
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            
        Returns:
            LLMResponse with generated text
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                }
                
                if system_prompt:
                    payload["system"] = system_prompt
                
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json=payload
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return LLMResponse(
                        text=data.get("response", ""),
                        model=self.model,
                        success=True
                    )
                else:
                    error_msg = f"Ollama API error: {response.status_code}"
                    logger.error(error_msg)
                    return LLMResponse(
                        text="",
                        model=self.model,
                        success=False,
                        error=error_msg
                    )
        except httpx.ConnectError:
            error_msg = f"Cannot connect to Ollama at {self.base_url}. Please ensure Ollama is running."
            logger.error(error_msg)
            return LLMResponse(
                text="",
                model=self.model,
                success=False,
                error=error_msg
            )
        except Exception as e:
            error_msg = f"LLM generation error: {str(e)}"
            logger.error(error_msg)
            return LLMResponse(
                text="",
                model=self.model,
                success=False,
                error=error_msg
            )
    
    def generate_sync(self, prompt: str, system_prompt: str = None) -> LLMResponse:
        """
        Synchronous version of generate.
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            
        Returns:
            LLMResponse with generated text
        """
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                }
                
                if system_prompt:
                    payload["system"] = system_prompt
                
                response = client.post(
                    f"{self.base_url}/api/generate",
                    json=payload
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return LLMResponse(
                        text=data.get("response", ""),
                        model=self.model,
                        success=True
                    )
                else:
                    error_msg = f"Ollama API error: {response.status_code}"
                    logger.error(error_msg)
                    return LLMResponse(
                        text="",
                        model=self.model,
                        success=False,
                        error=error_msg
                    )
        except httpx.ConnectError:
            error_msg = f"Cannot connect to Ollama at {self.base_url}. Please ensure Ollama is running."
            logger.error(error_msg)
            return LLMResponse(
                text="",
                model=self.model,
                success=False,
                error=error_msg
            )
        except Exception as e:
            error_msg = f"LLM generation error: {str(e)}"
            logger.error(error_msg)
            return LLMResponse(
                text="",
                model=self.model,
                success=False,
                error=error_msg
            )
    
    async def summarize_kb_results(
        self,
        user_query: str,
        kb_results: List[Dict[str, Any]]
    ) -> LLMResponse:
        """
        Summarize KB search results for self-service resolution.
        
        IMPORTANT: LLM only summarizes retrieved content.
        It does NOT generate answers without KB context.
        
        Args:
            user_query: The user's ticket description
            kb_results: List of KB search results
            
        Returns:
            LLMResponse with summarized suggestions
        """
        if not kb_results:
            return LLMResponse(
                text="No similar solutions found in the knowledge base.",
                model=self.model,
                success=True
            )
        
        # Build context from KB results
        kb_context = "\n\n".join([
            f"--- Solution {i+1} (ID: {r['kb_id']}) ---\n"
            f"Problem: {r['problem'][:500]}...\n"
            f"Resolution: {r['resolution']}"
            for i, r in enumerate(kb_results)
        ])
        
        system_prompt = """You are a helpful IT support assistant. Your task is to summarize 
potential solutions from the knowledge base to help users resolve their issues.

IMPORTANT RULES:
1. ONLY use information from the provided knowledge base articles
2. DO NOT make up solutions or provide information not in the articles
3. Cite the KB article IDs when providing solutions
4. Be concise and user-friendly
5. If the solutions don't seem relevant, say so honestly"""

        prompt = f"""User's Issue:
{user_query}

Knowledge Base Articles Found:
{kb_context}

Based on these knowledge base articles, provide a helpful summary of potential solutions for the user's issue. 
Be specific about which KB article each suggestion comes from."""

        return await self.generate(prompt, system_prompt)
    
    def summarize_kb_results_sync(
        self,
        user_query: str,
        kb_results: List[Dict[str, Any]]
    ) -> LLMResponse:
        """Synchronous version of summarize_kb_results."""
        if not kb_results:
            return LLMResponse(
                text="No similar solutions found in the knowledge base.",
                model=self.model,
                success=True
            )
        
        # Build context from KB results
        kb_context = "\n\n".join([
            f"--- Solution {i+1} (ID: {r['kb_id']}) ---\n"
            f"Problem: {r['problem'][:500]}...\n"
            f"Resolution: {r['resolution']}"
            for i, r in enumerate(kb_results)
        ])
        
        system_prompt = """You are a helpful IT support assistant. Your task is to summarize 
potential solutions from the knowledge base to help users resolve their issues.

IMPORTANT RULES:
1. ONLY use information from the provided knowledge base articles
2. DO NOT make up solutions or provide information not in the articles
3. Cite the KB article IDs when providing solutions
4. Be concise and user-friendly
5. If the solutions don't seem relevant, say so honestly"""

        prompt = f"""User's Issue:
{user_query}

Knowledge Base Articles Found:
{kb_context}

Based on these knowledge base articles, provide a helpful summary of potential solutions for the user's issue. 
Be specific about which KB article each suggestion comes from."""

        return self.generate_sync(prompt, system_prompt)
    
    async def check_health(self) -> bool:
        """Check if Ollama is running and accessible."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False


# Singleton instance
llm_client = OllamaClient()


def get_llm_client() -> OllamaClient:
    """Get the singleton LLM client instance."""
    return llm_client
