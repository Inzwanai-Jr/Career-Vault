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

  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.8) return "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300";
    if (confidence >= 0.6) return "bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-300";
    return "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300";
  };

  const formatConfidence = (confidence: number) => {
    return `${Math.round(confidence * 100)}%`;
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-8 px-4">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <header className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">
            Bullet Generator
          </h1>
          <p className="text-gray-600 dark:text-gray-300">
            Paste a job description and AI will generate tailored resume bullets citing your career atoms.
          </p>
        </header>

        {/* Input Form */}
        <section className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6 mb-8">
          <form onSubmit={handleGenerate} className="space-y-6">
            <div>
              <label htmlFor="job-description" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-2">
                Job Description
              </label>
              <textarea
                id="job-description"
                value={jobDescription}
                onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setJobDescription(e.target.value)}
                placeholder="Paste the full job description here... (requirements, responsibilities, technologies, etc.)"
                rows={10}
                className="w-full px-4 py-3 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-y"
                required
              />
              <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                Include requirements, tech stack, responsibilities, and desired outcomes for best results.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="max-bullets" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                  Max Bullets ({maxBullets})
                </label>
                <input
                  id="max-bullets"
                  type="range"
                  min="1"
                  max="10"
                  value={maxBullets}
                  onChange={(e) => setMaxBullets(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none cursor-pointer accent-blue-600"
                />
              </div>
              <div>
                <label htmlFor="top-k-atoms" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                  Atoms to Retrieve ({topKAtoms})
                </label>
                <input
                  id="top-k-atoms"
                  type="range"
                  min="1"
                  max="30"
                  value={topKAtoms}
                  onChange={(e) => setTopKAtoms(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none cursor-pointer accent-blue-600"
                />
              </div>
            </div>

            {error && (
              <div className="p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-300 text-sm">
                <strong>Error:</strong> {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading || !jobDescription.trim()}
              className="w-full py-3 px-6 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {loading ? "Generating..." : "Generate Bullets"}
            </button>
          </form>
        </section>

        {/* Results */}
        {response && (
          <>
            {/* Summary */}
            <section className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6 mb-6">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                  Job Description Summary
                </h2>
                <span className="text-sm text-gray-500 dark:text-gray-400">
                  {response.retrieved_atom_count} relevant atoms found
                </span>
              </div>
              <p className="text-gray-700 dark:text-gray-300 whitespace-pre-wrap">{response.job_description_summary}</p>
            </section>

            {/* Bullets */}
            <section className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
                <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                  Generated Bullets ({response.bullets.length})
                </h2>
                <button
                  onClick={copyAll}
                  className="px-3 py-1.5 text-sm font-medium text-gray-700 dark:text-gray-200 bg-gray-100 dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                >
                  Copy All
                </button>
              </div>

              <div className="divide-y divide-gray-200 dark:divide-gray-700">
                {response.bullets.map((bullet, index) => (
                  <article key={index} className="p-4 hover:bg-gray-50 dark:hover:bg-gray-700/50">
                    <div className="flex items-start gap-3">
                      <div className="flex-1 min-w-0">
                        <p className="text-gray-900 dark:text-white leading-relaxed mb-2">{bullet.bullet}</p>
                        <div className="flex flex-wrap items-center gap-2 text-sm">
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full ${getConfidenceColor(bullet.confidence)}`}>
                            Confidence: {formatConfidence(bullet.confidence)}
                          </span>
                          {bullet.atom_ids.length > 0 && (
                            <span className="px-2 py-0.5 bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 rounded">
                              Cites {bullet.atom_ids.length} atom{bullet.atom_ids.length !== 1 ? "s" : ""}
                            </span>
                          )}
                        </div>
                      </div>
                      <button
                        onClick={() => handleCopy(bullet.bullet, index)}
                        disabled={loading}
                        className="p-2 text-gray-500 hover:text-blue-600 dark:hover:text-blue-400 transition-colors disabled:opacity-50"
                        title={copiedIndex === index ? "Copied!" : "Copy bullet"}
                      >
                        {copiedIndex === index ? (
                          <svg className="w-5 h-5 text-green-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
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
                  <div className="p-12 text-center text-gray-500 dark:text-gray-400">
                    <p className="text-lg font-medium mb-2">No bullets generated</p>
                    <p>Try adjusting the job description or adding more atoms to your vault.</p>
                  </div>
                )}
              </div>
            </section>
          </>
        )}

        {/* Help Section */}
        <section className="mt-8 text-center text-sm text-gray-500 dark:text-gray-400">
          <p className="mb-2">How it works:</p>
          <div className="max-w-xl mx-auto text-left space-y-1">
            <p>1. Paste a job description with requirements and tech stack</p>
            <p>2. AI searches your career atoms for relevant achievements</p>
            <p>3. Generates tailored bullets citing specific atoms (verifiable claims)</p>
            <p>4. Review confidence scores and copy to your resume</p>
          </div>
        </section>
      </div>
    </div>
  );
}