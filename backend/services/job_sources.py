"""Job source API clients for JSearch and RemoteOK."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx
from models import JobCard, JobSource
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


@dataclass
class RawJob:
    """Normalized raw job data from any source."""

    source: JobSource
    external_id: str
    source_url: str
    raw_json: dict[str, Any]

    # Core fields
    title: str
    company: str
    location: str | None
    is_remote: bool
    employment_type: str | None
    experience_level: str | None
    industry: str | None
    company_slug: str | None
    tags: list[str]

    # Compensation
    salary_min: int | None
    salary_max: int | None
    salary_currency: str
    salary_period: str

    # Description & requirements
    description: str | None
    description_text: str | None
    requirements: list[str]
    responsibilities: list[str]
    benefits: list[str]
    skills: list[str]

    # Metadata
    posted_date: date | None
    expires_date: date | None
    company_logo_url: str | None
    company_website: str | None


class BaseJobClient:
    """Base class for job API clients with rate limiting and retry logic."""

    def __init__(
        self,
        base_url: str,
        headers: dict[str, str] | None = None,
        rate_limit_per_minute: int = 60,
    ):
        self.base_url = base_url
        self.headers = headers or {}
        self.rate_limit_per_minute = rate_limit_per_minute
        self._last_request_time = 0.0
        self._min_interval = 60.0 / rate_limit_per_minute

    async def _rate_limit(self) -> None:
        """Enforce minimum interval between requests."""
        now = time.monotonic()
        elapsed = now - self._last_request_time
        if elapsed < self._min_interval:
            await asyncio.sleep(self._min_interval - elapsed)
        self._last_request_time = time.monotonic()

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Make HTTP request with retries and rate limiting."""
        await self._rate_limit()
        url = f"{self.base_url}{path}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(
                method, url, headers=self.headers, params=params, json=json_body
            )
            response.raise_for_status()
            return response.json()

    async def fetch_jobs(self, query: str, limit: int = 50, **kwargs: Any) -> list[RawJob]:
        """Fetch jobs from the API. Must be implemented by subclasses."""
        raise NotImplementedError


class JSearchClient(BaseJobClient):
    """Client for JSearch API (RapidAPI)."""

    def __init__(self):
        api_key = os.getenv("JSEARCH_API_KEY")
        if not api_key:
            raise ValueError("JSEARCH_API_KEY environment variable not set")
        rapidapi_host = os.getenv("RAPIDAPI_HOST", "jsearch.p.rapidapi.com")

        super().__init__(
            base_url=f"https://{rapidapi_host}",
            headers={
                "X-RapidAPI-Key": api_key,
                "X-RapidAPI-Host": rapidapi_host,
            },
            rate_limit_per_minute=20,  # Conservative for free tier
        )

    async def fetch_jobs(
        self,
        query: str,
        limit: int = 50,
        page: int = 1,
        num_pages: int = 1,
        date_posted: str | None = None,
        remote_jobs_only: bool = False,
        employment_types: list[str] | None = None,
        job_requirements: list[str] | None = None,
        radius: int | None = None,
        country: str | None = None,
    ) -> list[RawJob]:
        """Fetch jobs from JSearch API."""
        params = {
            "query": query,
            "page": page,
            "num_pages": num_pages,
        }

        if date_posted:
            params["date_posted"] = date_posted
        if remote_jobs_only:
            params["remote_jobs_only"] = "true"
        if employment_types:
            params["employment_types"] = ",".join(employment_types)
        if job_requirements:
            params["job_requirements"] = ",".join(job_requirements)
        if radius:
            params["radius"] = str(radius)
        if country:
            params["country"] = country

        data = await self._request("GET", "/search", params=params)
        jobs = data.get("data", [])

        raw_jobs = []
        for job in jobs[:limit]:
            raw_job = self._normalize_job(job)
            raw_jobs.append(raw_job)

        return raw_jobs

    async def fetch_job_details(self, job_id: str) -> RawJob | None:
        """Fetch detailed job information including salary estimates."""
        data = await self._request("GET", "/job-details", params={"job_id": job_id})
        job = data.get("data")
        if not job:
            return None
        return self._normalize_job(job)

    def _normalize_job(self, job: dict[str, Any]) -> RawJob:
        """Normalize JSearch job to RawJob."""
        # Extract highlights
        highlights = job.get("job_highlights", {}) or {}
        requirements = highlights.get("Qualifications", []) or []
        responsibilities = highlights.get("Responsibilities", []) or []
        benefits = highlights.get("Benefits", []) or []

        # Tags from various sources
        tags = []
        if job.get("job_onet_soc"):
            tags.append(job["job_onet_soc"])

        # Determine remote policy
        is_remote = job.get("job_is_remote", False)
        location = job.get("job_city")
        if job.get("job_country"):
            country = job["job_country"]
            if location:
                location = f"{location}, {country}"
            else:
                location = country

        return RawJob(
            source=JobSource.JSEARCH,
            external_id=str(job.get("job_id", "")),
            source_url=job.get("job_apply_link", ""),
            raw_json=job,
            title=job.get("job_title", ""),
            company=job.get("employer_name", ""),
            location=location,
            is_remote=is_remote,
            employment_type=None,  # JSearch doesn't provide this directly
            experience_level=None,
            industry=None,
            company_slug=None,
            tags=tags,
            salary_min=job.get("job_min_salary"),
            salary_max=job.get("job_max_salary"),
            salary_currency=job.get("job_salary_currency", "USD"),
            salary_period=job.get("job_salary_period", "yearly"),
            description=job.get("job_description"),
            description_text=None,  # Will extract from HTML if needed
            requirements=requirements,
            responsibilities=responsibilities,
            benefits=benefits,
            skills=[],  # Could extract from description
            posted_date=self._parse_timestamp(job.get("job_posted_at_timestamp")),
            expires_date=None,
            company_logo_url=job.get("job_company_logo"),
            company_website=job.get("employer_website"),
        )

    def _parse_timestamp(self, ts: int | None) -> date | None:
        """Parse Unix timestamp to date object."""
        if ts is None:
            return None
        from datetime import UTC, datetime

        return datetime.fromtimestamp(ts, UTC).date()


class RemoteOKClient(BaseJobClient):
    """Client for RemoteOK API via API.sh wrapper."""

    def __init__(self):
        api_key = os.getenv("APISH_KEY")
        if not api_key:
            raise ValueError("APISH_KEY environment variable not set")

        super().__init__(
            base_url="https://api.api.sh/remoteok/v1",
            headers={
                "x-api-key": api_key,
            },
            rate_limit_per_minute=100,  # API.sh has no rate limits
        )

    async def fetch_jobs(
        self,
        tag: str | None = None,
        keyword: str | None = None,
        location: str | None = None,
        limit: int = 50,
    ) -> list[RawJob]:
        """Fetch jobs from RemoteOK API."""
        params = {}
        if tag:
            params["tag"] = tag
        if keyword:
            params["keyword"] = keyword
        if location:
            params["location"] = location

        data = await self._request("GET", "/jobs", params=params)
        jobs = data.get("jobs", []) if isinstance(data, dict) else data

        raw_jobs = []
        for job in jobs[:limit]:
            raw_job = self._normalize_job(job)
            raw_jobs.append(raw_job)

        return raw_jobs

    async def fetch_job_details(self, job_id: str) -> RawJob | None:
        """Fetch detailed job information."""
        data = await self._request("GET", "/job", params={"id": job_id})
        job = data.get("job") if isinstance(data, dict) else data
        if not job:
            return None
        return self._normalize_job(job)

    def _normalize_job(self, job: dict[str, Any]) -> RawJob:
        """Normalize RemoteOK job to RawJob."""
        # RemoteOK tags are already normalized
        tags = job.get("tags", []) or []

        # Determine remote policy - RemoteOK is all remote
        is_remote = True
        location = job.get("location", "Remote")

        # Salary
        salary_min = job.get("salary_min")
        salary_max = job.get("salary_max")
        salary_currency = job.get("salary_currency", "USD")
        salary_period = job.get("salary_period", "yearly")

        # Experience level from tags
        experience_level = None
        for tag in tags:
            tag_lower = tag.lower()
            if tag_lower in ("entry", "junior"):
                experience_level = "entry"
                break
            elif tag_lower in ("mid", "intermediate"):
                experience_level = "mid"
                break
            elif tag_lower in ("senior", "lead", "principal", "staff"):
                experience_level = "senior"
                break
            elif tag_lower in ("executive", "c-level", "vp", "director"):
                experience_level = "executive"
                break

        # Industry from tags
        industry = None
        industry_keywords = [
            "fintech",
            "healthcare",
            "edtech",
            "ecommerce",
            "saas",
            "ai",
            "ml",
            "crypto",
            "blockchain",
            "gaming",
            "media",
            "marketing",
        ]
        for tag in tags:
            if tag.lower() in industry_keywords:
                industry = tag
                break

        return RawJob(
            source=JobSource.REMOTEOK,
            external_id=str(job.get("id", "")),
            source_url=job.get("url", ""),
            raw_json=job,
            title=job.get("title", ""),
            company=job.get("company", ""),
            location=location,
            is_remote=is_remote,
            employment_type=job.get("employment_type"),
            experience_level=experience_level,
            industry=industry,
            company_slug=job.get("company"),  # RemoteOK uses company name as slug
            tags=tags,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=salary_currency,
            salary_period=salary_period,
            description=job.get("description_html") or job.get("description"),
            description_text=job.get("description"),
            requirements=[],
            responsibilities=[],
            benefits=[],
            skills=tags,  # RemoteOK tags are essentially skills
            posted_date=self._parse_epoch(job.get("epoch")),
            expires_date=job.get("valid_through"),
            company_logo_url=job.get("company_logo"),
            company_website=job.get("company_website"),
        )

    def _parse_epoch(self, epoch: int | None) -> date | None:
        """Parse epoch timestamp to date object."""
        if epoch is None:
            return None
        from datetime import UTC, datetime

        return datetime.fromtimestamp(epoch, UTC).date()


async def fetch_all_jobs(
    queries: list[str],
    sources: list[JobSource] | None = None,
    limit_per_source: int = 50,
) -> list[RawJob]:
    """Fetch jobs from multiple sources for multiple queries."""
    if sources is None:
        sources = [JobSource.JSEARCH, JobSource.REMOTEOK]

    all_jobs = []

    if JobSource.JSEARCH in sources:
        try:
            client = JSearchClient()
            for query in queries:
                jobs = await client.fetch_jobs(query, limit=limit_per_source)
                all_jobs.extend(jobs)
        except Exception as e:
            logger.warning(f"JSearch fetch failed: {e}")

    if JobSource.REMOTEOK in sources:
        try:
            client = RemoteOKClient()
            # For RemoteOK, use keyword search for all queries (not tag)
            # since most queries aren't valid RemoteOK tags
            for query in queries:
                jobs = await client.fetch_jobs(
                    keyword=query,
                    limit=limit_per_source,
                )
                all_jobs.extend(jobs)
        except Exception as e:
            logger.warning(f"RemoteOK fetch failed: {e}")

    return all_jobs


def raw_job_to_job_card(raw_job: RawJob) -> JobCard:
    """Convert RawJob to JobCard model for database insertion."""
    return JobCard(
        source=raw_job.source.value,
        external_id=raw_job.external_id,
        source_url=raw_job.source_url,
        raw_json=raw_job.raw_json,
        title=raw_job.title,
        company=raw_job.company,
        location=raw_job.location,
        is_remote=raw_job.is_remote,
        employment_type=raw_job.employment_type,
        experience_level=raw_job.experience_level,
        industry=raw_job.industry,
        company_slug=raw_job.company_slug,
        tags=raw_job.tags,
        salary_min=raw_job.salary_min,
        salary_max=raw_job.salary_max,
        salary_currency=raw_job.salary_currency,
        salary_period=raw_job.salary_period,
        description=raw_job.description,
        description_text=raw_job.description_text,
        requirements=raw_job.requirements,
        responsibilities=raw_job.responsibilities,
        benefits=raw_job.benefits,
        skills=raw_job.skills,
        posted_date=raw_job.posted_date,
        expires_date=raw_job.expires_date,
        company_logo_url=raw_job.company_logo_url,
        company_website=raw_job.company_website,
    )
