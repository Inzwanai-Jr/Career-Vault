"""OpenAI embedding service for career claim verification."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Final

from openai import AsyncOpenAI

from config import settings

# Model constant — single source of truth for embedding dimensions
EMBEDDING_MODEL: Final[str] = "text-embedding-3-small"
EMBEDDING_DIMENSIONS: Final[int] = 1536


@lru_cache(maxsize=1)
def get_openai_client():
    """Create and cache the AsyncOpenAI client (or mock for local testing)."""
    if not settings.openai_api_key:
        # Mock client for local testing without OpenAI credits
        class MockEmbeddings:
            async def create(self, model: str, input, dimensions: int):
                texts = input if isinstance(input, list) else [input]
                return type('MockResponse', (), {
                    'data': [type('MockData', (), {'embedding': [0.1] * dimensions})() for _ in texts]
                })()

        class MockChatCompletions:
            async def create(self, model: str, messages, temperature: float, response_format: dict | None = None):
                # For generation, return mock bullets
                if response_format and response_format.get("type") == "json_object":
                    return type('MockResponse', (), {
                        'choices': [type('MockChoice', (), {
                            'message': type('MockMessage', (), {
                                'content': json.dumps({
                                    "bullets": [
                                        {
                                            "bullet": "Led a team of 5 engineers to build real-time analytics platform processing 10M events/day, reducing latency by 40% [mock-atom-id]",
                                            "atom_ids": ["mock-atom-id"],
                                            "confidence": 0.9
                                        },
                                        {
                                            "bullet": "Built scalable microservices with Python, Kubernetes, and PostgreSQL, improving reliability to 99.99% [mock-atom-id]",
                                            "atom_ids": ["mock-atom-id"],
                                            "confidence": 0.85
                                        },
                                        {
                                            "bullet": "Mentored 10+ engineers and implemented CI/CD pipelines reducing deployment time by 80% [mock-atom-id]",
                                            "atom_ids": ["mock-atom-id"],
                                            "confidence": 0.8
                                        }
                                    ]
                                })
                            })()
                        })()]
                    })()
                # For summary, return plain text
                return type('MockResponse', (), {
                    'choices': [type('MockChoice', (), {
                        'message': type('MockMessage', (), {
                            'content': "This role requires a Senior Software Engineer with Python, Kubernetes, and distributed systems experience to build scalable microservices and improve reliability."
                        })()
                    })()]
                })()

        class MockClient:
            embeddings = MockEmbeddings()
            chat = type('MockChat', (), {'completions': MockChatCompletions()})()
        return MockClient()
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def embed_text(text: str) -> list[float]:
    """
    Generate embedding for a single text using text-embedding-3-small.

    Returns list of 1536 floats (the embedding vector).
    """
    client = get_openai_client()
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

    client = get_openai_client()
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