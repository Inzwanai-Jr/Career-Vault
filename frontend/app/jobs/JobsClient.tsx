"use client";

import { useMemo, useEffect } from "react";
import { useRouter } from "next/navigation";
import JobCard from "@/app/components/JobCard";
import SyncButton from "@/app/components/SyncButton";
import { useJobs, useJobActions, useJobAction, useAuth } from "@/app/lib/hooks";
import type { UserJobActionEnum } from "@/app/lib/api";

export default function JobsClient() {
  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  const jobParams = useMemo(() => ({
    limit: 50,
    sort_by: "posted_date" as const,
    sort_order: "desc" as const
  }), []);

  const { data: jobsData, isLoading, error } = useJobs(jobParams);
  const jobs = jobsData?.jobs;
  const { data: userActions } = useJobActions();
  const jobActionMutation = useJobAction();

  const userActionMap = new Map<string, UserJobActionEnum | null>();
  userActions?.forEach((action) => {
    userActionMap.set(action.job_id, action.action as UserJobActionEnum);
  });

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
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-[var(--text-primary)] mb-2">Job Board</h1>
          <p className="text-[var(--text-secondary)]">Discover and track job opportunities</p>
        </div>
        <SyncButton />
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
      ) : jobs && jobs.length > 0 ? (
        <div className="space-y-4">
          {jobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              matchScore={job.match_score ?? undefined}
              userAction={userActionMap.get(job.id) || null}
              onAction={handleJobAction}
            />
          ))}
        </div>
      ) : (
        <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-12 text-center">
          <svg className="w-16 h-16 mx-auto text-[var(--text-muted)] mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <h3 className="text-xl font-semibold text-[var(--text-primary)] mb-2">No jobs found</h3>
          <p className="text-[var(--text-secondary)] mb-6">
            Click &quot;Sync Jobs&quot; to fetch new listings
          </p>
          <SyncButton />
        </div>
      )}
    </div>
  );
}
