"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { profileApi, atomApi, jobApi, Atom } from "@/app/lib/api";
import { useAuth } from "@/app/lib/hooks";

interface Profile {
  id: string;
  full_name: string;
  headline: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  target_role: string | null;
  target_industries: string[];
  summary: string | null;
}

interface JobCard {
  id: string;
  title: string;
  company: string;
  match_score: number | null;
}

interface JobStats {
  total_jobs: number;
  jobs_today: number;
  jobs_this_week: number;
  by_source: Record<string, number>;
  by_remote_policy: Record<string, number>;
  by_experience_level: Record<string, number>;
  recent_ingestion_runs: any[];
}

export default function Dashboard() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [atoms, setAtoms] = useState<Atom[]>([]);
const [educationCount, setEducationCount] = useState(0);
  const [jobs, setJobs] = useState<JobCard[]>([]);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [loading, setLoading] = useState(true);

  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [p, a, j, s, e] = await Promise.allSettled([
          profileApi.get(),
          atomApi.list(),
          jobApi.list({ page_size: 5, sort_by: "posted_date" as const, sort_order: "desc" as const }),
          jobApi.stats(),
          profileApi.listEducation(),
        ]);

        if (!cancelled) {
          if (p.status === "fulfilled") setProfile(p.value);
          if (a.status === "fulfilled") setAtoms(a.value);
          if (j.status === "fulfilled") setJobs(j.value.jobs);
          if (s.status === "fulfilled") setStats(s.value);
          if (e.status === "fulfilled") setEducationCount(e.value.length);
        }
      } catch {
        // Ignore — dashboard degrades gracefully if backend isn't running
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const atomsByKind = atoms.reduce(
    (acc, a) => {
      const kind = a.context?.kind;
      acc[kind] = (acc[kind] || 0) + 1;
      return acc;
    },
    {} as Record<string, number>,
  );

  const experienceCount = atomsByKind.experience || 0;
  const projectCount = atomsByKind.project || 0;
  const totalAtoms = experienceCount + educationCount + projectCount;

  const completenessScore = (() => {
    if (!profile) return 0;
    let score = 0;
    if (profile.full_name) score += 25;
    if (profile.email) score += 25;
    if (profile.target_role) score += 25;
    if (profile.target_industries.length > 0) score += 25;
    return score;
  })();

  const topMatched = [...jobs]
    .filter((j) => j.match_score != null)
    .sort((a, b) => (b.match_score || 0) - (a.match_score || 0))
    .slice(0, 3);

  const matchColor = (score: number | null) => {
    if (!score) return "text-[var(--text-muted)]";
    if (score >= 80) return "text-green-600";
    if (score >= 60) return "text-yellow-600";
    if (score >= 40) return "text-orange-600";
    return "text-red-600";
  };

  const statColor = (n: number) => {
    if (n >= 5) return "text-green-600";
    if (n >= 2) return "text-yellow-600";
    return "text-red-600";
  };

  if (authLoading) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body" style={{ padding: "4rem 2rem", textAlign: "center" }}>
              <p style={{ color: "var(--text-muted)" }}>Signing in…</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body" style={{ padding: "4rem 2rem", textAlign: "center" }}>
              <p style={{ color: "var(--text-muted)" }}>Loading dashboard…</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "72rem" }}>
        {/* Header */}
        <header className="page-header mb-6">
          <div>
            <h1 className="page-title">Career Vault Dashboard</h1>
            <p className="page-subtitle">
              Your career achievements, job market, and tailored applications in one place.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <a
              href="/generate"
              className="btn btn-primary w-auto py-2.5 px-5"
            >
              Generate Resume & Cover Letter
            </a>
            <a href="/import" className="btn btn-secondary w-auto py-2.5 px-5">
              Import Achievements
            </a>
          </div>
        </header>

        {/* Profile card */}
        <div className="card mb-6">
          <div className="card-header flex items-center justify-between">
            <h2 className="text-lg font-semibold m-0" style={{ color: "var(--text-primary)" }}>
              Profile
            </h2>
            <a
              href="/profile"
              className="text-sm btn btn-ghost"
              style={{ color: "var(--text-muted)" }}
            >
              Edit profile
            </a>
          </div>
          <div className="card-body">
            {!profile ? (
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-[var(--bg-secondary)] flex items-center justify-center" style={{ color: "var(--text-muted)" }}>
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                  </svg>
                </div>
                <div>
                  <p className="font-medium" style={{ color: "var(--text-primary)" }}>No profile yet</p>
                  <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                    Create your profile so resumes and cover letters include your name, email, and target role.
                  </p>
                </div>
              </div>
            ) : (
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 rounded-full bg-[var(--accent-gold)]/20 flex items-center justify-center" style={{ color: "var(--accent-gold)" }}>
                  <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                  </svg>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-semibold" style={{ color: "var(--text-primary)" }}>{profile.full_name}</p>
                  {profile.headline && (
                    <p className="text-sm" style={{ color: "var(--text-secondary)" }}>{profile.headline}</p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-4 text-xs" style={{ color: "var(--text-muted)" }}>
                    {profile.email && <span>{profile.email}</span>}
                    {profile.location && <span>| {profile.location}</span>}
                    {profile.target_role && <span>| {profile.target_role}</span>}
                  </div>
                  <div className="mt-3 h-1.5 w-full bg-[var(--border-subtle)] rounded overflow-hidden">
                    <div
                      className="h-full bg-[var(--accent-gold)]"
                      style={{ width: `${completenessScore}%` }}
                    />
                  </div>
                  <p className="text-xs mt-1" style={{ color: "var(--text-muted)" }}>
                    Profile completeness: {completenessScore}%
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Stats grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <StatCard
            label="Career Atoms"
            value={totalAtoms}
            subtitle={`${experienceCount} experience · ${educationCount} education · ${projectCount} projects`}
            color={statColor(totalAtoms)}
          />
          <StatCard
            label="Profile Completeness"
            value={completenessScore}
            subtitle="Name · email · target role · industries"
            color={statColor(completenessScore / 25)}
          />
          <StatCard
            label="Jobs Ingested"
            value={stats?.total_jobs ?? 0}
            subtitle={`${stats?.jobs_today ?? 0} added today`}
            color={statColor(stats?.total_jobs ?? 0)}
          />
          <StatCard
            label="Job Sources"
            value={Object.keys(stats?.by_source ?? {}).length}
            subtitle={Object.entries(stats?.by_source ?? {}).map(([s, n]) => `${s}: ${n}`).join(" · ") || "—"}
            color={statColor(Object.keys(stats?.by_source ?? {}).length)}
          />
        </div>

        {/* Two-column layout: Job market + Recent jobs */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Job market trends */}
          <div className="lg:col-span-2">
            <div className="card mb-6">
              <div className="card-header">
                <h2 className="text-lg font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                  Job Market Trends
                </h2>
              </div>
              <div className="card-body">
                {!stats ? (
                  <p style={{ color: "var(--text-muted)" }}>No job data yet. Sync jobs to see market trends.</p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-lg p-4">
                      <h3 className="text-sm font-medium mb-3" style={{ color: "var(--text-primary)" }}>
                        By Source
                      </h3>
                      <ul className="space-y-2 text-sm" style={{ color: "var(--text-secondary)" }}>
                        {Object.entries(stats.by_source).map(([source, count]) => (
                          <li key={source} className="flex justify-between">
                            <span>{source}</span>
                            <span className="font-mono">{count}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-lg p-4">
                      <h3 className="text-sm font-medium mb-3" style={{ color: "var(--text-primary)" }}>
                        By Remote Policy
                      </h3>
                      <ul className="space-y-2 text-sm" style={{ color: "var(--text-secondary)" }}>
                        {Object.entries(stats.by_remote_policy ?? {}).map(([policy, count]) => (
                          <li key={policy} className="flex justify-between">
                            <span>{policy}</span>
                            <span className="font-mono">{count}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-lg p-4">
                      <h3 className="text-sm font-medium mb-3" style={{ color: "var(--text-primary)" }}>
                        By Experience Level
                      </h3>
                      <ul className="space-y-2 text-sm" style={{ color: "var(--text-secondary)" }}>
                        {Object.entries(stats.by_experience_level ?? {}).map(([level, count]) => (
                          <li key={level} className="flex justify-between">
                            <span>{level}</span>
                            <span className="font-mono">{count}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Recent jobs */}
            <div className="card">
              <div className="card-header flex items-center justify-between">
                <h2 className="text-lg font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                  Recent Jobs
                </h2>
                <a href="/jobs" className="text-sm btn btn-ghost" style={{ color: "var(--text-muted)" }}>
                  View all
                </a>
              </div>
              <div className="card-body">
                {jobs.length === 0 ? (
                  <p style={{ color: "var(--text-muted)" }}>No jobs yet. Sync jobs to see listings.</p>
                ) : (
                  <div className="space-y-2">
                    {jobs.map((job) => (
                      <div
                        key={job.id}
                        className="flex items-start gap-2 p-2 rounded-lg bg-[var(--bg-secondary)] border border-[var(--border-primary)]"
                      >
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-1 mb-0.5">
                            <span className="text-[10px] font-medium" style={{ color: "var(--accent-gold)" }}>
                              {job.company}
                            </span>
                            {job.match_score != null && (
                              <span className={`text-[10px] font-semibold px-1.5 py-0 rounded ${matchColor(job.match_score)}`}>
                                {Math.round(job.match_score)}% match
                              </span>
                            )}
                          </div>
                          <h3 className="text-sm font-semibold mb-0.5" style={{ color: "var(--text-primary)" }}>{job.title}</h3>
                          <p className="text-[10px]" style={{ color: "var(--text-muted)" }}>
                            <a href="/jobs" className="underline underline-offset-2">View job details →</a>
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Quick actions sidebar */}
          <div className="lg:col-span-1">
            <div className="card">
              <div className="card-header">
                <h2 className="text-lg font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                  Quick Actions
                </h2>
              </div>
              <div className="card-body space-y-3">
                <a
                  href="/generate"
                  className="btn btn-primary w-full py-3"
                >
                  Generate Resume & Cover Letter
                </a>
                <a
                  href="/import"
                  className="btn btn-secondary w-full py-3"
                >
                  Import Achievements
                </a>
                <a
                  href="/atoms"
                  className="btn btn-secondary w-full py-3"
                >
                  View Career Atoms
                </a>
                <a
                  href="/jobs"
                  className="btn btn-secondary w-full py-3"
                >
                  Browse Jobs
                </a>
                <a
                  href="/profile"
                  className="btn btn-secondary w-full py-3"
                >
                  Edit Profile
                </a>
              </div>
            </div>

            {/* Empty state hint */}
            {!profile && (
              <div className="mt-6 card">
                <div className="card-body p-4 text-center" style={{ color: "var(--text-muted)" }}>
                  <p className="mb-2">Start by creating your profile</p>
                  <p className="text-sm mb-4">Your profile fills in your name and details on every resume and cover letter.</p>
                  <a href="/profile" className="btn btn-primary w-full py-2.5">
                    Create Profile
                  </a>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

interface StatCardProps {
  label: string;
  value: number | string;
  subtitle: string;
  color: string;
}

function StatCard({ label, value, subtitle, color }: StatCardProps) {
  return (
    <div className="card">
      <div className="card-body">
        <p className="text-xs font-medium mb-1" style={{ color: "var(--text-muted)", textTransform: "uppercase" }}>
          {label}
        </p>
        <p className="text-2xl font-bold mb-1" style={{ color: color, fontVariantNumeric: "tabular-nums" }}>
          {value}
        </p>
        <p className="text-xs" style={{ color: "var(--text-secondary)" }}>{subtitle}</p>
      </div>
    </div>
  );
}
