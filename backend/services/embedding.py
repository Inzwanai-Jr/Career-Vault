"""OpenAI embedding service for career claim verification."""

from __future__ import annotations

from functools import lru_cache
from typing import Final

from config import settings
from openai import AsyncOpenAI
from services.llm import get_llm_client

# Model constant — single source of truth for embedding dimensions
EMBEDDING_MODEL: Final[str] = "text-embedding-3-small"
EMBEDDING_DIMENSIONS: Final[int] = 1536


@lru_cache(maxsize=1)
def _get_openai_embedding_client():
    """Create and cache the AsyncOpenAI client for embeddings (or mock)."""
    if not settings.openai_api_key:
        # Mock embeddings for local testing without OpenAI credits
        class MockEmbeddings:
            async def create(self, model: str, input, dimensions: int):
                texts = input if isinstance(input, list) else [input]
                return type(
                    "MockResponse",
                    (),
                    {
                        "data": [
                            type("MockData", (), {"embedding": [0.1] * dimensions})() for _ in texts
                        ]
                    },
                )()

        class MockClient:
            embeddings = MockEmbeddings()

        return MockClient()
    return AsyncOpenAI(api_key=settings.openai_api_key)


def get_openai_client():
    """
    Backwards compatible — returns an object with .embeddings and .chat.completions.

    For embeddings: uses OpenAI (or mock if no key)
    For chat: uses the LLM adapter (OpenAI/Ollama/Mock)
    """
    embedding_client = _get_openai_embedding_client()
    llm_client = get_llm_client()

    class ChatCompletionsWrapper:
        async def create(
            self,
            model: str,
            messages,
            temperature: float,
            response_format: dict | None = None,
            max_tokens: int | None = None,
        ):
            resp = await llm_client.chat(messages, temperature, max_tokens, response_format)
            # Return in OpenAI format
            return type(
                "MockResponse",
                (),
                {
                    "choices": [
                        type(
                            "MockChoice",
                            (),
                            {"message": type("MockMessage", (), {"content": resp.content})()},
                        )()
                    ]
                },
            )()

    class UnifiedClient:
        embeddings = embedding_client.embeddings
        chat = type("Chat", (), {"completions": ChatCompletionsWrapper()})()

    return UnifiedClient()


async def embed_text(text: str) -> list[float]:
    """
    Generate embedding for a single text using text-embedding-3-small.

    Returns list of 1536 floats (the embedding vector).
    """
    client = _get_openai_embedding_client()
    response = await client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=text,
        dimensions=EMBEDDING_DIMENSIONS,
    )
    return response.data[0].embedding


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings for multiple texts in a single API call.

    More efficient than calling embed_text repeatedly.
    """
    if not texts:
        return []

    client = _get_openai_embedding_client()
    response = await client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts,
        dimensions=EMBEDDING_DIMENSIONS,
    )
    return [item.embedding for item in response.data]


def format_embedding_for_storage(embedding: list[float]) -> str:
    """
    Convert embedding list to pgvector-compatible TEXT format.

    pgvector expects: '[0.1,0.2,0.3,...]' (no spaces after commas)
    """
    return "[" + ",".join(f"{x:.6f}" for x in embedding) + "]"


def parse_embedding_from_storage(embedding_str: str) -> list[float]:
    """
    Parse pgvector TEXT format back to list of floats.

    Handles both '[0.1,0.2,...]' and '0.1,0.2,...' formats.
    """
    s = embedding_str.strip()
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1]
    return [float(x) for x in s.split(",")]
