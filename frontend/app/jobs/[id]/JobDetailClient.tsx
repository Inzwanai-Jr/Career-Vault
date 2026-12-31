"use client";

import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useJob, useJobMatch, useJobActions, useAuth } from "@/app/lib/hooks";
import JobDetail from "@/app/components/JobDetail";

interface JobDetailClientProps {
  id: string;
}

export default function JobDetailClient({ id }: JobDetailClientProps) {
  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  const { data: job, isLoading: jobLoading, error: jobError } = useJob(id);
  const { data: match } = useJobMatch(id);
  const { data: userActions } = useJobActions();

  // Find the user action for this job
  const userAction = userActions?.find((a) => a.job_id === id) || null;

  if (authLoading) {
    return (
      <div className="container mx-auto px-4 py-8">
        <p>Signing in…</p>
      </div>
    );
  }

  if (jobLoading) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="space-y-6">
          <div className="animate-pulse">
            <div className="h-8 bg-[var(--bg-tertiary)] rounded w-1/3 mb-4" />
            <div className="h-4 bg-[var(--bg-tertiary)] rounded w-1/4" />
          </div>
          {[1, 2, 3].map((i) => (
            <div key={i} className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6 animate-pulse">
              <div className="h-4 bg-[var(--bg-tertiary)] rounded w-3/4 mb-2" />
              <div className="h-4 bg-[var(--bg-tertiary)] rounded w-1/2" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (jobError || !job) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-6 text-center">
          <h2 className="text-xl font-semibold text-red-500 mb-2">Job not found</h2>
          <p className="text-[var(--text-secondary)] mb-4">
            {jobError?.message || "The job you&apos;re looking for doesn&apos;t exist."}
          </p>
          <Link href="/jobs" className="btn btn-primary">
            Back to Job Board
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-6">
        <Link href="/jobs" className="btn btn-ghost text-sm">
          <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          Back to Job Board
        </Link>
      </div>

      <JobDetail job={job} match={match || undefined} userAction={userAction || undefined} />
    </div>
  );
}
