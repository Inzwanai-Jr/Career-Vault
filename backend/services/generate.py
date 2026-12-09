"""Bullet generator service - RAG-based tailored resume bullet generation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Final

from schemas import Atom, BulletRequest, GeneratedBullet, GenerateResponse
from services.embedding import EMBEDDING_DIMENSIONS, embed_text, get_openai_client

# System prompt for bullet generation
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

# System prompt for job description summary
SUMMARY_PROMPT: Final[str] = """
Summarize the key requirements, technologies, and desired outcomes from this job description in 2-3 sentences. Focus on what a candidate needs to demonstrate.
"""


@dataclass
class AtomWithEmbedding:
    """An atom with its embedding for similarity search."""
    atom: Atom
    embedding: list[float]


async def retrieve_relevant_atoms(
    job_description: str,
    session,
    top_k: int = 10,
) -> list[Atom]:
    """
    Retrieve atoms most relevant to the job description using pgvector similarity search.

    Args:
        job_description: The job description text
        session: Database session
        top_k: Number of atoms to retrieve

    Returns:
        List of Atom objects sorted by relevance
    """
    # Embed the job description
    job_embedding = await embed_text(job_description)

    # Format embedding for pgvector
    from services.embedding import format_embedding_for_storage
    embedding_str = format_embedding_for_storage(job_embedding)

    # Query pgvector for similar atoms
    # Note: vector dimension must be a constant, not a parameter
    # ae.embedding is TEXT, need to cast to vector
    from sqlalchemy import text


    sql = text(f"""
        SELECT a.id, a.context_kind, a.context_json, a.action, a.tools, a.metrics,
               a.detail, a.source, a.created_at, a.updated_at,
               1 - (ae.embedding::vector({EMBEDDING_DIMENSIONS}) <=> CAST(:embedding AS vector({EMBEDDING_DIMENSIONS}))) as similarity
        FROM atoms a
        JOIN atom_embeddings ae ON ae.atom_id = a.id
        ORDER BY ae.embedding::vector({EMBEDDING_DIMENSIONS}) <=> CAST(:embedding AS vector({EMBEDDING_DIMENSIONS}))
        LIMIT :top_k
    """)

    result = await session.execute(
        sql,
        {
            "embedding": embedding_str,
            "top_k": top_k,
        }
    )

    rows = result.fetchall()

    # Convert rows to Atom objects
    atoms = []
    for row in rows:
        atom_dict = {
            "id": str(row.id),
            "context": row.context_json,
            "action": row.action,
            "tools": row.tools or [],
            "metrics": row.metrics or [],
            "detail": row.detail,
            "source": row.source,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
        # Validate with schema
        atom = Atom.model_validate(atom_dict)
        atoms.append(atom)

    return atoms


async def generate_bullets(
    request: BulletRequest,
    session,
) -> GenerateResponse:
    """
    Generate tailored resume bullets for a job description using RAG.

    Args:
        request: BulletRequest with job description and parameters
        session: Database session

    Returns:
        GenerateResponse with generated bullets
    """
    # Retrieve relevant atoms
    atoms = await retrieve_relevant_atoms(
        job_description=request.job_description,
        session=session,
        top_k=request.top_k_atoms,
    )

    if not atoms:
        return GenerateResponse(
            bullets=[],
            job_description_summary="No relevant atoms found in your career vault.",
            retrieved_atom_count=0,
        )

    # Prepare atom data for LLM
    atom_data = []
    for atom in atoms:
        atom_data.append({
            "id": atom.id,
            "context": atom.context.model_dump(mode="json"),
            "action": atom.action,
            "tools": atom.tools,
            "metrics": [m.model_dump(mode="json") for m in atom.metrics],
            "detail": atom.detail,
        })

    # Generate bullets with LLM
    client = get_openai_client()

    # Use chat model for generation
    model = "gpt-4o-mini"

    atoms_json = json.dumps(atom_data, indent=2)

    user_prompt = f"""
Job Description:
{request.job_description}

Available Career Atoms (use ONLY these, cite by ID):
{atoms_json}

Generate up to {request.max_bullets} tailored resume bullets that match the job requirements.
Each bullet must cite 1-3 atom IDs in square brackets at the end.
"""

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": GENERATION_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content
    if not content:
        return GenerateResponse(
            bullets=[],
            job_description_summary="Failed to generate bullets.",
            retrieved_atom_count=len(atoms),
        )

    try:
        parsed = json.loads(content)
        bullets_data = parsed.get("bullets", [])
    except json.JSONDecodeError:
        return GenerateResponse(
            bullets=[],
            job_description_summary="Failed to parse LLM response.",
            retrieved_atom_count=len(atoms),
        )

    # Generate job description summary
    summary_response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SUMMARY_PROMPT},
            {"role": "user", "content": request.job_description[:8000]},
        ],
        temperature=0.3,
    )

    summary = summary_response.choices[0].message.content or "Summary unavailable."

    # Convert to response schema
    bullets = [
        GeneratedBullet(
            bullet=b.get("bullet", ""),
            atom_ids=b.get("atom_ids", []),
            confidence=float(b.get("confidence", 0.5)),
        )
        for b in bullets_data[:request.max_bullets]
    ]

    return GenerateResponse(
        bullets=bullets,
        job_description_summary=summary,
        retrieved_atom_count=len(atoms),
    )