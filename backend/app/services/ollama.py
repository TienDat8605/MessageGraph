"""
Ollama LLM service client for GraphRAG.

Provides async methods for:
- Chat completion (single response)
- Streaming chat completion (token-by-token)
- Text embedding generation
"""
import json
import logging
from typing import AsyncGenerator

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class OllamaService:
    """Async client for Ollama API."""

    def __init__(self):
        settings = get_settings()
        self.base_url = settings.OLLAMA_BASE_URL
        self.chat_model = settings.OLLAMA_CHAT_MODEL
        self.embed_model = settings.OLLAMA_EMBED_MODEL
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(connect=10.0, read=120.0, write=10.0, pool=10.0),
        )

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        """
        Send a chat completion request and return the full response.

        Args:
            messages: List of {"role": "user"|"assistant"|"system", "content": "..."}
            model: Override the default chat model
            system_prompt: Optional system prompt to prepend

        Returns:
            The assistant's response text
        """
        model = model or self.chat_model

        if system_prompt:
            messages = [{"role": "system", "content": system_prompt}] + messages

        try:
            response = await self.client.post(
                "/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["message"]["content"]
        except httpx.ConnectError:
            logger.error(f"Cannot connect to Ollama at {self.base_url}. Is Ollama running?")
            raise ConnectionError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Please ensure Ollama is running: 'ollama serve'"
            )
        except httpx.HTTPStatusError as e:
            logger.error(f"Ollama API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error calling Ollama: {e}")
            raise

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream a chat completion response token by token.

        Args:
            messages: List of {"role": "user"|"assistant"|"system", "content": "..."}
            model: Override the default chat model
            system_prompt: Optional system prompt to prepend

        Yields:
            Individual content tokens as they arrive
        """
        model = model or self.chat_model

        if system_prompt:
            messages = [{"role": "system", "content": system_prompt}] + messages

        try:
            async with self.client.stream(
                "POST",
                "/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.strip():
                        try:
                            data = json.loads(line)
                            if "message" in data and "content" in data["message"]:
                                token = data["message"]["content"]
                                if token:
                                    yield token
                            if data.get("done", False):
                                break
                        except json.JSONDecodeError:
                            continue
        except httpx.ConnectError:
            logger.error(f"Cannot connect to Ollama at {self.base_url}")
            raise ConnectionError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Please ensure Ollama is running: 'ollama serve'"
            )

    async def embed(
        self,
        texts: list[str],
        model: str | None = None,
    ) -> list[list[float]]:
        """
        Generate embeddings for a list of texts.

        Args:
            texts: List of text strings to embed
            model: Override the default embedding model

        Returns:
            List of embedding vectors (each is a list of floats)
        """
        model = model or self.embed_model
        embeddings = []

        for text in texts:
            try:
                response = await self.client.post(
                    "/api/embed",
                    json={
                        "model": model,
                        "input": text,
                    },
                )
                response.raise_for_status()
                data = response.json()
                # Ollama /api/embed returns {"embeddings": [[...], ...]}
                if "embeddings" in data and data["embeddings"]:
                    embeddings.append(data["embeddings"][0])
                else:
                    logger.warning(f"No embedding returned for text: {text[:50]}...")
                    embeddings.append([])
            except httpx.ConnectError:
                logger.error(f"Cannot connect to Ollama at {self.base_url}")
                raise ConnectionError(
                    f"Cannot connect to Ollama at {self.base_url}. "
                    "Please ensure Ollama is running: 'ollama serve'"
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Ollama embed error: {e.response.status_code}")
                raise

        return embeddings

    async def embed_single(self, text: str, model: str | None = None) -> list[float]:
        """Convenience method to embed a single text."""
        results = await self.embed([text], model)
        return results[0] if results else []


# Singleton instance
_ollama_service: OllamaService | None = None


def get_ollama_service() -> OllamaService:
    """Get or create the OllamaService singleton."""
    global _ollama_service
    if _ollama_service is None:
        _ollama_service = OllamaService()
    return _ollama_service


async def close_ollama_service() -> None:
    """Close the OllamaService singleton."""
    global _ollama_service
    if _ollama_service is not None:
        await _ollama_service.close()
        _ollama_service = None
