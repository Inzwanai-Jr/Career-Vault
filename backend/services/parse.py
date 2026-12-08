"""LLM-powered parsing of resume/text into structured atoms."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Final

from openai import AsyncOpenAI

from config import settings
from services.embedding import get_openai_client
from schemas import AtomCreate, Source


# System prompt for atom extraction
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


@dataclass
class ParsedAtom:
    """An atom parsed from text before validation."""
    context_kind: str
    employer: str | None = None
    role_title: str | None = None
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    project_name: str | None = None
    technologies: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    action: str | None = None
    tools: list[str] | None = None
    metrics: list[dict] | None = None
    detail: str | None = None
    source: str = "self_reported"


async def parse_text_to_atoms(text: str) -> list[AtomCreate]:
    """
    Use OpenAI to parse resume/text into structured AtomCreate objects.

    Args:
        text: Raw text from resume/LinkedIn

    Returns:
        List of validated AtomCreate objects
    """
    client = get_openai_client()

    # Use a chat model, not embedding model
    model = "gpt-4o-mini"  # Fast, cheap, good for extraction

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": EXTRACTION_PROMPT},
            {"role": "user", "content": text[:15000]},  # Limit context
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content
    if not content:
        return []

    try:
        parsed = json.loads(content)
        # Handle both array and object with "atoms" key
        atoms_data = parsed if isinstance(parsed, list) else parsed.get("atoms", [])
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse LLM response as JSON: {e}") from e

    # Convert to AtomCreate schemas
    atoms = []
    for atom_data in atoms_data:
        try:
            atom = _convert_to_atom_create(atom_data)
            atoms.append(atom)
        except (ValueError, TypeError, KeyError) as e:
            # Skip invalid atoms but continue
            print(f"Skipping invalid atom: {e}")
            continue

    return atoms


def _convert_to_atom_create(data: dict) -> AtomCreate:
    """Convert parsed dict to AtomCreate schema."""
    from schemas import (
        EducationContext,
        ExperienceContext,
        Metric,
        ProjectContext,
    )

    kind = data.get("context_kind")
    if not kind:
        raise ValueError("Missing context_kind")

    # Build context
    if kind == "experience":
        context = ExperienceContext(
            kind="experience",
            employer=data.get("employer", ""),
            role_title=data.get("role_title", ""),
            start_date=data.get("start_date", ""),
            end_date=data.get("end_date") or None,
            location=data.get("location"),
        )
    elif kind == "education":
        context = EducationContext(
            kind="education",
            institution=data.get("institution", ""),
            degree=data.get("degree", ""),
            field_of_study=data.get("field_of_study", ""),
            start_date=data.get("start_date", ""),
            end_date=data.get("end_date") or None,
        )
    elif kind == "project":
        context = ProjectContext(
            kind="project",
            project_name=data.get("project_name", ""),
            technologies=data.get("technologies", ""),
            start_date=data.get("start_date", ""),
            end_date=data.get("end_date") or None,
        )
    else:
        raise ValueError(f"Unknown context kind: {kind}")

    # Parse metrics
    metrics = []
    for m in data.get("metrics", []):
        if isinstance(m, dict) and "value" in m and "unit" in m:
            metrics.append(Metric(
                value=float(m["value"]),
                unit=str(m["unit"]),
                description=str(m.get("description", "")),
            ))

    return AtomCreate(
        context=context,
        action=data.get("action", ""),
        tools=data.get("tools", []) or [],
        metrics=metrics,
        detail=data.get("detail"),
        source=Source(data.get("source", "self_reported")),
    )