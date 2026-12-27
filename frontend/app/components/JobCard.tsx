"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { formatSalary, formatDate, getMatchScoreColor, getMatchScoreLabel } from "@/app/lib/hooks";
import type { JobCard } from "@/app/lib/api";

interface JobCardProps {
  job: JobCard;
  matchScore?: number;
  onAction?: (jobId: string, action: "save" | "apply" | "dismiss" | "unsave") => void;
  userAction?: "save" | "apply" | "dismiss" | "unsave" | null;
}

export default function JobCardComponent({
  job,
  matchScore,
  onAction,
  userAction,
}: JobCardProps) {
  const router = useRouter();
  const isSaved = userAction === "save";
  const isApplied = userAction === "apply";
  const isDismissed = userAction === "dismiss";

  const handleAction = (action: "save" | "apply" | "dismiss" | "unsave") => {
    if (action === "apply") {
      // Store job description in sessionStorage to avoid URL length limits
      const jobDescription = `${job.title} at ${job.company}\n\nLocation: ${job.location}\n\n${job.description}\n\nRequirements:\n${job.requirements.join("\n")}\n\nResponsibilities:\n${job.responsibilities.join("\n")}`;
      sessionStorage.setItem("pendingJobDescription", jobDescription);
      router.push("/generate");
    } else if (onAction) {
      onAction(job.id, action);
    }
  };

  return (
    <article className="job-card bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6 hover:border-[var(--accent-gold)] transition-colors">
      <div className="flex flex-col md:flex-row md:items-start gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-4 mb-3">
            <div className="flex items-start gap-3 min-w-0">
              {job.company_logo_url ? (
                <img
                  src={job.company_logo_url}
                  alt={`${job.company} logo`}
                  className="w-10 h-10 rounded-lg object-cover bg-[var(--bg-tertiary)] flex-shrink-0"
                  loading="lazy"
                  onError={(e) => {
                    e.currentTarget.style.display = 'none';
                  }}
                />
              ) : null}
              <div className="flex-1 min-w-0">
                <Link href={`/jobs/${job.id}`} className="hover:text-[var(--accent-gold)] transition-colors">
                  <h3 className="text-lg font-semibold text-[var(--text-primary)] truncate">
                    {job.title}
                  </h3>
                </Link>
              {matchScore !== undefined ? (
                <div className="flex items-center gap-2 flex-shrink-0">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${getMatchScoreColor(matchScore)}`}>
                    {Math.round(matchScore)}%
                  </span>
                  <span className="text-xs text-[var(--text-muted)] hidden sm:inline">
                    {getMatchScoreLabel(matchScore)}
                  </span>
                </div>
              ) : null}
            </div>
          </div>
          </div>

          <p className="text-[var(--text-secondary)] text-sm mb-2 truncate">
            {job.company}
          </p>

          <div className="flex flex-wrap items-center gap-3 text-sm text-[var(--text-muted)] mb-4">
            <span className="flex items-center gap-1">
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
              {job.location}
            </span>
            {job.is_remote ? (
              <span className="px-2 py-0.5 bg-[var(--accent-teal)]/20 text-[var(--accent-teal)] rounded-full text-xs">
                Remote
              </span>
            ) : null}
            {job.industry ? (
              <span className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded-full text-xs">
                {job.industry}
              </span>
            ) : null}
            <span className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded-full text-xs capitalize">
              {job.source}
            </span>
          </div>

          {(job.salary_min || job.salary_max) ? (
            <div className="text-sm text-[var(--accent-gold)] font-medium mb-4">
              {formatSalary(job)}
            </div>
          ) : null}

          {(job.skills.length > 0 || job.tags.length > 0) ? (
            <div className="flex flex-wrap gap-2 mb-4">
              {job.skills.slice(0, 5).map((skill) => (
                <span key={skill} className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded text-xs text-[var(--text-secondary)]">
                  {skill}
                </span>
              ))}
              {job.skills.length > 5 ? (
                <span className="px-2 py-0.5 bg-[var(--bg-tertiary)] rounded text-xs text-[var(--text-muted)]">
                  +{job.skills.length - 5} more
                </span>
              ) : null}
            </div>
          ) : null}

          <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
            <span>Posted {formatDate(job.posted_at || job.posted_date)}</span>
            <span className="font-mono">{job.external_id}</span>
          </div>
        </div>

        <div className="flex flex-col gap-2 flex-shrink-0">
          <Link
            href={job.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary text-center py-2"
          >
            View Job
          </Link>
          <div className="flex gap-2">
            <button
              onClick={() => handleAction(isSaved ? "unsave" : "save")}
              disabled={isSaved}
              className={`btn btn-sm ${isSaved ? "btn-secondary" : "btn-ghost"}`}
              title={isSaved ? "Saved" : "Save"}
            >
              <svg className="w-4 h-4" fill={isSaved ? "currentColor" : "none"} stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
              </svg>
              <span className="hidden sm:inline">Save</span>
            </button>
            <button
              onClick={() => handleAction("apply")}
              disabled={isApplied}
              className={`btn btn-sm ${isApplied ? "btn-secondary" : "btn-primary"}`}
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
              </svg>
              <span className="hidden sm:inline">Apply</span>
            </button>
            <button
              onClick={() => handleAction("dismiss")}
              disabled={isDismissed}
              className={`btn btn-sm ${isDismissed ? "btn-secondary" : "btn-ghost"}`}
              title={isDismissed ? "Dismissed" : "Dismiss"}
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
              <span className="hidden sm:inline">Dismiss</span>
            </button>
          </div>
        </div>
      </div>
    </article>
  );
}
