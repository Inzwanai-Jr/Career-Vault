"use client";

import { useState, type FormEvent, type ChangeEvent } from "react";

interface MetricInput {
  value: string;
  unit: string;
  description: string;
}

interface VerifyRequest {
  action: string;
  tools: string[];
  metrics: MetricInput[];
  detail: string;
}

interface MatchedMetric {
  value: number;
  unit: string;
  description: string;
}

interface VerifiedAtom {
  atom_id: string;
  score: number;
  exact_score: number;
  semantic_score: number;
  matched_metrics: MatchedMetric[];
  matched_tools: string[];
  context: {
    kind: "experience" | "education" | "project";
    employer?: string;
    role_title?: string;
    institution?: string;
    degree?: string;
    field_of_study?: string;
    project_name?: string;
    start_date: string;
    end_date?: string | null;
    location?: string | null;
  };
}

interface VerifyResponse {
  matches: VerifiedAtom[];
  query_action: string;
  threshold: number;
}

export default function VerifyPage() {
  const [formData, setFormData] = useState<VerifyRequest>({
    action: "",
    tools: [""],
    metrics: [{ value: "", unit: "", description: "" }],
    detail: "",
  });
  const [results, setResults] = useState<VerifyResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleToolChange = (index: number, value: string) => {
    const newTools = [...formData.tools];
    newTools[index] = value;
    setFormData({ ...formData, tools: newTools });
  };

  const addTool = () => {
    setFormData({ ...formData, tools: [...formData.tools, ""] });
  };

  const removeTool = (index: number) => {
    if (formData.tools.length <= 1) return;
    const newTools = formData.tools.filter((_, i) => i !== index);
    setFormData({ ...formData, tools: newTools });
  };

  const handleMetricChange = (
    index: number,
    field: keyof MetricInput,
    value: string
  ) => {
    const newMetrics = [...formData.metrics];
    newMetrics[index] = { ...newMetrics[index], [field]: value };
    setFormData({ ...formData, metrics: newMetrics });
  };

  const addMetric = () => {
    setFormData({
      ...formData,
      metrics: [...formData.metrics, { value: "", unit: "", description: "" }],
    });
  };

  const removeMetric = (index: number) => {
    if (formData.metrics.length <= 1) return;
    const newMetrics = formData.metrics.filter((_, i) => i !== index);
    setFormData({ ...formData, metrics: newMetrics });
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResults(null);

    const tools = formData.tools.filter((t) => t.trim() !== "");
    const metrics = formData.metrics.filter(
      (m) => m.value.trim() !== "" || m.unit.trim() !== "" || m.description.trim() !== ""
    );

    const payload = {
      action: formData.action,
      tools,
      metrics: metrics.map((m) => ({
        value: parseFloat(m.value) || 0,
        unit: m.unit,
        description: m.description,
      })),
      detail: formData.detail || undefined,
    };

    try {
      const response = await fetch("/api/v1/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      setResults(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  const formatScore = (score: number) => (score * 100).toFixed(1) + "%";

  const getScoreColor = (score: number) => {
    if (score >= 0.8) return "text-green-600 bg-green-100";
    if (score >= 0.6) return "text-yellow-600 bg-yellow-100";
    return "text-red-600 bg-red-100";
  };

  const getContextLabel = (ctx: VerifiedAtom["context"]) => {
    switch (ctx.kind) {
      case "experience":
        return `${ctx.role_title} @ ${ctx.employer}`;
      case "education":
        return `${ctx.degree} in ${ctx.field_of_study} @ ${ctx.institution}`;
      case "project":
        return ctx.project_name || "Project";
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4">
      <div className="max-w-4xl mx-auto">
        <header className="mb-8 text-center">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">
            Verify Career Bullet
          </h1>
          <p className="text-gray-600 dark:text-gray-300">
            Check a generated bullet against your stored atoms
          </p>
        </header>

        <section className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6 mb-8">
          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label htmlFor="action" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                Action <span className="text-red-500">*</span>
              </label>
              <input
                id="action"
                type="text"
                value={formData.action}
                onChange={(e: ChangeEvent<HTMLInputElement>) =>
                  setFormData({ ...formData, action: e.target.value })
                }
                placeholder="e.g., Built a REST API with FastAPI"
                required
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-200">
                  Tools
                </label>
                <button
                  type="button"
                  onClick={addTool}
                  className="text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400"
                >
                  + Add Tool
                </button>
              </div>
              <div className="space-y-2">
                {formData.tools.map((tool, index) => (
                  <div key={index} className="flex gap-2">
                    <input
                      type="text"
                      value={tool}
                      onChange={(e) => handleToolChange(index, e.target.value)}
                      placeholder="e.g., Python"
                      className="flex-1 px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                    {formData.tools.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeTool(index)}
                        className="px-3 py-2 text-red-600 hover:text-red-700 dark:text-red-400"
                        aria-label="Remove tool"
                      >
                        ✕
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-200">
                  Metrics (value + unit + description)
                </label>
                <button
                  type="button"
                  onClick={addMetric}
                  className="text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400"
                >
                  + Add Metric
                </button>
              </div>
              <div className="space-y-2">
                {formData.metrics.map((metric, index) => (
                  <div key={index} className="flex gap-2">
                    <input
                      type="number"
                      step="any"
                      value={metric.value}
                      onChange={(e) =>
                        handleMetricChange(index, "value", e.target.value)
                      }
                      placeholder="Value"
                      className="w-24 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                    <input
                      type="text"
                      value={metric.unit}
                      onChange={(e) =>
                        handleMetricChange(index, "unit", e.target.value)
                      }
                      placeholder="Unit"
                      className="w-24 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                    <input
                      type="text"
                      value={metric.description}
                      onChange={(e) =>
                        handleMetricChange(index, "description", e.target.value)
                      }
                      placeholder="Description"
                      className="flex-1 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                    {formData.metrics.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeMetric(index)}
                        className="px-3 py-2 text-red-600 hover:text-red-700 dark:text-red-400"
                        aria-label="Remove metric"
                      >
                        ✕
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div>
              <label htmlFor="detail" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                Detail (optional)
              </label>
              <textarea
                id="detail"
                value={formData.detail}
                onChange={(e: ChangeEvent<HTMLTextAreaElement>) =>
                  setFormData({ ...formData, detail: e.target.value })
                }
                placeholder="e.g., Reduced p95 latency by 50% using async patterns"
                rows={3}
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
            </div>

            <button
              type="submit"
              disabled={loading || !formData.action.trim()}
              className="w-full py-3 px-6 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {loading ? "Verifying..." : "Verify Bullet"}
            </button>
          </form>
        </section>

        {error && (
          <div className="mb-6 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-300">
            <strong>Error:</strong> {error}
          </div>
        )}

        {results && (
          <section className="space-y-4">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                Results ({results.matches.length} match{results.matches.length !== 1 ? "es" : ""})
              </h2>
              <span className="text-sm text-gray-500 dark:text-gray-400">
                Threshold: {(results.threshold * 100).toFixed(0)}%
              </span>
            </div>

            {results.matches.length === 0 ? (
              <div className="text-center py-8 text-gray-500 dark:text-gray-400 bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700">
                No matches above threshold. Try a different bullet or lower the threshold.
              </div>
            ) : (
              <div className="space-y-4">
                {results.matches.map((match) => (
                  <article
                    key={match.atom_id}
                    className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-5 shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-4 mb-3">
                      <div>
                        <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 capitalize mb-1">
                          {match.context.kind}
                        </span>
                        <p className="text-sm text-gray-600 dark:text-gray-300">
                          {getContextLabel(match.context)}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className={`text-2xl font-bold ${getScoreColor(match.score)} px-3 py-1 rounded`}>
                          {formatScore(match.score)}
                        </p>
                        <p className="text-xs text-gray-500 dark:text-gray-400">Hybrid Score</p>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4 mb-4">
                      <div className={`p-3 rounded-lg ${getScoreColor(match.exact_score).replace("text-", "bg-").replace("600", "100").replace("700", "200")}`}>
                        <p className="text-xs text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                          Exact Match
                        </p>
                        <p className={`text-xl font-bold ${getScoreColor(match.exact_score)}`}>
                          {formatScore(match.exact_score)}
                        </p>
                      </div>
                      <div className={`p-3 rounded-lg ${getScoreColor(match.semantic_score).replace("text-", "bg-").replace("600", "100").replace("700", "200")}`}>
                        <p className="text-xs text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                          Semantic Match
                        </p>
                        <p className={`text-xl font-bold ${getScoreColor(match.semantic_score)}`}>
                          {formatScore(match.semantic_score)}
                        </p>
                      </div>
                    </div>

                    <div className="space-y-2">
                      {match.matched_tools.length > 0 && (
                        <div>
                          <p className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                            Matched Tools
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {match.matched_tools.map((tool) => (
                              <span
                                key={tool}
                                className="px-2 py-0.5 text-xs bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 rounded"
                              >
                                {tool}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {match.matched_metrics.length > 0 && (
                        <div>
                          <p className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                            Matched Metrics
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {match.matched_metrics.map((m, i) => (
                              <span
                                key={i}
                                className="px-2 py-0.5 text-xs bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300 rounded"
                              >
                                {m.value} {m.unit} — {m.description}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}