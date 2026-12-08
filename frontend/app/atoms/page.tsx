"use client";

import { useState, useEffect, type FormEvent, type ChangeEvent } from "react";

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

  const fetchAtoms = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (filterSource !== "all") params.append("source", filterSource);
      if (filterContext !== "all") params.append("context_kind", filterContext);
      const response = await fetch(`/api/v1/atoms?${params.toString()}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data: Atom[] = await response.json();
      setAtoms(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load atoms");
    } finally {
      setLoading(false);
    }
  };

  // Load atoms on mount and when filters change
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
    if (!confirm("Delete this atom? This cannot be undone.")) return;
    try {
      const response = await fetch(`/api/v1/atoms/${id}`, { method: "DELETE" });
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

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-8 px-4">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-1">Manage Atoms</h1>
            <p className="text-gray-600 dark:text-gray-300">Create, edit, and organize your career evidence</p>
          </div>
          <button onClick={openCreate} className="px-4 py-2 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors">
            + New Atom
          </button>
        </div>

        {/* Filters */}
        <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-4 mb-6 flex flex-wrap gap-4">
          <div className="flex items-center gap-2">
            <label className="text-sm font-medium text-gray-700 dark:text-gray-200">Source:</label>
            <select
              value={filterSource}
              onChange={(e) => { setFilterSource(e.target.value as Source | "all"); fetchAtoms(); }}
              className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm"
            >
              <option value="all">All Sources</option>
              <option value="self_reported">Self-reported</option>
              <option value="verified">Verified</option>
              <option value="external">External</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm font-medium text-gray-700 dark:text-gray-200">Context:</label>
            <select
              value={filterContext}
              onChange={(e) => { setFilterContext(e.target.value as "all" | "experience" | "education" | "project"); fetchAtoms(); }}
              className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm"
            >
              <option value="all">All Contexts</option>
              <option value="experience">Experience</option>
              <option value="education">Education</option>
              <option value="project">Project</option>
            </select>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="mb-6 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-300">
            <strong>Error:</strong> {error}
          </div>
        )}

        {/* Atoms List */}
        <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
          {loading ? (
            <div className="p-8 text-center text-gray-500 dark:text-gray-400">Loading atoms...</div>
          ) : atoms.length === 0 ? (
            <div className="p-12 text-center text-gray-500 dark:text-gray-400">
              <p className="text-lg font-medium mb-2">No atoms found</p>
              <p className="mb-4">Create your first atom to get started</p>
              <button onClick={openCreate} className="px-4 py-2 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors">
                + Create Atom
              </button>
            </div>
          ) : (
            <div className="divide-y divide-gray-200 dark:divide-gray-700">
              {atoms.map(atom => (
                <article key={atom.id} className="p-5 hover:bg-gray-50 dark:hover:bg-gray-700/50 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3 mb-2">
                      <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 capitalize">
                        {atom.context.kind}
                      </span>
                      <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-700 dark:bg-gray-700 dark:text-gray-300">
                        {atom.source.replace("_", " ")}
                      </span>
                    </div>
                    <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">{getContextLabel(atom.context)}</h3>
                    <p className="text-gray-600 dark:text-gray-300 mb-2 line-clamp-2">{atom.action}</p>
                    <div className="flex flex-wrap gap-2 text-sm">
                      {atom.tools.slice(0, 4).map((tool, i) => (
                        <span key={i} className="px-2 py-0.5 bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 rounded">{tool}</span>
                      ))}
                      {atom.tools.length > 4 && <span className="px-2 py-0.5 bg-gray-100 text-gray-600 dark:bg-gray-700 dark:text-gray-400 rounded">+{atom.tools.length - 4} more</span>}
                    </div>
                    {atom.metrics.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-2 text-sm">
                        {atom.metrics.map((m, i) => (
                          <span key={i} className="px-2 py-0.5 bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300 rounded">
                            {m.value} {m.unit} — {m.description}
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="mt-2 text-xs text-gray-500 dark:text-gray-400 flex gap-4">
                      <span>Created: {formatDate(atom.created_at)}</span>
                      <span>Updated: {formatDate(atom.updated_at)}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      onClick={() => openEdit(atom)}
                      className="px-3 py-1.5 text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400 border border-blue-300 dark:border-blue-600 rounded-lg transition-colors"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleDelete(atom.id)}
                      className="px-3 py-1.5 text-sm text-red-600 hover:text-red-700 dark:text-red-400 border border-red-300 dark:border-red-600 rounded-lg transition-colors"
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Create/Edit Modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50" onClick={closeForm}>
          <div className="bg-white dark:bg-gray-800 rounded-xl shadow-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
            <div className="sticky top-0 bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 p-4 flex items-center justify-between z-10">
              <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                {editingAtom ? "Edit Atom" : "Create Atom"}
              </h2>
              <button onClick={closeForm} className="text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200 text-2xl leading-none">&times;</button>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-6">
              {/* Source */}
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">Source</label>
                <select
                  value={formData.source}
                  onChange={(e) => setFormData({ ...formData, source: e.target.value as Source })}
                  className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                >
                  <option value="self_reported">Self-reported</option>
                  <option value="verified">Verified</option>
                  <option value="external">External</option>
                </select>
              </div>

              {/* Context Kind */}
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">Context Type <span className="text-red-500">*</span></label>
                <div className="flex gap-4">
                  {["experience", "education", "project"].map(kind => (
                    <label key={kind} className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="radio"
                        name="contextKind"
                        value={kind}
                        checked={formData.context.kind === kind}
                        onChange={() => handleContextKindChange(kind as "experience" | "education" | "project")}
                        className="h-4 w-4 text-blue-600 border-gray-300 focus:ring-blue-500"
                      />
                      <span className="capitalize text-sm font-medium text-gray-700 dark:text-gray-200">{kind}</span>
                    </label>
                  ))}
                </div>
              </div>

              {/* Context Fields */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {contextFields[formData.context.kind]?.map(field => (
                  <div key={field.key} className={field.required ? "md:col-span-2" : ""}>
                    <label htmlFor={field.key} className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                      {field.label} {field.required && <span className="text-red-500">*</span>}
                    </label>
                    <input
                      id={field.key}
                      type={field.key.includes("date") ? "date" : "text"}
                      value={formData.context[field.key] || ""}
                      onChange={(e) => handleContextChange(field.key, e.target.value)}
                      placeholder={field.placeholder}
                      required={field.required}
                      className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                  </div>
                ))}
              </div>

              {/* Action */}
              <div>
                <label htmlFor="action" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                  Action <span className="text-red-500">*</span>
                </label>
                <input
                  id="action"
                  type="text"
                  value={formData.action}
                  onChange={(e) => setFormData({ ...formData, action: e.target.value })}
                  placeholder="e.g., Built a REST API with FastAPI"
                  required
                  className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>

              {/* Tools */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-200">Tools</label>
                  <button type="button" onClick={addTool} className="text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400">+ Add Tool</button>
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
                        <button type="button" onClick={() => removeTool(index)} className="px-3 py-2 text-red-600 hover:text-red-700 dark:text-red-400" aria-label="Remove tool">✕</button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Metrics */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-200">Metrics (value + unit + description)</label>
                  <button type="button" onClick={addMetric} className="text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400">+ Add Metric</button>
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
                        className="w-24 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                      />
                      <input
                        type="text"
                        value={metric.unit}
                        onChange={(e) => handleMetricChange(index, "unit", e.target.value)}
                        placeholder="Unit"
                        className="w-24 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                      />
                      <input
                        type="text"
                        value={metric.description}
                        onChange={(e) => handleMetricChange(index, "description", e.target.value)}
                        placeholder="Description"
                        className="flex-1 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                      />
                      {formData.metrics.length > 1 && (
                        <button type="button" onClick={() => removeMetric(index)} className="px-3 py-2 text-red-600 hover:text-red-700 dark:text-red-400" aria-label="Remove metric">✕</button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Detail */}
              <div>
                <label htmlFor="detail" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">Detail (optional)</label>
                <textarea
                  id="detail"
                  value={formData.detail}
                  onChange={(e) => setFormData({ ...formData, detail: e.target.value })}
                  placeholder="e.g., Reduced p95 latency by 50% using async patterns"
                  rows={3}
                  className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>

              {/* Form Error */}
              {formError && (
                <div className="p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-300 text-sm">
                  <strong>Error:</strong> {formError}
                </div>
              )}

              {/* Actions */}
              <div className="flex gap-3 pt-4 border-t border-gray-200 dark:border-gray-700">
                <button type="button" onClick={closeForm} className="flex-1 px-4 py-2 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-200 font-medium rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors">
                  Cancel
                </button>
                <button type="submit" disabled={submitting} className="flex-1 px-4 py-2 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors">
                  {submitting ? "Saving..." : editingAtom ? "Update Atom" : "Create Atom"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}