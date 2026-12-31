"""Hybrid verifier: exact match (metrics/tools) + semantic similarity (action/detail)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from database import SessionDep
from models import AtomEmbeddingTable, AtomTable
from schemas import AtomContext, Metric
from services.embedding import embed_text, format_embedding_for_storage
from sqlalchemy import select, text

# Hybrid scoring weights
EXACT_WEIGHT: Final[float] = 0.4
SEMANTIC_WEIGHT: Final[float] = 0.6

# Similarity threshold for semantic match (cosine similarity)
SIMILARITY_THRESHOLD: Final[float] = 0.78


@dataclass
class VerifierResult:
    """Result of verifying a generated bullet against stored atoms."""

    atom_id: str
    score: float  # Combined hybrid score [0, 1]
    exact_score: float  # Exact match component [0, 1]
    semantic_score: float  # Semantic similarity component [0, 1]
    matched_metrics: list[Metric]  # Metrics that matched exactly
    matched_tools: list[str]  # Tools that matched exactly
    context: AtomContext  # The atom's context for display


async def compute_exact_score(
    bullet_tools: list[str],
    bullet_metrics: list[Metric],
    atom: AtomTable,
) -> tuple[float, list[Metric], list[str]]:
    """
    Compute exact match score for tools and metrics.

    Returns (score, matched_metrics, matched_tools).
    """
    # Tool overlap (Jaccard similarity)
    bullet_tool_set = {t.lower() for t in bullet_tools}
    atom_tool_set = {t.lower() for t in atom.tools}

    if bullet_tool_set and atom_tool_set:
        tool_intersection = bullet_tool_set & atom_tool_set
        tool_union = bullet_tool_set | atom_tool_set
        tool_score = len(tool_intersection) / len(tool_union)
        matched_tools = list(tool_intersection)
    else:
        tool_score = 0.0
        matched_tools = []

    # Metric exact match (value + unit must match exactly)
    matched_metrics = []
    metric_score = 0.0

    if bullet_metrics and atom.metrics:
        atom_metrics = [Metric(**m) for m in atom.metrics]
        for bm in bullet_metrics:
            for am in atom_metrics:
                if bm.value == am.value and bm.unit == am.unit:
                    matched_metrics.append(bm)
                    break

        metric_score = len(matched_metrics) / max(len(bullet_metrics), len(atom_metrics))

    # Combined exact score: average of tool and metric scores
    exact_score = (tool_score + metric_score) / 2 if (bullet_tools or bullet_metrics) else 0.0

    return exact_score, matched_metrics, matched_tools


async def compute_semantic_score(
    bullet_action: str,
    bullet_detail: str | None,
    atom: AtomTable,
    session: SessionDep,
) -> float:
    """
    Compute semantic similarity using pgvector cosine similarity.

    Returns similarity score [0, 1].
    """
    # Combine action + detail for embedding
    bullet_text = bullet_action
    if bullet_detail:
        bullet_text += f" {bullet_detail}"

    # Generate embedding for the bullet
    bullet_embedding = await embed_text(bullet_text)
    embedding_str = format_embedding_for_storage(bullet_embedding)

    # Query for similar atoms using pgvector cosine similarity
    # Uses the HNSW index on atom_embeddings.embedding
    stmt = select(AtomEmbeddingTable).where(AtomEmbeddingTable.atom_id == atom.id)
    result = await session.execute(stmt)
    atom_embedding_row = result.scalars().first()

    if not atom_embedding_row:
        return 0.0

    # Use raw SQL for cosine similarity with pgvector
    # cosine_sim = 1 - cosine_distance
    # CAST both column and parameter to vector(1536) for pgvector operator
    sql = text("""
        SELECT 1 - (embedding::vector(1536) <=> CAST(:query_embedding AS vector(1536))) AS similarity
        FROM atom_embeddings
        WHERE atom_id = :atom_id
    """)
    result = await session.execute(sql, {"query_embedding": embedding_str, "atom_id": str(atom.id)})
    row = result.first()

    if row and row.similarity is not None:
        return float(row.similarity)

    return 0.0


async def verify_bullet(
    bullet_action: str,
    bullet_tools: list[str],
    bullet_metrics: list[Metric],
    bullet_detail: str | None,
    session: SessionDep,
    top_k: int = 5,
    user_id: str | None = None,
) -> list[VerifierResult]:
    """
    Verify a generated bullet against all stored atoms.

    Returns top-k matches sorted by hybrid score (descending).
    """
    # Fetch all atoms (filtered by user for multi-tenant isolation)
    stmt = select(AtomTable)
    if user_id is not None:
        stmt = stmt.where(AtomTable.user_id == user_id)
    result = await session.execute(stmt)
    atoms = result.scalars().all()

    if not atoms:
        return []

    results = []

    for atom in atoms:
        # Exact match (40% weight)
        exact_score, matched_metrics, matched_tools = await compute_exact_score(
            bullet_tools, bullet_metrics, atom
        )

        # Semantic match (60% weight)
        semantic_score = await compute_semantic_score(bullet_action, bullet_detail, atom, session)

        # Hybrid score
        hybrid_score = (EXACT_WEIGHT * exact_score) + (SEMANTIC_WEIGHT * semantic_score)

        # Only include if above threshold
        if hybrid_score >= SIMILARITY_THRESHOLD:
            # Reconstruct context
            from schemas import (
                EducationContext,
                ExperienceContext,
                ProjectContext,
            )

            ctx_data = atom.context_json
            ctx_kind = ctx_data.get("kind")
            if ctx_kind == "experience":
                context = ExperienceContext(**ctx_data)
            elif ctx_kind == "education":
                context = EducationContext(**ctx_data)
            elif ctx_kind == "project":
                context = ProjectContext(**ctx_data)
            else:
                raise ValueError(f"Unknown context kind: {ctx_kind}")

            results.append(
                VerifierResult(
                    atom_id=str(atom.id),
                    score=hybrid_score,
                    exact_score=exact_score,
                    semantic_score=semantic_score,
                    matched_metrics=matched_metrics,
                    matched_tools=matched_tools,
                    context=context,
                )
            )

    # Sort by score descending, take top_k
    results.sort(key=lambda r: r.score, reverse=True)
    return results[:top_k]


async def store_atom_embedding(
    atom_id: str,
    action: str,
    detail: str | None,
    session: SessionDep,
    user_id: str | None = None,
) -> None:
    """
    Generate and store embedding for an atom.

    Called after atom creation/update to keep embeddings in sync.
    """
    import hashlib

    from models import AtomEmbeddingTable

    # Combine action + detail for embedding
    text = action
    if detail:
        text += f" {detail}"

    # Generate embedding
    embedding = await embed_text(text)
    embedding_str = format_embedding_for_storage(embedding)

    # Content hash for invalidation
    content_hash = hashlib.sha256(text.encode()).hexdigest()[:64]

    # Upsert embedding
    stmt = select(AtomEmbeddingTable).where(AtomEmbeddingTable.atom_id == atom_id)
    result = await session.execute(stmt)
    existing = result.scalars().first()

    if existing:
        existing.embedding = embedding_str
        existing.model_version = "text-embedding-3-small"
        existing.content_hash = content_hash
        existing.user_id = user_id
        session.add(existing)
    else:
        new_embedding = AtomEmbeddingTable(
            atom_id=atom_id,
            user_id=user_id,
            embedding=embedding_str,
            model_version="text-embedding-3-small",
            content_hash=content_hash,
        )
        session.add(new_embedding)

    await session.flush()
