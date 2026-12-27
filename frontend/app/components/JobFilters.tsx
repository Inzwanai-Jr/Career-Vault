"use client";

import { useState, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import type { JobSource } from "@/app/lib/api";

interface JobFiltersProps {
  onSearch: (params: {
    search?: string;
    source?: JobSource;
    location?: string;
    is_remote?: boolean;
    industry?: string;
    min_salary?: number;
  }) => void;
}

export default function JobFilters({ onSearch }: JobFiltersProps) {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [source, setSource] = useState<JobSource | "">(
    (searchParams.get("source") as JobSource) || ""
  );
  const [location, setLocation] = useState(searchParams.get("location") || "");
  const [isRemote, setIsRemote] = useState(searchParams.get("is_remote") === "true");
  const [industry, setIndustry] = useState(searchParams.get("industry") || "");
  const [minSalary, setMinSalary] = useState(searchParams.get("min_salary") || "");

  // Sync with URL on mount
  useEffect(() => {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (source) params.set("source", source);
    if (location) params.set("location", location);
    if (isRemote) params.set("is_remote", "true");
    if (industry) params.set("industry", industry);
    if (minSalary) params.set("min_salary", minSalary);
    router.push(`/jobs?${params.toString()}`, { scroll: false });
  }, [search, source, location, isRemote, industry, minSalary, router]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSearch({
      search: search || undefined,
      source: source || undefined,
      location: location || undefined,
      is_remote: isRemote || undefined,
      industry: industry || undefined,
      min_salary: minSalary ? parseInt(minSalary) : undefined,
    });
  };

  const handleClear = () => {
    setSearch("");
    setSource("");
    setLocation("");
    setIsRemote(false);
    setIndustry("");
    setMinSalary("");
    router.push("/jobs", { scroll: false });
  };

  return (
    <form onSubmit={handleSubmit} className="bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6">
      <div className="flex flex-col sm:flex-row gap-4 mb-4">
        <div className="flex-1">
          <label htmlFor="search" className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
            Keywords
          </label>
          <input
            id="search"
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Job title, company, skills..."
            className="input w-full"
          />
        </div>

        <div className="sm:w-48">
          <label htmlFor="source" className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
            Source
          </label>
          <select
            id="source"
            value={source}
            onChange={(e) => setSource(e.target.value as JobSource)}
            className="input w-full"
          >
            <option value="">All sources</option>
            <option value="jsearch">JSearch</option>
            <option value="remoteok">RemoteOK</option>
          </select>
        </div>
      </div>

      <div className="flex flex-col sm:flex-row gap-4 mb-4">
        <div className="flex-1">
          <label htmlFor="location" className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
            Location
          </label>
          <input
            id="location"
            type="text"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="City, state, country..."
            className="input w-full"
          />
        </div>

        <div className="sm:w-48">
          <label htmlFor="industry" className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
            Industry
          </label>
          <input
            id="industry"
            type="text"
            value={industry}
            onChange={(e) => setIndustry(e.target.value)}
            placeholder="Tech, Finance..."
            className="input w-full"
          />
        </div>
      </div>

      <div className="flex flex-col sm:flex-row gap-4 mb-4">
        <div className="flex items-center gap-3">
          <input
            id="is_remote"
            type="checkbox"
            checked={isRemote}
            onChange={(e) => setIsRemote(e.target.checked)}
            className="checkbox"
          />
          <label htmlFor="is_remote" className="text-sm text-[var(--text-secondary)] cursor-pointer">
            Remote only
          </label>
        </div>

        <div className="sm:w-48">
          <label htmlFor="min_salary" className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
            Min Salary (USD/yr)
          </label>
          <input
            id="min_salary"
            type="number"
            value={minSalary}
            onChange={(e) => setMinSalary(e.target.value)}
            placeholder="e.g. 80000"
            className="input w-full"
            min="0"
            step="1000"
          />
        </div>
      </div>

      <div className="flex gap-3 pt-4 border-t border-[var(--border-primary)]">
        <button type="submit" className="btn btn-primary">
          <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          Search
        </button>
        <button type="button" onClick={handleClear} className="btn btn-ghost">
          <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
          Clear
        </button>
      </div>
    </form>
  );
}
