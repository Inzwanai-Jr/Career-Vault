"use client";
import { Suspense } from "react";
import GenerateClient from "./GenerateClient";

export default function GeneratePage() {
  return (
    <Suspense fallback={<div className="page-container"><div className="page-wrapper" style={{ maxWidth: "56rem" }}><div className="card"><div className="card-body"><p style={{ color: "var(--text-muted)" }}>Loading...</p></div></div></div></div>}>
      <GenerateClient />
    </Suspense>
"use client";

import { useState, type FormEvent, type ChangeEvent } from "react";

interface GeneratedBullet {
  bullet: string;
  atom_ids: string[];
  confidence: number;
}

interface GenerateResponse {
  bullets: GeneratedBullet[];
  job_description_summary: string;
  retrieved_atom_count: number;
}

export default function GeneratePage() {
  const [jobDescription, setJobDescription] = useState("");
  const [maxBullets, setMaxBullets] = useState(5);
  const [topKAtoms, setTopKAtoms] = useState(10);
  const [response, setResponse] = useState<GenerateResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (!jobDescription.trim()) {
      setError("Please enter a job description");
      return;
    }

    setLoading(true);
    setError(null);
    setResponse(null);
    setCopiedIndex(null);

    try {
      const res = await fetch("/api/v1/generate/bullets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_description: jobDescription.trim(),
          max_bullets: maxBullets,
          top_k_atoms: topKAtoms,
        }),
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data: GenerateResponse = await res.json();
      setResponse(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = async (bullet: string, index: number) => {
    try {
      await navigator.clipboard.writeText(bullet);
      setCopiedIndex(index);
      setTimeout(() => setCopiedIndex(null), 2000);
    } catch {
      // Clipboard API might not be available
    }
  };

  const copyAll = async () => {
    if (!response) return;
    const allBullets = response.bullets.map((b) => `• ${b.bullet}`).join("\n\n");
    try {
      await navigator.clipboard.writeText(allBullets);
      alert("All bullets copied to clipboard!");
    } catch {
      // Clipboard API might not be available
    }
  };

  const getConfidenceClass = (confidence: number) => {
    if (confidence >= 0.8) return "badge-green";
    if (confidence >= 0.6) return "badge-yellow";
    return "badge-red";
  };

  const formatConfidence = (confidence: number) => {
    return `${Math.round(confidence * 100)}%`;
  };

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
        {/* Header */}
        <header className="page-header mb-5">
          <h1 className="page-title">Bullet Generator</h1>
          <p className="page-subtitle">
            Paste a job description and AI will generate tailored resume bullets citing your career achievements.
          </p>
        </header>

        {/* Input Form */}
        <div className="card mb-5">
          <div className="card-body">
            <form onSubmit={handleGenerate} className="space-y-5">
              <div>
                <label htmlFor="job-description" className="label label-required">Job Description</label>
                <textarea
                  id="job-description"
                  value={jobDescription}
                  onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setJobDescription(e.target.value)}
                  placeholder="Paste the full job description here... (requirements, responsibilities, technologies, etc.)"
                  rows={10}
                  className="input textarea"
                  required
                />
                <p className="help-text">
                  Include requirements, tech stack, responsibilities, and desired outcomes for best results.
                </p>
              </div>

              <div className="grid-2">
                <div>
                  <label htmlFor="max-bullets" className="label">
                    Max Bullets ({maxBullets})
                  </label>
                  <input
                    id="max-bullets"
                    type="range"
                    min="1"
                    max="10"
                    value={maxBullets}
                    onChange={(e) => setMaxBullets(Number(e.target.value))}
                    className="w-full h-2 rounded-lg appearance-none cursor-pointer"
                    style={{
                      backgroundColor: "var(--border-subtle)",
                      accentColor: "var(--accent-gold)",
                    }}
                  />
                </div>
                <div>
                  <label htmlFor="top-k-atoms" className="label">
                    Achievements to Retrieve ({topKAtoms})
                  </label>
                  <input
                    id="top-k-atoms"
                    type="range"
                    min="1"
                    max="30"
                    value={topKAtoms}
                    onChange={(e) => setTopKAtoms(Number(e.target.value))}
                    className="w-full h-2 rounded-lg appearance-none cursor-pointer"
                    style={{
                      backgroundColor: "var(--border-subtle)",
                      accentColor: "var(--accent-gold)",
                    }}
                  />
                </div>
              </div>

              {error && (
                <div className="alert alert-error">
                  <strong>Error:</strong> {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading || !jobDescription.trim()}
                className="btn btn-primary w-full py-3"
              >
                {loading ? "Generating..." : "Generate Bullets"}
              </button>
            </form>
          </div>
        </div>

        {/* Results */}
        {response && (
          <>
            {/* Summary */}
            <div className="card mb-5">
              <div className="card-body">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-xl font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                    Job Description Summary
                  </h2>
                  <span className="text-sm" style={{ color: "var(--text-muted)" }}>
                    {response.retrieved_atom_count} relevant achievements found
                  </span>
                </div>
                <p className="whitespace-pre-wrap m-0" style={{ color: "var(--text-secondary)", lineHeight: 1.7 }}>
                  {response.job_description_summary}
                </p>
              </div>
            </div>

            {/* Bullets */}
            <div className="card">
              <div className="card-header flex items-center justify-between">
                <h2 className="text-xl font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                  Generated Bullets ({response.bullets.length})
                </h2>
                <button
                  onClick={copyAll}
                  className="btn btn-secondary text-sm"
                >
                  Copy All
                </button>
              </div>

              <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
                {response.bullets.map((bullet, index) => (
                  <article key={index} className="card-body" style={{ border: "none" }}>
                    <div className="flex items-start gap-3">
                      <div className="flex-1 min-w-0">
                        <p className="mb-2 leading-relaxed" style={{ color: "var(--text-primary)" }}>{bullet.bullet}</p>
                        <div className="flex flex-wrap items-center gap-2 text-sm">
                          <span className={`badge ${getConfidenceClass(bullet.confidence)}`}>
                            Confidence: {formatConfidence(bullet.confidence)}
                          </span>
                          {bullet.atom_ids.length > 0 && (
                            <span className="badge badge-blue">
                              Cites {bullet.atom_ids.length} achievement{bullet.atom_ids.length !== 1 ? "s" : ""}
                            </span>
                          )}
                        </div>
                      </div>
                      <button
                        onClick={() => handleCopy(bullet.bullet, index)}
                        disabled={loading}
                        className="btn btn-ghost p-2"
                        title={copiedIndex === index ? "Copied!" : "Copy bullet"}
                        style={{ color: copiedIndex === index ? "var(--accent-green)" : "var(--text-muted)" }}
                      >
                        {copiedIndex === index ? (
                          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                          </svg>
                        ) : (
                          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
                          </svg>
                        )}
                      </button>
                    </div>
                  </article>
                ))}

                {response.bullets.length === 0 && (
                  <div className="card-body empty-state">
                    <p className="empty-state-title">No bullets generated</p>
                    <p>Try adjusting the job description or adding more achievements to your vault.</p>
                  </div>
                )}
              </div>
            </div>

            {/* Help Section */}
            <section className="mt-5 text-center text-sm" style={{ color: "var(--text-muted)" }}>
              <p className="mb-2">How it works:</p>
              <div className="max-w-xl mx-auto text-left space-y-1">
                <p>1. Paste a job description with requirements and tech stack</p>
                <p>2. AI searches your career achievements for relevant achievements</p>
                <p>3. Generates tailored bullets citing specific achievements (verifiable claims)</p>
                <p>4. Review confidence scores and copy to your resume</p>
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
