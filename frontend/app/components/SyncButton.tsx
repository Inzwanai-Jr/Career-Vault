"use client";

import { useState } from "react";
import { useJobSync } from "@/app/lib/hooks";
import type { JobSource } from "@/app/lib/api";

export default function SyncButton() {
  const [isOpen, setIsOpen] = useState(false);
  const [queries, setQueries] = useState("software engineer,product manager");
  const [sources, setSources] = useState<JobSource[]>(["jsearch", "remoteok"]);
  const [limit, setLimit] = useState(50);
  const { mutate: sync, isPending, data: lastRun } = useJobSync();

  const handleSync = () => {
    const queryList = queries.split(",").map((q) => q.trim()).filter(Boolean);
    sync({ queries: queryList, sources, limit_per_source: limit });
    setIsOpen(false);
  };

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        disabled={isPending}
        className="btn btn-secondary"
      >
        <svg className="w-4 h-4 mr-2 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        {isPending ? "Syncing..." : "Sync Jobs"}
      </button>

      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/50" onClick={() => setIsOpen(false)} />
          <div className="relative bg-[var(--bg-secondary)] border border-[var(--border-primary)] rounded-xl p-6 w-full max-w-md mx-4 z-50">
            <h3 className="text-lg font-semibold text-[var(--text-primary)] mb-4">Sync Jobs</h3>

            <div className="space-y-4 mb-6">
              <div>
                <label className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
                  Search Queries (comma separated)
                </label>
                <input
                  type="text"
                  value={queries}
                  onChange={(e) => setQueries(e.target.value)}
                  className="input w-full"
                  placeholder="software engineer, product manager, data scientist"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
                  Sources
                </label>
                <div className="flex gap-4">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={sources.includes("jsearch")}
                      onChange={(e) =>
                        setSources(e.target.checked
                          ? [...sources, "jsearch"]
                          : sources.filter((s) => s !== "jsearch"))
                      }
                      className="checkbox"
                    />
                    <span className="text-sm text-[var(--text-secondary)]">JSearch</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={sources.includes("remoteok")}
                      onChange={(e) =>
                        setSources(e.target.checked
                          ? [...sources, "remoteok"]
                          : sources.filter((s) => s !== "remoteok"))
                      }
                      className="checkbox"
                    />
                    <span className="text-sm text-[var(--text-secondary)]">RemoteOK</span>
                  </label>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-[var(--text-secondary)] mb-1">
                  Limit per source: {limit}
                </label>
                <input
                  type="range"
                  min="10"
                  max="100"
                  step="10"
                  value={limit}
                  onChange={(e) => setLimit(parseInt(e.target.value))}
                  className="w-full"
                />
              </div>
            </div>

            {lastRun && (
              <div className="bg-[var(--bg-tertiary)] rounded-lg p-4 mb-4">
                <p className="text-sm text-[var(--text-secondary)] mb-1">
                  Last run: {new Date(lastRun.started_at).toLocaleString()}
                </p>
                <p className="text-sm text-[var(--text-secondary)]">
                  Fetched: {lastRun.jobs_fetched} | New: {lastRun.jobs_new} | Updated: {lastRun.jobs_updated}
                  {lastRun.jobs_failed > 0 && ` | Failed: ${lastRun.jobs_failed}`}
                </p>
                {lastRun.error_message && (
                  <p className="text-sm text-red-500 mt-1">Error: {lastRun.error_message}</p>
                )}
              </div>
            )}

            <div className="flex gap-3">
              <button
                onClick={handleSync}
                disabled={isPending}
                className="btn btn-primary flex-1"
              >
                {isPending ? "Syncing..." : "Start Sync"}
              </button>
              <button
                onClick={() => setIsOpen(false)}
                className="btn btn-ghost flex-1"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
