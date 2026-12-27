# ADR 001: LLM Adapter Layer for Multi-Provider Support

**Date:** 2026-12-09
**Status:** Accepted

## Context

The Career Vault application needs LLM capabilities for:
- Resume/text parsing into structured achievements (import)
- RAG-based bullet generation from job descriptions (generate)
- Future: cover letter writing, interview prep, resume export

Initially, only OpenAI API was supported. However:
- OpenAI requires API credits ($$$)
- No offline/local development capability
- Vendor lock-in limits portability
- Can't demo "local AI" at interviews without internet

## Decision

Introduce an **LLM Adapter Layer** (`backend/services/llm.py`) with:
- Abstract `LLMClient` interface defining `generate()` and `chat()`
- Concrete implementations: `OpenAIClient`, `OllamaClient`, `MockLLMClient`
- Factory `get_llm_client()` auto-selects provider via config priority:
  1. `OLLAMA_BASE_URL` set → Ollama (local)
  2. `OPENAI_API_KEY` set → OpenAI (cloud)
  3. Neither → Mock (testing)

Updated services to use adapter:
- `embedding.py`: chat completions via adapter, embeddings remain OpenAI-specific
- `parse.py`: import parsing uses adapter
- `generate.py`: bullet generation uses adapter

Config additions (`config.py`):
- `ollama_base_url: str | None` — defaults to `http://host.docker.internal:11434`
- `ollama_model: str` — defaults to `llama3.1:8b`
- `openai_model: str` — defaults to `gpt-4o-mini`

## Consequences

### Positive
- **Zero-code provider switching** — change `.env`, restart, done
- **Offline development** — Ollama runs locally, no API costs
- **Interview-ready demo** — "local AI resume generation" runs on laptop
- **Architecture showcase** — clean abstraction, dependency inversion
- **Future-proof** — add Anthropic, vLLM, etc. without touching business logic
- **Testability** — `MockLLMClient` for deterministic CI tests

### Negative
- **Abstraction overhead** — minor indirection for single-provider case
- **Embedding coupling** — embeddings still use OpenAI directly (pgvector dimension contract)
- **Ollama in Docker** — requires host networking (`host.docker.internal`) or sidecar

## Alternatives Considered

| Option | Verdict |
|--------|---------|
| LangChain/LlamaIndex | Overkill; adds heavy deps for simple chat completion |
| OpenAI-only with mock | No local capability, vendor lock-in |
| Direct HTTP to Ollama in each service | Duplicated logic, no abstraction |
| Provider-specific env vars per service | Config fragmentation |

## Implementation Notes

- `MockLLMClient` detects prompt type via system message keywords:
  - "career coach" / "extract distinct" → import parsing mock
  - "resume writer" / "generate tailored" → bullet generation mock
  - "cover letter" / "interview prep" → export mock (future)
- Returns structured JSON matching each service's expected schema
- Zero external deps for mock mode — runs in CI without network
