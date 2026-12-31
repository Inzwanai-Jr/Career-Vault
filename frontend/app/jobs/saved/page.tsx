"use client";

import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import JobCard from "@/app/components/JobCard";
import { useJobs, useJobActions, useJobAction, useAuth } from "@/app/lib/hooks";
import type { UserJobActionEnum } from "@/app/lib/api";

export default function SavedJobsPage() {
  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  const { data: jobsData, isLoading, error } = useJobs();
  const jobs = jobsData?.jobs;
  const { data: userActions } = useJobActions("save");
  const jobActionMutation = useJobAction();

  // Filter to only saved jobs
  const savedJobIds = new Set(userActions?.filter((a) => a.action === "save").map((a) => a.job_id) || []);
  const savedJobs = jobs?.filter((job) => savedJobIds.has(job.id)) || [];

  const handleJobAction = (jobId: string, action: UserJobActionEnum) => {
    jobActionMutation.mutate({ jobId, action });
  };

  if (authLoading) {
    return (
      <div className="container mx-auto px-4 py-8">
        <p>Signing in…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-6 text-center">
          <h2 className="text-xl font-semibold text-red-500 mb-2">Error loading jobs</h2>
          <p className="text-[var(--text-secondary)]">{error.message}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-[var(--text-primary)] mb-2">Saved Jobs</h1>
        <p className="text-[var(--text-secondary)]">Jobs you&apos;ve saved for later</p>
      </div>

      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-semibold text-[var(--text-primary)]">
          {savedJobs.length} saved job{savedJobs.length !== 1 ? "s" : ""}
        </h2>
      </div>

      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6 animate-pulse">
              <div className="h-6 bg-[var(--bg-tertiary)] rounded w-1/3 mb-4" />
              <div className="h-4 bg-[var(--bg-tertiary)] rounded w-1/4 mb-2" />
              <div className="h-4 bg-[var(--bg-tertiary)] rounded w-1/2 mb-4" />
              <div className="h-4 bg-[var(--bg-tertiary)] rounded w-3/4 mb-2" />
              <div className="h-4 bg-[var(--bg-tertiary)] rounded w-1/2" />
            </div>
          ))}
        </div>
      ) : savedJobs.length > 0 ? (
        <div className="space-y-4">
          {savedJobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              userAction="save"
              onAction={handleJobAction}
            />
          ))}
        </div>
      ) : (
        <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-12 text-center">
          <svg className="w-16 h-16 mx-auto text-[var(--text-muted)] mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
          </svg>
          <h3 className="text-xl font-semibold text-[var(--text-primary)] mb-2">No saved jobs</h3>
          <p className="text-[var(--text-secondary)] mb-6">
            Save jobs from the job board to see them here
          </p>
          <Link href="/jobs" className="btn btn-primary">
            Browse Jobs
          </Link>
        </div>
      )}
    </div>
  );
}
