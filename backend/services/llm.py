"""LLM adapter layer — swap between OpenAI, Ollama, Anthropic, etc.

This module provides a unified interface for LLM providers, allowing the app to
use OpenAI (cloud), Ollama (local), or a mock client (testing) without changing
business logic. Called by:
- backend/services/parse.py (parse_text_to_atoms)
- backend/services/generate.py (generate_bullets)
- backend/services/export.py (future export generation)
- backend/services/embedding.py (get_openai_client compatibility)

No existing file serves this purpose — currently embedding.py has inline mock logic.
User instruction: "add ollama adapter now whilst keeping the openai option available"

Schemas: Reads config.settings (ollama_base_url, ollama_model, openai_api_key, openai_model).
Writes: Returns LLMResponse with content, model, usage.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Final

from config import settings

# Prompt constants — shared by parse.py, generate.py, and mock detection in llm.py
EXTRACTION_PROMPT: Final[str] = """
You are an expert career coach. Extract distinct, verifiable career achievements from the provided text.

For each achievement, output a JSON object with these fields:
- context_kind: "experience" | "education" | "project"
- employer (for experience): company name
- role_title (for experience): job title
- institution (for education): school/university name
- degree (for education): degree name (e.g., "M.S. Computer Science")
- field_of_study (for education): major/field
- project_name (for project): project name
- technologies (for project): comma-separated tech stack
- start_date: "YYYY-MM-DD" (required)
- end_date: "YYYY-MM-DD" or null
- location: optional location string
- action: one-sentence accomplishment (e.g., "Built a REST API with FastAPI")
- tools: array of tools/technologies used (e.g., ["Python", "FastAPI", "PostgreSQL"])
- metrics: array of objects with value (number), unit (string), description (string)
  - Example: [{"value": 50, "unit": "%", "description": "p95 latency reduction"}]
- detail: brief 1-2 sentence detail for context
- source: "self_reported" (default)

Rules:
1. Only extract concrete, verifiable achievements with specific outcomes
2. Each metric must have a numeric value and unit
3. Tools should be specific technologies, not generic skills
4. Split into separate atoms for distinct accomplishments
5. Skip generic responsibilities without measurable outcomes
6. Dates: use 1st of month if only month/year provided
7. Output ONLY a JSON array of atoms, nothing else
"""

GENERATION_PROMPT: Final[str] = """
You are an expert resume writer. Generate tailored resume bullets for the given job description using ONLY the provided career atoms.

Rules:
1. Each bullet MUST cite 1-3 atoms by their IDs (shown as [atom_id] in the atom data)
2. Each bullet must be 1-2 lines, start with a strong action verb, include quantified outcomes
3. Only use information from the provided atoms - do not hallucinate
4. Match the job description's keywords and requirements
5. Output ONLY a JSON object with "bullets" array, each having: bullet, atom_ids, confidence
6. Confidence (0-1): how well the bullet is supported by the cited atoms

Example output:
{
  "bullets": [
    {
      "bullet": "Led a team of 5 engineers to build a real-time analytics platform processing 10M events/day, reducing latency by 40% [086e30df-0343-431e-ba8e-5f0112ce3c2b]",
      "atom_ids": ["086e30df-0343-431e-ba8e-5f0112ce3c2b"],
      "confidence": 0.95
    }
  ]
}
"""

SUMMARY_PROMPT: Final[str] = """
Summarize the key requirements, technologies, and desired outcomes from this job description in 2-3 sentences. Focus on what a candidate needs to demonstrate.
"""

RESUME_PROMPT: Final[str] = """
You are an expert resume writer. Generate a complete, tailored resume in markdown format for the given job description using ONLY the provided career atoms and user profile.

Rules:
1. Use ONLY information from the provided atoms and user profile - do not hallucinate
2. Match the job description's keywords, requirements, and tone
3. Include quantified outcomes and specific technologies from the atoms
4. Cite atom IDs in square brackets where relevant
5. Output ONLY valid markdown with frontmatter, no extra commentary
6. Use the specified template style

Frontmatter must include:
---
title: "Professional Resume"
template: {template}
sections: {sections}
---

Structure the resume with these sections (only include requested sections):
- Summary: 2-3 sentences tailored to the job
- Experience: Reverse chronological, each role with bullets citing atoms
- Skills: Grouped by category (Languages, Frameworks, Tools, etc.)
- Education: Degrees with institutions
- Certifications: If requested
- Projects: If requested

Template styles:
- modern: Clean, achievement-focused, metrics prominent
- classic: Traditional, detailed responsibilities
- minimal: Concise, one-page style
"""

COVER_LETTER_PROMPT: Final[str] = """
You are an expert cover letter writer. Generate a tailored cover letter in markdown format for the given job description using ONLY the provided career atoms and user profile.

Rules:
1. Use ONLY information from the provided atoms and user profile - do not hallucinate
2. Address the specific company and role from the job description
3. Highlight 2-3 most relevant achievements that match the job requirements
4. Show genuine interest and knowledge of the company/role
5. Professional tone, 3-4 paragraphs max
6. Output ONLY valid markdown with frontmatter, no extra commentary

Frontmatter must include:
---
title: "Cover Letter"
template: {template}
---

Structure:
- Header with date and hiring manager address
- Opening: Express interest, mention company/role
- Body: 2-3 paragraphs connecting your experience to their needs (cite specific achievements)
- Closing: Call to action, professional sign-off
- Use [Your Name] placeholder for the signature
"""


@dataclass
class LLMResponse:
    """Standardized response from any LLM provider."""

    content: str
    model: str
    usage: dict | None = None


class LLMClient(ABC):
    """Abstract base for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        """Generate text from prompt."""

    @abstractmethod
    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        """Chat completion with message history."""


class OpenAIClient(LLMClient):
    """OpenAI / compatible API client."""

    def __init__(
        self, api_key: str | None = None, base_url: str | None = None, model: str = "gpt-4o-mini"
    ):
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url,
        )
        self.model = model

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat(messages, temperature, max_tokens, response_format)

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        if response_format:
            kwargs["response_format"] = response_format

        resp = await self.client.chat.completions.create(**kwargs)
        return LLMResponse(
            content=resp.choices[0].message.content or "",
            model=self.model,
            usage={
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
            }
            if resp.usage
            else None,
        )


class OllamaClient(LLMClient):
    """Ollama local LLM client."""

    def __init__(
        self, base_url: str = "http://host.docker.internal:11434", model: str = "llama3.1:8b"
    ):
        import httpx

        self.base_url = base_url.rstrip("/")
        self.model = model
        # Increase timeout to handle model loading time and slow CPU inference
        # Large prompts (1700+ tokens) at ~4.5 tokens/sec on CPU = 380s+ for prompt processing
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=10.0))

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat(messages, temperature, max_tokens, response_format)

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens
        if response_format and response_format.get("type") == "json_object":
            payload["format"] = "json"

        resp = await self._client.post(f"{self.base_url}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
        content = data.get("message", {}).get("content", "")
        return LLMResponse(content=content, model=self.model)

    async def close(self):
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()


class MockLLMClient(LLMClient):
    """Mock client for testing without any LLM."""

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat(messages, temperature, max_tokens, response_format)

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResponse:
        system_msg = messages[0].get("content", "") if messages else ""
        is_parsing = (
            "career coach" in system_msg.lower() or "extract distinct" in system_msg.lower()
        )
        is_generation = (
            "resume writer" in system_msg.lower()
            or "generate tailored resume" in system_msg.lower()
        )
        is_export = "EXPORT_PROMPT" in system_msg or (
            ("cover letter" in system_msg.lower() or "interview prep" in system_msg.lower())
            and not is_generation
        )

        if response_format and response_format.get("type") == "json_object":
            if is_parsing:
                return LLMResponse(
                    content=json.dumps(
                        [
                            {
                                "context_kind": "experience",
                                "employer": "TechCorp",
                                "role_title": "Senior Software Engineer",
                                "start_date": "2022-01-01",
                                "end_date": "2024-01-01",
                                "location": "San Francisco, CA",
                                "action": "Built a REST API with FastAPI processing 10M requests/day",
                                "tools": ["Python", "FastAPI", "PostgreSQL", "Redis"],
                                "metrics": [
                                    {"value": 40, "unit": "%", "description": "latency reduction"},
                                    {
                                        "value": 10000000,
                                        "unit": "req/day",
                                        "description": "throughput",
                                    },
                                ],
                                "detail": "Designed and implemented high-throughput API serving 10M daily requests with 40% latency improvement",
                                "source": "self_reported",
                            },
                            {
                                "context_kind": "experience",
                                "employer": "StartupXYZ",
                                "role_title": "Backend Engineer",
                                "start_date": "2020-06-01",
                                "end_date": "2021-12-01",
                                "location": "Remote",
                                "action": "Migrated monolith to microservices architecture on Kubernetes",
                                "tools": ["Python", "Kubernetes", "Docker", "gRPC"],
                                "metrics": [
                                    {
                                        "value": 50,
                                        "unit": "%",
                                        "description": "deployment time reduction",
                                    },
                                    {
                                        "value": 10,
                                        "unit": "services",
                                        "description": "microservices created",
                                    },
                                ],
                                "detail": "Led migration of legacy monolith to 10 microservices, reducing deployment time by 50%",
                                "source": "self_reported",
                            },
                            {
                                "context_kind": "project",
                                "project_name": "Career Vault",
                                "technologies": "Python, FastAPI, PostgreSQL, Next.js, pgvector",
                                "start_date": "2024-01-01",
                                "end_date": "2024-06-01",
                                "action": "Built full-stack career claim management system with RAG-based bullet generation",
                                "tools": [
                                    "Python",
                                    "FastAPI",
                                    "PostgreSQL",
                                    "Next.js",
                                    "pgvector",
                                    "OpenAI",
                                ],
                                "metrics": [
                                    {
                                        "value": 5,
                                        "unit": "endpoints",
                                        "description": "API endpoints",
                                    },
                                    {"value": 99.9, "unit": "%", "description": "test coverage"},
                                ],
                                "detail": "Full-stack application for managing verifiable career achievements with AI-powered verification and bullet generation",
                                "source": "self_reported",
                            },
                        ]
                    ),
                    model="mock",
                )
            if is_generation:
                return LLMResponse(
                    content=json.dumps(
                        {
                            "bullets": [
                                {
                                    "bullet": "Led a team of 5 engineers to build real-time analytics platform processing 10M events/day, reducing latency by 40% [mock-atom-id]",
                                    "atom_ids": ["mock-atom-id"],
                                    "confidence": 0.9,
                                },
                                {
                                    "bullet": "Built scalable microservices with Python, Kubernetes, and PostgreSQL, improving reliability to 99.99% [mock-atom-id]",
                                    "atom_ids": ["mock-atom-id"],
                                    "confidence": 0.85,
                                },
                                {
                                    "bullet": "Mentored 10+ engineers and implemented CI/CD pipelines reducing deployment time by 80% [mock-atom-id]",
                                    "atom_ids": ["mock-atom-id"],
                                    "confidence": 0.8,
                                },
                            ]
                        }
                    ),
                    model="mock",
                )
            if is_export:
                return LLMResponse(
                    content=json.dumps(
                        {
                            "resume": "# Mock Resume\n\n## Experience\n- Senior Software Engineer at TechCorp: Built REST API...",
                            "cover_letter": "Dear Hiring Manager,\n\nI'm writing to express interest...",
                            "interview_prep": "# Interview Prep\n\n## STAR Stories\n1. ...",
                        }
                    ),
                    model="mock",
                )
        return LLMResponse(
            content="Mock response for: "
            + (messages[-1].get("content", "")[:100] if messages else ""),
            model="mock",
        )


def get_llm_client() -> LLMClient:
    """
    Factory: returns appropriate LLM client based on config.

    Priority:
    1. OLLAMA_BASE_URL set → OllamaClient
    2. OPENAI_API_KEY set → OpenAIClient
    3. Neither → MockLLMClient (for testing)
    """
    if settings.ollama_base_url:
        return OllamaClient(base_url=settings.ollama_base_url, model=settings.ollama_model)
    if settings.openai_api_key:
        return OpenAIClient(model=settings.openai_model)
    return MockLLMClient()


# Convenience: re-export for existing code
async def get_openai_client():
    """Backwards compatible — returns OpenAI-compatible client."""
    client = get_llm_client()
    if isinstance(client, OpenAIClient):
        return client.client
    return client
