"""Job ingestion service - fetches jobs from APIs and stores in database."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from models import IngestionRun, JobCard, JobSource
from services.job_sources import (
    RawJob,
    fetch_all_jobs,
    raw_job_to_job_card,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class JobIngestionService:
    """Service for ingesting jobs from external APIs."""

    def __init__(self, session_factory):
        self.session_factory = session_factory
        self.scheduler = AsyncIOScheduler()
        self._running = False

    def start(self):
        """Start the scheduled ingestion job."""
        if self._running:
            return

        # Schedule: every 6 hours (0, 6, 12, 18)
        self.scheduler.add_job(
            self.run_ingestion,
            CronTrigger(hour="0,6,12,18", minute=0),
            id="job_ingestion",
            replace_existing=True,
            max_instances=1,
        )
        self.scheduler.start()
        self._running = True
        logger.info("Job ingestion scheduler started (every 6 hours)")

    def stop(self):
        """Stop the scheduled ingestion job."""
        if not self._running:
            return
        self.scheduler.shutdown(wait=False)
        self._running = False
        logger.info("Job ingestion scheduler stopped")

    async def run_ingestion(
        self,
        queries: list[str] | None = None,
        sources: list[JobSource] | None = None,
        limit_per_source: int = 50,
        user_id: UUID | None = None,
    ) -> IngestionRun:
        """Run a single ingestion cycle."""
        if queries is None:
            # Default queries based on common tech roles
            queries = [
                "software engineer",
                "python developer",
                "frontend developer",
                "backend developer",
                "full stack developer",
                "devops engineer",
                "data engineer",
                "machine learning engineer",
            ]

        if sources is None:
            sources = [JobSource.JSEARCH, JobSource.REMOTEOK]

        run = IngestionRun(
            source="multi",
            user_id=user_id,
            started_at=datetime.now(UTC).replace(tzinfo=None),
            jobs_fetched=0,
            jobs_inserted=0,
            jobs_updated=0,
            errors_json=None,
        )

        errors = []

        try:
            async with self.session_factory() as session:
                session.add(run)
                await session.commit()
                await session.refresh(run)

                # Fetch jobs from all sources
                raw_jobs = await fetch_all_jobs(queries, sources, limit_per_source)
                run.jobs_fetched = len(raw_jobs)

                # Process each job
                for raw_job in raw_jobs:
                    try:
                        inserted, updated = await self._upsert_job(session, raw_job)
                        run.jobs_inserted += inserted
                        run.jobs_updated += updated
                    except Exception as e:
                        error_info = {
                            "job_id": raw_job.external_id,
                            "source": raw_job.source.value,
                            "error": str(e),
                        }
                        errors.append(error_info)
                        logger.warning(f"Failed to upsert job {raw_job.external_id}: {e}")

                run.finished_at = datetime.now(UTC).replace(tzinfo=None)
                if errors:
                    run.errors_json = {"errors": errors}
                await session.commit()

        except Exception as e:
            logger.error(f"Ingestion run failed: {e}")
            run.finished_at = datetime.now(UTC).replace(tzinfo=None)
            run.errors_json = {"errors": [{"error": str(e)}], "fatal": True}
            try:
                async with self.session_factory() as session:
                    session.add(run)
                    await session.commit()
            except Exception:
                pass
            raise

        logger.info(
            f"Ingestion run {run.id} completed: "
            f"fetched={run.jobs_fetched}, inserted={run.jobs_inserted}, "
            f"updated={run.jobs_updated}, errors={len(errors)}"
        )
        return run

    async def _upsert_job(self, session: AsyncSession, raw_job: RawJob) -> tuple[int, int]:
        """Upsert a job by source + external_id. Returns (inserted, updated)."""
        # Check if job exists
        stmt = select(JobCard).where(
            JobCard.source == raw_job.source.value,
            JobCard.external_id == raw_job.external_id,
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        job_card = raw_job_to_job_card(raw_job)

        # Compute content hash for change detection
        content = json.dumps(
            {
                "title": job_card.title,
                "company": job_card.company,
                "description": job_card.description,
                "requirements": job_card.requirements,
                "salary_min": job_card.salary_min,
                "salary_max": job_card.salary_max,
            },
            sort_keys=True,
        )
        job_card.content_hash = hashlib.sha256(content.encode()).hexdigest()[:64]

        if existing:
            # Check if content changed
            if existing.content_hash != job_card.content_hash:
                # Update fields
                for field in [
                    "title",
                    "company",
                    "location",
                    "is_remote",
                    "employment_type",
                    "experience_level",
                    "industry",
                    "company_slug",
                    "tags",
                    "salary_min",
                    "salary_max",
                    "salary_currency",
                    "salary_period",
                    "description",
                    "description_text",
                    "requirements",
                    "responsibilities",
                    "benefits",
                    "skills",
                    "posted_date",
                    "expires_date",
                    "company_logo_url",
                    "company_website",
                    "raw_json",
                    "content_hash",
                    "updated_at",
                ]:
                    setattr(existing, field, getattr(job_card, field))
                existing.updated_at = datetime.now(UTC).replace(tzinfo=None)
                return 0, 1
            return 0, 0
        else:
            session.add(job_card)
            return 1, 0


async def run_manual_ingestion(
    session_factory,
    queries: list[str] | None = None,
    sources: list[JobSource] | None = None,
    limit_per_source: int = 50,
    user_id: UUID | None = None,
) -> IngestionRun:
    """Run a manual ingestion (for API trigger)."""
    service = JobIngestionService(session_factory)
    return await service.run_ingestion(queries, sources, limit_per_source, user_id)


async def get_ingestion_stats(session_factory, user_id: UUID | None = None) -> dict[str, Any]:
    """Get ingestion statistics."""
    async with session_factory() as session:
        # Latest run
        stmt = select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(1)
        if user_id is not None:
            stmt = stmt.where(IngestionRun.user_id == user_id)
        result = await session.execute(stmt)
        latest = result.scalar_one_or_none()

        # Total jobs by source
        stmt = (
            select(JobCard.source, func.count(JobCard.id))
            .where(JobCard.is_active)
            .group_by(JobCard.source)
        )
        if user_id is not None:
            stmt = stmt.where(JobCard.user_id == user_id)
        result = await session.execute(stmt)
        by_source = {row[0]: row[1] for row in result.all()}

        # Total jobs by remote policy
        stmt = (
            select(JobCard.is_remote, func.count(JobCard.id))
            .where(JobCard.is_active)
            .group_by(JobCard.is_remote)
        )
        if user_id is not None:
            stmt = stmt.where(JobCard.user_id == user_id)
        result = await session.execute(stmt)
        by_remote = {str(row[0]): row[1] for row in result.all()}

        # Total jobs by experience level
        stmt = (
            select(JobCard.experience_level, func.count(JobCard.id))
            .where(JobCard.is_active)
            .group_by(JobCard.experience_level)
        )
        if user_id is not None:
            stmt = stmt.where(JobCard.user_id == user_id)
        result = await session.execute(stmt)
        by_experience = {row[0] or "unknown": row[1] for row in result.all()}

        # Total active jobs
        stmt = select(func.count(JobCard.id)).where(JobCard.is_active)
        if user_id is not None:
            stmt = stmt.where(JobCard.user_id == user_id)
        result = await session.execute(stmt)
        total_active = result.scalar_one()

        return {
            "total_jobs": total_active,
            "active_jobs": total_active,
            "by_source": by_source,
            "by_remote_policy": by_remote,
            "by_experience_level": by_experience,
            "latest_ingestion": {
                "id": str(latest.id) if latest else None,
                "source": latest.source if latest else None,
                "started_at": (
                    latest.started_at.isoformat() if latest and latest.started_at else None
                ),
                "finished_at": (
                    latest.finished_at.isoformat() if latest and latest.finished_at else None
                ),
                "jobs_fetched": latest.jobs_fetched if latest else 0,
                "jobs_inserted": latest.jobs_inserted if latest else 0,
                "jobs_updated": latest.jobs_updated if latest else 0,
                "errors_json": latest.errors_json if latest else None,
            }
            if latest
            else None,
        }
