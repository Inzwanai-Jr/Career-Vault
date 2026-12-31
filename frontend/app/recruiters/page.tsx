"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth, useRecruiters } from "@/app/lib/hooks";
import { type PublicProfileResponse } from "@/app/lib/api";

export default function RecruitersPage() {
  const { data: user, isLoading: authLoading } = useAuth();
  const { data: profiles, isLoading: loading, error } = useRecruiters(
    !authLoading && !!user && user.role === "recruiter"
  );
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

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

  if (!user) {
    return null;
  }

  if (user.role !== "recruiter") {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body empty-state">
              <h2 className="empty-state-title" style={{ color: "var(--text-primary)" }}>
                Access denied
              </h2>
              <p style={{ color: "var(--text-muted)" }}>
                The recruiter directory is only available to recruiter accounts.
              </p>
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
            <div className="card-body empty-state">
              <div className="spinner" style={{ width: "2rem", height: "2rem", margin: "0 auto" }} />
              <p className="mt-4" style={{ color: "var(--text-muted)" }}>
                Loading recruiter directory…
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body empty-state">
              <h2 className="empty-state-title" style={{ color: "var(--text-primary)" }}>
                Unable to load directory
              </h2>
              <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                {error instanceof Error ? error.message : String(error)}
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const optedIn = (profiles ?? []).filter((profile: PublicProfileResponse) => profile.visibility_opt_in);

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "72rem" }}>
        <header className="page-header mb-6">
          <div>
            <h1 className="page-title">Recruiter Directory</h1>
            <p className="page-subtitle">
              Opted-in job seeker profiles visible to recruiters. Public fields only.
            </p>
          </div>
        </header>

        <div className="card mb-6">
          <div className="card-body">
            <p style={{ color: "var(--text-muted)" }}>
              {optedIn.length} opted-in profile{optedIn.length !== 1 ? "s" : ""}
            </p>
          </div>
        </div>

        {optedIn.length === 0 ? (
          <div className="card">
            <div className="card-body empty-state">
              <h2 className="empty-state-title">No profiles available</h2>
              <p style={{ color: "var(--text-muted)" }}>
                No job seekers have opted into the recruiter directory yet.
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            {optedIn.map((profile: PublicProfileResponse) => (
              <div key={profile.id} className="card">
                <div className="card-body">
                  <div className="flex items-start gap-4">
                    <div className="flex-shrink-0">
                      <div className="w-12 h-12 rounded-full bg-[var(--bg-secondary)] flex items-center justify-center" style={{ color: "var(--text-muted)" }}>
                        <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                        </svg>
                      </div>
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold" style={{ color: "var(--text-primary)" }}>
                        {profile.full_name}
                      </h3>
                      {profile.headline && (
                        <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
                          {profile.headline}
                        </p>
                      )}
                      <div className="mt-2 flex flex-wrap gap-2 text-xs" style={{ color: "var(--text-muted)" }}>
                        {profile.location && <span>{profile.location}</span>}
                        {profile.target_role && <span>| {profile.target_role}</span>}
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2">
                        {profile.linkedin_url && (
                          <a
                            href={profile.linkedin_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="btn btn-ghost text-xs"
                          >
                            LinkedIn
                          </a>
                        )}
                        {profile.github_url && (
                          <a
                            href={profile.github_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="btn btn-ghost text-xs"
                          >
                            GitHub
                          </a>
                        )}
                        {profile.portfolio_url && (
                          <a
                            href={profile.portfolio_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="btn btn-ghost text-xs"
                          >
                            Portfolio
                          </a>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
