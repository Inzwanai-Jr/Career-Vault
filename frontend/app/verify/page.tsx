"use client";

import { useState, useEffect, type FormEvent, type ChangeEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/app/lib/hooks";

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

  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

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
        credentials: "include",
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

  const getScoreClass = (score: number) => {
    if (score >= 0.8) return "score-high";
    if (score >= 0.6) return "score-medium";
    return "score-low";
  };

  const getScoreBgClass = (score: number) => {
    if (score >= 0.8) return "score-bg-high";
    if (score >= 0.6) return "score-bg-medium";
    return "score-bg-low";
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

  const getContextBadgeClass = (kind: string) => {
    switch (kind) {
      case "experience": return "badge-blue";
      case "education": return "badge-green";
      default: return "badge-yellow";
    }
  };

  if (authLoading) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body empty-state">
              <p>Signing in…</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
        <header className="page-header text-center">
          <h1 className="page-title">Verify Career Bullet</h1>
          <p className="page-subtitle">Check a generated bullet against your stored achievements</p>
        </header>

        <div className="card mb-5">
          <div className="card-body">
            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label htmlFor="action" className="label label-required">Action</label>
                <input
                  id="action"
                  type="text"
                  value={formData.action}
                  onChange={(e: ChangeEvent<HTMLInputElement>) =>
                    setFormData({ ...formData, action: e.target.value })
                  }
                  placeholder="e.g., Built a REST API with FastAPI"
                  required
                  className="input"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="label m-0">Tools</label>
                  <button
                    type="button"
                    onClick={addTool}
                    className="btn btn-ghost text-sm"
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
                        className="input flex-1"
                      />
                      {formData.tools.length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeTool(index)}
                          className="btn btn-ghost btn-danger"
                          aria-label="Remove tool"
                          style={{ padding: "0.5rem" }}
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
                  <label className="label m-0">Metrics (value + unit + description)</label>
                  <button
                    type="button"
                    onClick={addMetric}
                    className="btn btn-ghost text-sm"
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
                        className="input" style={{ width: "6rem" }}
                      />
                      <input
                        type="text"
                        value={metric.unit}
                        onChange={(e) =>
                          handleMetricChange(index, "unit", e.target.value)
                        }
                        placeholder="Unit"
                        className="input" style={{ width: "6rem" }}
                      />
                      <input
                        type="text"
                        value={metric.description}
                        onChange={(e) =>
                          handleMetricChange(index, "description", e.target.value)
                        }
                        placeholder="Description"
                        className="input flex-1"
                      />
                      {formData.metrics.length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeMetric(index)}
                          className="btn btn-ghost btn-danger"
                          aria-label="Remove metric"
                          style={{ padding: "0.5rem" }}
                        >
                          ✕
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <label htmlFor="detail" className="label">Detail (optional)</label>
                <textarea
                  id="detail"
                  value={formData.detail}
                  onChange={(e: ChangeEvent<HTMLTextAreaElement>) =>
                    setFormData({ ...formData, detail: e.target.value })
                  }
                  placeholder="e.g., Reduced p95 latency by 50% using async patterns"
                  rows={3}
                  className="input textarea"
                />
              </div>

              <button
                type="submit"
                disabled={loading || !formData.action.trim()}
                className="btn btn-primary w-full py-3"
              >
                {loading ? "Verifying..." : "Verify Bullet"}
              </button>
            </form>
          </div>
        </div>

        {error && (
          <div className="alert alert-error mb-5">
            <strong>Error:</strong> {error}
          </div>
        )}

        {results && (
          <section className="space-y-4">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                Results ({results.matches.length} match{results.matches.length !== 1 ? "es" : ""})
              </h2>
              <span className="text-sm" style={{ color: "var(--text-muted)" }}>
                Threshold: {(results.threshold * 100).toFixed(0)}%
              </span>
            </div>

            {results.matches.length === 0 ? (
              <div className="card empty-state">
                <p className="empty-state-title">No matches above threshold</p>
                <p>Try a different bullet or lower the threshold.</p>
              </div>
            ) : (
              <div className="space-y-4">
                {results.matches.map((match) => (
                  <article
                    key={match.atom_id}
                    className="card"
                  >
                    <div className="card-body">
                      <div className="flex items-start justify-between gap-4 mb-3">
                        <div>
                          <span className={`badge ${getContextBadgeClass(match.context.kind)} capitalize mb-1`}>
                            {match.context.kind}
                          </span>
                          <p className="text-sm m-0" style={{ color: "var(--text-secondary)" }}>
                            {getContextLabel(match.context)}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className={`score-badge ${getScoreClass(match.score)} m-0`}>
                            {formatScore(match.score)}
                          </p>
                          <p className="text-xs mt-1 m-0" style={{ color: "var(--text-muted)" }}>Hybrid Score</p>
                        </div>
                      </div>

                      <div className="grid-2 mb-4">
                        <div className={`p-3 rounded-lg ${getScoreBgClass(match.exact_score)}`}>
                          <p className="text-xs text-uppercase tracking-wider mb-1" style={{ color: "var(--text-muted)" }}>
                            Exact Match
                          </p>
                          <p className={`text-xl font-bold ${getScoreClass(match.exact_score)} m-0`}>
                            {formatScore(match.exact_score)}
                          </p>
                        </div>
                        <div className={`p-3 rounded-lg ${getScoreBgClass(match.semantic_score)}`}>
                          <p className="text-xs text-uppercase tracking-wider mb-1" style={{ color: "var(--text-muted)" }}>
                            Semantic Match
                          </p>
                          <p className={`text-xl font-bold ${getScoreClass(match.semantic_score)} m-0`}>
                            {formatScore(match.semantic_score)}
                          </p>
                        </div>
                      </div>

                      <div className="space-y-2">
                        {match.matched_tools.length > 0 && (
                          <div>
                            <p className="text-xs font-medium text-uppercase tracking-wider mb-2" style={{ color: "var(--text-muted)" }}>
                              Matched Tools
                            </p>
                            <div className="flex flex-wrap gap-1.5">
                              {match.matched_tools.map((tool) => (
                                <span key={tool} className="badge badge-blue">{tool}</span>
                              ))}
                            </div>
                          </div>
                        )}
                        {match.matched_metrics.length > 0 && (
                          <div>
                            <p className="text-xs font-medium text-uppercase tracking-wider mb-2" style={{ color: "var(--text-muted)" }}>
                              Matched Metrics
                            </p>
                            <div className="flex flex-wrap gap-1.5">
                              {match.matched_metrics.map((m, i) => (
                                <span key={i} className="badge badge-green">{m.value} {m.unit} — {m.description}</span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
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
