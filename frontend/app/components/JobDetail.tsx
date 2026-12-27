"use client";

import Link from "next/link";
import { formatSalary, formatDate, getMatchScoreColor, getMatchScoreLabel } from "@/app/lib/hooks";
import type { JobCard, MatchResponse, UserJobActionResponse } from "@/app/lib/api";
import { useJobAction } from "@/app/lib/hooks";

interface JobDetailProps {
  job: JobCard;
  match?: MatchResponse;
  userAction?: UserJobActionResponse | null;
}

export default function JobDetail({ job, match, userAction }: JobDetailProps) {
  const { mutate: jobAction, isPending } = useJobAction();
  const currentAction = userAction?.action || null;

  const handleAction = (action: "save" | "apply" | "dismiss" | "unsave") => {
    if (action === "unsave") {
      jobAction({ jobId: job.id, action: "unsave" });
    } else {
      jobAction({ jobId: job.id, action });
    }
  };

  const isSaved = currentAction === "save";
  const isApplied = currentAction === "apply";
  const isDismissed = currentAction === "dismiss";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
        <div className="flex flex-col md:flex-row md:items-start gap-4 mb-6">
          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-4 mb-3">
              <div className="flex-1 min-w-0">
                <h1 className="text-2xl font-bold text-[var(--text-primary)] mb-1">
                  {job.title}
                </h1>
                <p className="text-[var(--text-secondary)] text-lg">
                  {job.company}
                </p>
              </div>
              {match && (
                <div className="flex items-center gap-3 flex-shrink-0">
                  <div className="text-center">
                    <div className={`px-4 py-2 rounded-full text-2xl font-bold ${getMatchScoreColor(match.overall_score)}`}>
                      {Math.round(match.overall_score)}%
                    </div>
                    <p className="text-xs text-[var(--text-muted)] mt-1">
                      {getMatchScoreLabel(match.overall_score)}
                    </p>
                  </div>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-4 text-sm text-[var(--text-muted)] mb-4">
              <span className="flex items-center gap-1">
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                </svg>
                {job.location}
              </span>
              {job.is_remote && (
                <span className="px-2 py-0.5 bg-[var(--accent-teal)]/20 text-[var(--accent-teal)] rounded-full text-xs">
                  Remote
                </span>
              )}
              {job.industry && (
                <span className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded-full text-xs">
                  {job.industry}
                </span>
              )}
              <span className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded-full text-xs capitalize">
                {job.source}
              </span>
              <span className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded-full text-xs">
                Posted {formatDate(job.posted_date || job.posted_at)}
              </span>
            </div>

            {job.salary_min || job.salary_max ? (
              <div className="text-lg text-[var(--accent-gold)] font-medium mb-4">
                {formatSalary(job)}
              </div>
            ) : null}
          </div>

          <div className="flex flex-col gap-3 flex-shrink-0 md:w-64">
            <Link
              href={job.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-primary text-center py-3 text-lg"
            >
              View Job Posting
            </Link>
            <div className="flex gap-2">
              <button
                onClick={() => handleAction(isSaved ? "unsave" : "save")}
                disabled={isSaved || isPending}
                className={`btn btn-sm ${isSaved ? "btn-secondary" : "btn-ghost"} flex-1`}
              >
                <svg className="w-4 h-4 mx-auto" fill={isSaved ? "currentColor" : "none"} stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
                </svg>
                <span className="hidden sm:inline">{isSaved ? "Saved" : "Save"}</span>
              </button>
              <button
                onClick={() => handleAction("apply")}
                disabled={isApplied || isPending}
                className={`btn btn-sm ${isApplied ? "btn-secondary" : "btn-primary"} flex-1`}
              >
                <svg className="w-4 h-4 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                </svg>
                <span className="hidden sm:inline">{isApplied ? "Applied" : "Apply"}</span>
              </button>
            </div>
            <button
              onClick={() => handleAction("dismiss")}
              disabled={isDismissed || isPending}
              className={`btn btn-sm ${isDismissed ? "btn-secondary" : "btn-ghost"} w-full`}
            >
              <svg className="w-4 h-4 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
              <span className="hidden sm:inline">{isDismissed ? "Dismissed" : "Dismiss"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Match Breakdown */}
      {match && (
        <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
          <h2 className="text-xl font-semibold text-[var(--text-primary)] mb-4">
            Match Analysis
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div className="bg-[var(--bg-tertiary)] rounded-lg p-4 text-center">
              <div className="text-3xl font-bold text-[var(--accent-gold)]">
                {Math.round(match.breakdown.keyword_score)}%
              </div>
              <div className="text-sm text-[var(--text-muted)]">Keyword Match</div>
            </div>
            <div className="bg-[var(--bg-tertiary)] rounded-lg p-4 text-center">
              <div className="text-3xl font-bold text-[var(--accent-teal)]">
                {Math.round(match.breakdown.semantic_score)}%
              </div>
              <div className="text-sm text-[var(--text-muted)]">Semantic Match</div>
            </div>
            <div className="bg-[var(--bg-tertiary)] rounded-lg p-4 text-center">
              <div className="text-3xl font-bold text-[var(--accent-purple)]">
                {Math.round(match.breakdown.hard_filter_score)}%
              </div>
              <div className="text-sm text-[var(--text-muted)]">Hard Filters</div>
            </div>
          </div>

          {match.breakdown.gaps.length > 0 && (
            <div>
              <h3 className="text-lg font-medium text-[var(--text-secondary)] mb-3">
                Skill Gaps
              </h3>
              <div className="flex flex-wrap gap-2">
                {match.breakdown.gaps.map((gap) => (
                  <span key={gap} className="px-3 py-1 bg-[var(--bg-tertiary)] border border-[var(--border-primary)] rounded-full text-sm text-[var(--text-secondary)]">
                    {gap}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Description */}
      <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
        <h2 className="text-xl font-semibold text-[var(--text-primary)] mb-4">
          Job Description
        </h2>
        <div className="prose prose-invert max-w-none text-[var(--text-secondary)] whitespace-pre-wrap">
          {job.description}
        </div>
      </div>

      {/* Requirements */}
      {job.requirements.length > 0 && (
        <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
          <h2 className="text-xl font-semibold text-[var(--text-primary)] mb-4">
            Requirements
          </h2>
          <ul className="space-y-2 text-[var(--text-secondary)]">
            {job.requirements.map((req, index) => (
              <li key={index} className="flex items-start gap-2">
                <svg className="w-5 h-5 text-[var(--accent-gold)] flex-shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
                {req}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Skills */}
      {job.skills.length > 0 && (
        <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
          <h2 className="text-xl font-semibold text-[var(--text-primary)] mb-4">
            Required Skills
          </h2>
          <div className="flex flex-wrap gap-2">
            {job.skills.map((skill) => (
              <span key={skill} className="px-3 py-1 bg-[var(--bg-tertiary)] border border-[var(--border-primary)] rounded-lg text-sm text-[var(--text-secondary)]">
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Metadata */}
      <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
        <h2 className="text-xl font-semibold text-[var(--text-primary)] mb-4">
          Details
        </h2>
        <dl className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div>
            <dt className="text-[var(--text-muted)]">Source</dt>
            <dd className="text-[var(--text-primary)] capitalize">{job.source}</dd>
          </div>
          <div>
            <dt className="text-[var(--text-muted)]">Source Job ID</dt>
            <dd className="text-[var(--text-primary)] font-mono">{job.external_id}</dd>
          </div>
          <div>
            <dt className="text-[var(--text-muted)]">Posted</dt>
            <dd className="text-[var(--text-primary)]">{formatDate(job.posted_date || job.posted_at)}</dd>
          </div>
          {job.expires_at && (
            <div>
              <dt className="text-[var(--text-muted)]">Expires</dt>
              <dd className="text-[var(--text-primary)]">{formatDate(job.expires_at)}</dd>
            </div>
          )}
          <div>
            <dt className="text-[var(--text-muted)]">Created</dt>
            <dd className="text-[var(--text-primary)]">{formatDate(job.ingested_at)}</dd>
          </div>
          <div>
            <dt className="text-[var(--text-muted)]">Updated</dt>
            <dd className="text-[var(--text-primary)]">{formatDate(job.updated_at)}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
