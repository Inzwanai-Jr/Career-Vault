"use client";

import { useState, useEffect, type FormEvent, type ChangeEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/app/lib/hooks";

type Source = "self_reported" | "verified" | "external";

interface MetricInput {
  value: string;
  unit: string;
  description: string;
}

interface ContextInput {
  kind: "experience" | "education" | "project";
  employer?: string;
  role_title?: string;
  start_date: string;
  end_date?: string;
  location?: string;
  institution?: string;
  degree?: string;
  field_of_study?: string;
  project_name?: string;
  technologies?: string;
}

interface AtomFormData {
  context: ContextInput;
  action: string;
  tools: string[];
  metrics: MetricInput[];
  detail: string;
  source: Source;
}

interface Atom {
  id: string;
  context: ContextInput & { kind: "experience" | "education" | "project" };
  action: string;
  tools: string[];
  metrics: MetricInput[];
  detail: string | null;
  source: Source;
  created_at: string;
  updated_at: string;
}

const emptyContext = (kind: "experience" | "education" | "project"): ContextInput => {
  const base = {
    kind,
    start_date: "",
    end_date: "",
  };
  if (kind === "experience") {
    return { ...base, employer: "", role_title: "", location: "" };
  }
  if (kind === "education") {
    return { ...base, institution: "", degree: "", field_of_study: "" };
  }
  return { ...base, project_name: "", technologies: "" };
};

const emptyFormData = (): AtomFormData => ({
  context: emptyContext("experience"),
  action: "",
  tools: [""],
  metrics: [{ value: "", unit: "", description: "" }],
  detail: "",
  source: "self_reported",
});

const contextFields: Record<string, { label: string; key: keyof ContextInput; placeholder: string; required?: boolean }[]> = {
  experience: [
    { label: "Employer", key: "employer", placeholder: "TechCorp", required: true },
    { label: "Role Title", key: "role_title", placeholder: "Backend Engineer", required: true },
    { label: "Start Date", key: "start_date", placeholder: "2023-01-01", required: true },
    { label: "End Date", key: "end_date", placeholder: "2024-01-01 (optional)" },
    { label: "Location", key: "location", placeholder: "San Francisco, CA (optional)" },
  ],
  education: [
    { label: "Institution", key: "institution", placeholder: "Stanford University", required: true },
    { label: "Degree", key: "degree", placeholder: "M.S. Computer Science", required: true },
    { label: "Field of Study", key: "field_of_study", placeholder: "Machine Learning", required: true },
    { label: "Start Date", key: "start_date", placeholder: "2020-09-01", required: true },
    { label: "End Date", key: "end_date", placeholder: "2022-06-15 (optional)" },
  ],
  project: [
    { label: "Project Name", key: "project_name", placeholder: "Career Vault", required: true },
    { label: "Technologies", key: "technologies", placeholder: "Python, FastAPI, PostgreSQL, Next.js", required: true },
    { label: "Start Date", key: "start_date", placeholder: "2024-01-01", required: true },
    { label: "End Date", key: "end_date", placeholder: "2024-06-01 (optional)" },
  ],
};

export default function AtomsPage() {
  const [atoms, setAtoms] = useState<Atom[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingAtom, setEditingAtom] = useState<Atom | null>(null);
  const [formData, setFormData] = useState<AtomFormData>(emptyFormData());
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [filterSource, setFilterSource] = useState<Source | "all">("all");
  const [filterContext, setFilterContext] = useState<"all" | "experience" | "education" | "project">("all");

  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  const fetchAtoms = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (filterSource !== "all") params.append("source", filterSource);
      if (filterContext !== "all") params.append("context_kind", filterContext);
      const response = await fetch(`/api/v1/atoms?${params.toString()}`, {
        credentials: "include",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data: Atom[] = await response.json();
      setAtoms(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load achievements");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAtoms();
  }, [filterSource, filterContext]);

  const handleContextKindChange = (kind: "experience" | "education" | "project") => {
    setFormData({
      ...formData,
      context: { ...emptyContext(kind), ...formData.context, kind },
    });
  };

  const handleContextChange = (field: keyof ContextInput, value: string) => {
    setFormData({ ...formData, context: { ...formData.context, [field]: value } });
  };

  const handleToolChange = (index: number, value: string) => {
    const newTools = [...formData.tools];
    newTools[index] = value;
    setFormData({ ...formData, tools: newTools });
  };

  const addTool = () => setFormData({ ...formData, tools: [...formData.tools, ""] });
  const removeTool = (index: number) => {
    if (formData.tools.length <= 1) return;
    setFormData({ ...formData, tools: formData.tools.filter((_, i) => i !== index) });
  };

  const handleMetricChange = (index: number, field: keyof MetricInput, value: string) => {
    const newMetrics = [...formData.metrics];
    newMetrics[index] = { ...newMetrics[index], [field]: value };
    setFormData({ ...formData, metrics: newMetrics });
  };

  const addMetric = () => setFormData({ ...formData, metrics: [...formData.metrics, { value: "", unit: "", description: "" }] });
  const removeMetric = (index: number) => {
    if (formData.metrics.length <= 1) return;
    setFormData({ ...formData, metrics: formData.metrics.filter((_, i) => i !== index) });
  };

  const openCreate = () => {
    const today = new Date().toISOString().split("T")[0];
    setEditingAtom(null);
    setFormData({
      ...emptyFormData(),
      context: { ...emptyContext("experience"), start_date: today },
    });
    setFormError(null);
    setShowForm(true);
  };

  const openEdit = (atom: Atom) => {
    setEditingAtom(atom);
    setFormData({
      context: atom.context,
      action: atom.action,
      tools: atom.tools.length > 0 ? [...atom.tools] : [""],
      metrics: atom.metrics.length > 0 ? atom.metrics.map(m => ({ value: String(m.value), unit: m.unit, description: m.description })) : [{ value: "", unit: "", description: "" }],
      detail: atom.detail || "",
      source: atom.source,
    });
    setFormError(null);
    setShowForm(true);
  };

  const closeForm = () => {
    setShowForm(false);
    setEditingAtom(null);
    setFormData(emptyFormData());
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFormError(null);

    const tools = formData.tools.filter(t => t.trim() !== "");
    const metrics = formData.metrics
      .filter(m => m.value.trim() !== "" || m.unit.trim() !== "" || m.description.trim() !== "")
      .map(m => ({ value: parseFloat(m.value) || 0, unit: m.unit, description: m.description }));

    const context = { ...formData.context };
    Object.keys(context).forEach(key => {
      if (context[key as keyof ContextInput] === "") delete context[key as keyof ContextInput];
    });

    const payload = {
      context,
      action: formData.action,
      tools,
      metrics,
      detail: formData.detail || undefined,
      source: formData.source,
    };

    const url = editingAtom ? `/api/v1/atoms/${editingAtom.id}` : "/api/v1/atoms";
    const method = editingAtom ? "PATCH" : "POST";

    try {
      const response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || `HTTP ${response.status}`);
      }
      closeForm();
      fetchAtoms();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this achievement? This cannot be undone.")) return;
    try {
      const response = await fetch(`/api/v1/atoms/${id}`, {
        method: "DELETE",
        credentials: "include",
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: `HTTP ${response.status}` }));
        throw new Error(err.detail || `HTTP ${response.status}`);
      }
      fetchAtoms();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  const formatDate = (dateStr: string) => new Date(dateStr).toLocaleDateString();

  const getContextLabel = (ctx: Atom["context"]) => {
    switch (ctx.kind) {
      case "experience": return `${ctx.role_title} @ ${ctx.employer}`;
      case "education": return `${ctx.degree} in ${ctx.field_of_study} @ ${ctx.institution}`;
      case "project": return ctx.project_name;
    }
  };

  const getSourceBadgeClass = (source: Source) => {
    switch (source) {
      case "verified": return "badge-green";
      case "external": return "badge-blue";
      default: return "badge-gold";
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
        <div className="page-wrapper">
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
      <div className="page-wrapper">
        {/* Header */}
        <header className="page-header">
          <h1 className="page-title">Manage Achievements</h1>
          <p className="page-subtitle">Create, edit, and organize your career evidence</p>
        </header>

        {/* Actions */}
        <div className="flex-between mb-4">
          <div>
            <label className="label">Source</label>
            <select
              value={filterSource}
              onChange={(e) => { setFilterSource(e.target.value as Source | "all"); fetchAtoms(); }}
              className="input"
            >
              <option value="all">All Sources</option>
              <option value="self_reported">Self-reported</option>
              <option value="verified">Verified</option>
              <option value="external">External</option>
            </select>
          </div>
          <div>
            <label className="label">Context</label>
            <select
              value={filterContext}
              onChange={(e) => { setFilterContext(e.target.value as "all" | "experience" | "education" | "project"); fetchAtoms(); }}
              className="input"
            >
              <option value="all">All Contexts</option>
              <option value="experience">Experience</option>
              <option value="education">Education</option>
              <option value="project">Project</option>
            </select>
          </div>
          <button onClick={openCreate} className="btn btn-primary">
            + New Achievement
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="alert alert-error mb-4">
            <strong>Error:</strong> {error}
          </div>
        )}

        {/* Achievements List */}
        <div className="card">
          {loading ? (
            <div className="card-body empty-state">
              <p>Loading achievements...</p>
            </div>
          ) : atoms.length === 0 ? (
            <div className="card-body empty-state">
              <p className="empty-state-title">No achievements found</p>
              <p>Create your first achievement to get started</p>
              <button onClick={openCreate} className="btn btn-primary mt-2">
                + Create Achievement
              </button>
            </div>
          ) : (
            <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
              {atoms.map(atom => (
                <article key={atom.id} className="card-body flex flex-col md:flex-row md:items-center md:justify-between gap-4" style={{ border: "none" }}>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-2 flex-wrap">
                      <span className={`badge ${getContextBadgeClass(atom.context.kind)} capitalize`}>
                        {atom.context.kind}
                      </span>
                      <span className={`badge ${getSourceBadgeClass(atom.source)}`}>
                        {atom.source.replace("_", " ")}
                      </span>
                    </div>
                    <h3 className="text-lg font-semibold mb-1" style={{ color: "var(--text-primary)" }}>{getContextLabel(atom.context)}</h3>
                    <p className="mb-2 line-clamp-2" style={{ color: "var(--text-secondary)" }}>{atom.action}</p>
                    <div className="flex flex-wrap gap-2 text-sm">
                      {atom.tools.slice(0, 4).map((tool, i) => (
                        <span key={i} className="badge badge-blue">{tool}</span>
                      ))}
                      {atom.tools.length > 4 && <span className="badge badge-gray">+{atom.tools.length - 4} more</span>}
                    </div>
                    {atom.metrics.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-2 text-sm">
                        {atom.metrics.map((m, i) => (
                          <span key={i} className="badge badge-green">{m.value} {m.unit} — {m.description}</span>
                        ))}
                      </div>
                    )}
                    <div className="mt-2 text-xs flex gap-4" style={{ color: "var(--text-muted)" }}>
                      <span>Created: {formatDate(atom.created_at)}</span>
                      <span>Updated: {formatDate(atom.updated_at)}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      onClick={() => openEdit(atom)}
                      className="btn btn-secondary text-sm"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleDelete(atom.id)}
                      className="btn btn-danger text-sm"
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>

        {/* Create/Edit Modal */}
        {showForm && (
          <div className="fixed inset-0 flex items-center justify-center p-4 z-50" style={{ backgroundColor: "rgba(0, 0, 0, 0.5)" }} onClick={closeForm}>
            <div className="card max-w-3xl w-full max-h-[90vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
              <div className="card-header flex items-center justify-between">
                <h2 className="text-xl font-semibold m-0">{editingAtom ? "Edit Achievement" : "Create Achievement"}</h2>
                <button onClick={closeForm} className="btn btn-ghost" aria-label="Close modal">&times;</button>
              </div>

              <form onSubmit={handleSubmit} className="card-body space-y-5">
                {/* Source */}
                <div>
                  <label className="label label-required">Source</label>
                  <select
                    value={formData.source}
                    onChange={(e) => setFormData({ ...formData, source: e.target.value as Source })}
                    className="input"
                  >
                    <option value="self_reported">Self-reported</option>
                    <option value="verified">Verified</option>
                    <option value="external">External</option>
                  </select>
                </div>

                {/* Context Kind */}
                <div>
                  <label className="label label-required">Context Type</label>
                  <div className="flex gap-4 flex-wrap">
                    {["experience", "education", "project"].map(kind => (
                      <label key={kind} className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="radio"
                          name="contextKind"
                          value={kind}
                          checked={formData.context.kind === kind}
                          onChange={() => handleContextKindChange(kind as "experience" | "education" | "project")}
                          className="h-4 w-4"
                          style={{ accentColor: "var(--accent-gold)" }}
                        />
                        <span className="capitalize text-sm font-medium" style={{ color: "var(--text-secondary)" }}>{kind}</span>
                      </label>
                    ))}
                  </div>
                </div>

                {/* Context Fields */}
                <div className="grid-2">
                  {contextFields[formData.context.kind]?.map(field => (
                    <div key={field.key} className={field.required ? "md:col-span-2" : ""}>
                      <label htmlFor={field.key} className="label label-required">
                        {field.label}
                      </label>
                      <input
                        id={field.key}
                        type={field.key.includes("date") ? "date" : "text"}
                        value={formData.context[field.key] || ""}
                        onChange={(e) => handleContextChange(field.key, e.target.value)}
                        placeholder={field.placeholder}
                        required={field.required}
                        className="input"
                      />
                    </div>
                  ))}
                </div>

                {/* Action */}
                <div>
                  <label htmlFor="action" className="label label-required">Action</label>
                  <input
                    id="action"
                    type="text"
                    value={formData.action}
                    onChange={(e) => setFormData({ ...formData, action: e.target.value })}
                    placeholder="e.g., Built a REST API with FastAPI"
                    required
                    className="input"
                  />
                </div>

                {/* Tools */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="label m-0">Tools</label>
                    <button type="button" onClick={addTool} className="btn btn-ghost text-sm">+ Add Tool</button>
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
                          <button type="button" onClick={() => removeTool(index)} className="btn btn-ghost btn-danger" aria-label="Remove tool" style={{ padding: "0.5rem" }}>✕</button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Metrics */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="label m-0">Metrics (value + unit + description)</label>
                    <button type="button" onClick={addMetric} className="btn btn-ghost text-sm">+ Add Metric</button>
                  </div>
                  <div className="space-y-2">
                    {formData.metrics.map((metric, index) => (
                      <div key={index} className="flex gap-2">
                        <input
                          type="number"
                          step="any"
                          value={metric.value}
                          onChange={(e) => handleMetricChange(index, "value", e.target.value)}
                          placeholder="Value"
                          className="input" style={{ width: "6rem" }}
                        />
                        <input
                          type="text"
                          value={metric.unit}
                          onChange={(e) => handleMetricChange(index, "unit", e.target.value)}
                          placeholder="Unit"
                          className="input" style={{ width: "6rem" }}
                        />
                        <input
                          type="text"
                          value={metric.description}
                          onChange={(e) => handleMetricChange(index, "description", e.target.value)}
                          placeholder="Description"
                          className="input flex-1"
                        />
                        {formData.metrics.length > 1 && (
                          <button type="button" onClick={() => removeMetric(index)} className="btn btn-ghost btn-danger" aria-label="Remove metric" style={{ padding: "0.5rem" }}>✕</button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Detail */}
                <div>
                  <label htmlFor="detail" className="label">Detail (optional)</label>
                  <textarea
                    id="detail"
                    value={formData.detail}
                    onChange={(e) => setFormData({ ...formData, detail: e.target.value })}
                    placeholder="e.g., Reduced p95 latency by 50% using async patterns"
                    rows={3}
                    className="input textarea"
                  />
                </div>

                {/* Form Error */}
                {formError && (
                  <div className="alert alert-error">
                    <strong>Error:</strong> {formError}
                  </div>
                )}

                {/* Actions */}
                <div className="card-footer border-none pt-0">
                  <button type="button" onClick={closeForm} className="btn btn-secondary flex-1">
                    Cancel
                  </button>
                  <button type="submit" disabled={submitting} className="btn btn-primary flex-1">
                    {submitting ? "Saving..." : editingAtom ? "Update Achievement" : "Create Achievement"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
