"use client";

import { useEffect, useState } from "react";

import { profileApi } from "@/app/lib/api";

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

interface Atom {
  id: string;
  context: {
    kind: string;
    [key: string]: unknown;
  };
  action: string;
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

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [p, a, j, s, e] = await Promise.allSettled([
          profileApi.get(),
          atomApi.list(),
          jobApi.list({ limit: 5, sort_by: "posted_date" as const, sort_order: "desc" as const }),
          jobApi.stats(),
          profileApi.listEducation(),
        ]);

        if (!cancelled) {
          if (p.status === "fulfilled") setProfile(p.value);
          if (a.status === "fulfilled") setAtoms(a.value);
          if (j.status === "fulfilled") setJobs(j.value);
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

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <div className="flex min-h-0 flex-col items-center justify-center px-5 pb-[39px] pt-[61px] text-center">
          <p className="flex h-[29px] items-center gap-[7px] rounded-full border border-lavender-edge bg-lavender px-3 text-[11px] font-bold tracking-[1.3px] text-forest">
            <svg className="size-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
            </svg>
            YOUR AI CAREER WORKSPACE
          </p>
          <h1 className="mt-[22px] text-[40px] font-bold leading-[1.09] tracking-[-2.4px] md:text-[68px] md:leading-[74px] md:tracking-[-4.4px]">
            <span className="block">Make your next career move.</span>
            <span className="block text-forest">Sign up when you're ready.</span>
          </h1>
          <p className="mt-[27px] max-w-[560px] text-lg leading-7 text-slate">
            Turn your experience into stronger résumé bullets, find skills that{" "}
            <br className="hidden md:block" />
            match a role, and get ready for interviews with AI.
          </p>
          <div className="mt-[22px] flex flex-wrap items-center justify-center gap-2.5">
            <a
              href="/profile"
              className="inline-flex h-[43px] items-center gap-2.5 rounded-[9px] bg-vault px-[18px] text-sm font-semibold text-ink transition hover:brightness-105"
            >
              Get Started
              <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
            </a>
            <a href="#how-it-works" className="text-[11px] font-bold tracking-[1.3px] text-slate hover:text-forest">
              How it works
            </a>
          </div>
          <p className="mt-[22px] flex items-center gap-[7px] text-xs font-medium leading-4 text-slate">
            <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <rect x="2" y="6" width="20" height="14" rx="2" />
              <path d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
            </svg>
            No account needed. Sign up only if you want to save your work.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-line">
        <nav
          className="mx-auto w-[min(1200px,100%-40px)] grid h-[76px] grid-cols-[1fr_auto] items-center md:grid-cols-[1fr_auto_1fr]"
        >
          <a to="/" className="flex items-center gap-2">
            <span className="grid size-[34px] place-items-center rounded-lg bg-vault text-ink">
              <svg className="size-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4a2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
                <path d="m3.3 7 8.7 5 8.7-5M12 22V12" />
              </svg>
            </span>
            <span className="text-xl font-bold tracking-[-0.6px]">Career Vault</span>
          </a>
          <div className="hidden gap-[30px] text-sm font-medium text-slate md:flex">
            <a href="#how-it-works" className="hover:text-forest">How it works</a>
            <a href="#ai-tools" className="hover:text-forest">AI tools</a>
            <a href="/profile" className="hover:text-forest">Profile</a>
          </div>
          <div className="flex items-center justify-end gap-[22px] text-sm font-semibold">
            <a href="/profile" className="hover:text-forest">
              Already have an account? Log in
            </a>
            <a
              href="/profile"
              className="inline-flex h-[43px] items-center gap-2.5 rounded-[9px] border border-line bg-paper text-sm font-semibold text-ink transition hover:bg-mist"
            >
              Sign up
              <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
            </a>
          </div>
        </nav>
      </header>

      <section className="flex flex-col items-center px-5 pb-[39px] pt-[61px] text-center">
        <p className="flex h-[29px] items-center gap-[7px] rounded-full border border-lavender-edge bg-lavender px-3 text-[11px] font-bold tracking-[1.3px] text-forest">
          <svg className="size-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 3vml m0 9l-6 2 6 2m12-9v-3a6 6 0 00-6-6H6a6 6 0 00-6 6v3m0 0H5.01M12 7a5 5 0 100-10 5 5 0 000 10z" />
          </svg>
          YOUR AI CAREER WORKSPACE
        </p>
        <h1 className="mt-[22px] text-[40px] font-bold leading-[1.09] tracking-[-2.4px] md:text-[68px] md:leading-[74px] md:tracking-[-4.4px]">
          <span className="block">Make your next career move.</span>
          <span className="block text-forest">Sign up when you're ready.</span>
        </h1>
        <p className="mt-[27px] max-w-[560px] text-lg leading-7 text-slate">
          Turn your experience into stronger résumé bullets, find skills that{" "}
          <br className="hidden md:block" />
          match a role, and get ready for interviews with AI.
        </p>
        <div className="mt-[22px] flex flex-wrap items-center justify-center gap-2.5">
          <a
            href="/profile"
            className="inline-flex h-[43px] items-center gap-2.5 rounded-[9px] bg-vault px-[18px] text-sm font-semibold text-ink transition hover:brightness-105"
          >
            Get Started
            <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7" />
            </svg>
          </a>
          <a href="#how-it-works" className="text-[11px] font-bold tracking-[1.3px] text-slate hover:text-forest">
            How it works
          </a>
        </div>
        <p className="mt-[22px] flex items-center gap-[7px] text-xs font-medium leading-4 text-slate">
          <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <rect x="2" y="6" width="20" height="14" rx="2" />
            <path d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
          </svg>
          No account needed. Sign up only if you want to save your work.
        </p>
      </section>

      <section
        className="mx-auto w-[min(1200px,100%-40px)] rounded-3xl border border-stage-edge bg-stage px-3 pb-[22px] pt-[22px] md:px-[52px]"
      >
        <div className="flex flex-wrap justify-between gap-2 text-[10px] font-bold leading-[14px] tracking-[1.65px] text-plum">
          <span>01 / INSIDE CAREER VAULT</span>
          <span className="tracking-[1.55px]">GUEST WORKSPACE · SAMPLE RUN</span>
        </div>
        <div className="mt-3.5">
          <div className="rounded-xl border border-line bg-step px-6 py-5">
            <p className="text-[13px] font-bold leading-[18px] tracking-[1.2px] text-forest">01</p>
            <h3 className="mt-[11px] text-xl font-bold leading-[27px] tracking-[-0.4px]">
              Start as a guest
            </h3>
            <p className="mt-[11px] text-sm leading-[22px] text-slate">
              Use sample experience or add a few lines about your own work.
            </p>
          </div>
        </div>
      </section>

      <section className="pt-[61px]">
        <div className="mx-auto w-[min(1200px,100%-40px)]">
          <p className="text-forest mb-6">THE TOOLKIT</p>
          <h2 className="mt-2 text-[30px] font-bold leading-[1.23] tracking-[-1.4px] md:text-[39px] md:leading-[48px] md:tracking-[-1.8px]">
            A head start for every application.
          </h2>
          <div className="mt-[29px] grid gap-4 md:grid-cols-3">
            <article
              className="flex min-h-[210px] flex-col items-start rounded-xl border border-line bg-paper px-6 pb-[22px] pt-[22px]"
            >
              <span className="grid size-[39px] place-items-center rounded-[9px] bg-vault text-ink">
                <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 3c.8 5.2 3.8 8.2 9 9-5.2.8-8.2 3.8-9 9-.8-5.2-3.8-8.2-9-9 5.2-.8 8.2-3.8 9-9Z" />
                </svg>
              </span>
              <h3 className="mt-3.5 text-[21px] font-bold leading-[29px] tracking-[-0.4px]">
                Résumé assistant
              </h3>
              <p className="mb-3.5 mt-1.5 text-sm leading-[22px] text-slate">
                Turn rough notes into clear, specific résumé bullets that still sound like you.
              </p>
              <a
                href="/workspace?tool=resume"
                className="mt-auto flex items-center gap-1.5 text-[13px] font-semibold leading-[18px] text-forest hover:underline"
              >
                Strengthen a bullet
                <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M5 12h14M12 5l7 7-7 7" />
                </svg>
              </a>
            </article>

            <article
              className="flex min-h-[210px] flex-col items-start rounded-xl border border-line bg-paper px-6 pb-[22px] pt-[22px]"
            >
              <span className="grid size-[39px] place-items-center rounded-[9px] bg-target text-ink">
                <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="10" />
                  <circle cx="12" cy="12" r="6" />
                  <circle cx="12" cy="12" r="2" />
                </svg>
              </span>
              <h3 className="mt-3.5 text-[21px] font-bold leading-[29px] tracking-[-0.4px]">
                Role match
              </h3>
              <p className="mb-3.5 mt-1.5 text-sm leading-[22px] text-slate">
                Compare your experience with a job description to see what fits and where you have gaps.
              </p>
              <a
                href="/workspace?tool=match"
                className="mt-auto flex items-center gap-1.5 text-[13px] font-semibold leading-[18px] text-forest hover:underline"
              >
                Compare a role
                <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 3vml m0 9l-6 2 6 2m12-9v-3a6 6 0 00-6-6H6a6 6 0 00-6 6v3m0 0H5.01M12 7a5 5 0 100-10 5 5 0 000 10z" />
                </svg>
              </a>
            </article>

            <article
              className="flex min-h-[210px] flex-col items-start rounded-xl border border-line bg-paper px-6 pb-[22px] pt-[22px]"
            >
              <span className="grid size-[39px] place-items-center rounded-[9px] bg-brief text-ink">
                <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="2" y="7" width="20" height="13" rx="2" />
                  <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M2 12h20" />
                </svg>
              </span>
              <h3 className="mt-3.5 text-[21px] font-bold leading-[29px] tracking-[-0.4px]">
                Interview prep
              </h3>
              <p className="mb-3.5 mt-1.5 text-sm leading-[22px] text-slate">
                Practice questions tailored to the role and identify examples you can draw on.
              </p>
              <a
                href="/workspace?tool=interview"
                className="mt-auto flex items-center gap-1.5 text-[13px] font-semibold leading-[18px] text-forest hover:underline"
              >
                Practice a question
                <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M5 12h14M12 5l7 7-7 7" />
                </svg>
              </a>
            </article>
          </div>
        </div>
      </section>

      <section className="pb-[47px]">
        <div className="mx-auto w-[min(1200px,100%-40px)] flex min-h-[172px] flex-col items-start justify-between gap-6 rounded-[17px] bg-night px-6 py-[39px] md:flex-row md:items-center md:px-[43px]">
          <div>
            <p className="text-[10px] font-bold leading-[14px] tracking-[1.65px] text-lilac">
              04 / YOUR NEXT MOVE
            </p>
            <h2 className="mt-2 text-[28px] font-bold leading-[1.23] tracking-[-1.3px] text-paper md:text-[34px] md:leading-[42px]">
              Bring one bullet. Leave with a better one.
            </h2>
            <p className="mt-2 text-sm leading-[22px] text-night-copy">
              Start in guest mode. Make an account only if you want to save what you've made.
            </p>
          </div>
          <a
            href="/workspace"
            className="flex h-[43px] shrink-0 items-center gap-[11px] rounded-[9px] bg-lilac px-[17px] text-sm font-bold text-night transition hover:brightness-105"
          >
            Start as a guest
            <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7" />
            </svg>
          </a>
        </div>
      </section>

      <section id="how-it-works" className="bg-paper pb-[63px] pt-[60px]">
        <div className="mx-auto w-[min(1200px,100%-40px)]">
          <p className="text-forest mb-6">HOW IT WORKS</p>
          <h2 className="mt-2 text-[30px] font-bold leading-[1.23] tracking-[-1.4px] md:text-[39px] md:leading-[48px] md:tracking-[-1.8px]">
            Try it first. Save it later.
          </h2>
          <ol className="mt-[29px] grid gap-4 md:grid-cols-3">
            <li
              className="min-h-[153px] rounded-xl border border-line bg-step px-6 py-5"
            >
              <p className="text-[13px] font-bold leading-[18px] tracking-[1.2px] text-forest">01</p>
              <h3 className="mt-[11px] text-xl font-bold leading-[27px] tracking-[-0.4px]">
                Start as a guest
              </h3>
              <p className="mt-[11px] text-sm leading-[22px] text-slate">
                Use sample experience or add a few lines about your own work.
              </p>
            </li>
            <li
              className="min-h-[153px] rounded-xl border border-line bg-step px-6 py-5"
            >
              <p className="text-[13px] font-bold leading-[18px] tracking-[1.2px] text-forest">02</p>
              <h3 className="mt-[11px] text-xl font-bold leading-[27px] tracking-[-0.4px]">
                See what AI suggests
              </h3>
              <p className="mt-[11px] text-sm leading-[22px] text-slate">
                Try a résumé rewrite, check a role fit, or practice answering an interview question.
              </p>
            </li>
            <li
              className="min-h-[153px] rounded-xl border border-line bg-step px-6 py-5"
            >
              <p className="text-[13px] font-bold leading-[18px] tracking-[1.2px] text-forest">03</p>
              <h3 className="mt-[11px] text-xl font-bold leading-[27px] tracking-[-0.4px]">
                Save what's useful
              </h3>
              <p className="mt-[11px] text-sm leading-[22px] text-slate">
                Want to come back to your work? Create an account to keep it in your vault.
              </p>
            </li>
          </ol>
        </div>
      </section>

      <section id="ai-tools" className="pb-[59px]">
        <div className="mx-auto w-[min(1200px,100%-40px)]">
          <p className="text-forest mb-6">THE TOOLKIT</p>
          <h2 className="mt-2 text-[30px] font-bold leading-[1.23] tracking-[-1.4px] md:text-[39px] md:leading-[48px] md:tracking-[-1.8px]">
            A head start for every application.
          </h2>
          <div className="mt-[29px] grid gap-4 md:grid-cols-3">
            <article
              className="flex min-h-[210px] flex-col items-start rounded-xl border border-line bg-paper px-6 pb-[22px] pt-[22px]"
            >
              <span className="grid size-[39px] place-items-center rounded-[9px] bg-lavender text-forest">
                <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 3c.8 5.2 3.8 8.2 9 9-5.2.8-8.2 3.8-9 9-.8-5.2-3.8-8.2-9-9 5.2-.8 8.2-3.8 9-9Z" />
                </svg>
              </span>
              <h3 className="mt-3.5 text-[21px] font-bold leading-[29px] tracking-[-0.4px]">
                Résumé assistant
              </h3>
              <p className="mb-3.5 mt-1.5 text-sm leading-[22px] text-slate">
                Turn rough notes into clear, specific résumé bullets that still sound like you.
              </p>
              <a
                href="/workspace?tool=resume"
                className="mt-auto flex items-center gap-1.5 text-[13px] font-semibold leading-[18px] text-forest hover:underline"
              >
                Strengthen a bullet
              </a>
            </article>

            <article
              className="flex min-h-[210px] flex-col items-start rounded-xl border border-line bg-paper px-6 pb-[22px] pt-[22px]"
            >
              <span className="grid size-[39px] place-items-center rounded-[9px] bg-target text-ink">
                <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="10" />
                  <circle cx="12" cy="12" r="6" />
                  <circle cx="12" cy="12" r="2" />
                </svg>
              </span>
              <h3 className="mt-3.5 text-[21px] font-bold leading-[29px] tracking-[-0.4px]">
                Role match
              </h3>
              <p className="mb-3.5 mt-1.5 text-sm leading-[22px] text-slate">
                Compare your experience with a job description to see what fits and where you have gaps.
              </p>
              <a
                href="/workspace?tool=match"
                className="mt-auto flex items-center gap-1.5 text-[13px] font-semibold leading-[18px] text-forest hover:underline"
              >
                Compare a role
              </a>
            </article>

            <article
              className="flex min-h-[210px] flex-col items-start rounded-xl border border-line bg-paper px-6 pb-[22px] pt-[22px]"
            >
              <span className="grid size-[39px] place-items-center rounded-[9px] bg-brief text-ink">
                <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="2" y="7" width="20" height="13" rx="2" />
                  <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M2 12h20" />
                </svg>
              </span>
              <h3 className="mt-3.5 text-[21px] font-bold leading-[29px] tracking-[-0.4px]">
                Interview prep
              </h3>
              <p className="mb-3.5 mt-1.5 text-sm leading-[22px] text-slate">
                Practice questions tailored to the role and identify examples you can draw on.
              </p>
              <a
                href="/workspace?tool=interview"
                className="mt-auto flex items-center gap-1.5 text-[13px] font-semibold leading-[18px] text-forest hover:underline"
              >
                Practice a question
              </a>
            </article>
          </div>
        </div>
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto w-[min(1200px,100%-40px)] flex min-h-[80px] flex-col items-center justify-between gap-3 py-4 md:grid md:grid-cols-[1fr_auto_1fr]">
          <p className="flex items-center gap-2 justify-self-start text-base font-bold">
            <svg className="size-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
              <path d="m3.3 7 8.7 5 8.7-5M12 22V12" />
            </svg>
            Career Vault
          </p>
          <p className="text-[13px] text-slate">Your AI workspace for the job search.</p>
          <div className="flex gap-[21px] justify-self-end text-[13px] font-semibold text-slate">
            <a href="#how-it-works">How it works</a>
            <a href="#ai-tools">AI tools</a>
            <a href="/profile">Log in</a>
          </div>
        </div>
      </footer>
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
