"use client";

import { useState, type FormEvent, type ChangeEvent } from "react";

type Source = "self_reported" | "verified" | "external";

interface MetricInput {
  value: string;
  unit: string;
  description: string;
}

interface ParsedAtom {
  context_kind: "experience" | "education" | "project";
  employer?: string;
  role_title?: string;
  institution?: string;
  degree?: string;
  field_of_study?: string;
  project_name?: string;
  technologies?: string;
  start_date: string;
  end_date?: string;
  location?: string;
  action: string;
  tools: string[];
  metrics: MetricInput[];
  detail?: string;
  source: Source;
}

interface ImportPreviewResponse {
  atoms: ParsedAtom[];
  total_parsed: number;
  errors: string[];
}

interface BulkCreateResponse {
  created: number;
  failed: number;
  atoms: any[];
  errors: string[];
}

const contextFields: Record<string, { label: string; key: keyof ParsedAtom; placeholder: string; required?: boolean }[]> = {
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

export default function ImportPage() {
  const [step, setStep] = useState<"upload" | "preview" | "done">("upload");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [previewAtoms, setPreviewAtoms] = useState<ParsedAtom[]>([]);
  const [selectedAtoms, setSelectedAtoms] = useState<Set<number>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [parseErrors, setParseErrors] = useState<string[]>([]);

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) {
      setFile(selected);
      setError(null);
    }
  };

  const handleParse = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setParseErrors([]);
    setPreviewAtoms([]);
    setSelectedAtoms(new Set());
    setStep("preview");

    const formData = new FormData();
    if (file) {
      formData.append("file", file);
    }
    if (text.trim()) {
      formData.append("text", text.trim());
    }

    try {
      const response = await fetch("/api/v1/atoms/import/preview", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data: ImportPreviewResponse = await response.json();
      setPreviewAtoms(data.atoms);
      setParseErrors(data.errors);
      // Select all by default
      setSelectedAtoms(new Set(data.atoms.map((_, i) => i)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Parsing failed");
      setStep("upload");
    } finally {
      setLoading(false);
    }
  };

  const toggleAtom = (index: number) => {
    const newSet = new Set(selectedAtoms);
    if (newSet.has(index)) {
      newSet.delete(index);
    } else {
      newSet.add(index);
    }
    setSelectedAtoms(newSet);
  };

  const toggleAll = () => {
    if (selectedAtoms.size === previewAtoms.length) {
      setSelectedAtoms(new Set());
    } else {
      setSelectedAtoms(new Set(previewAtoms.map((_, i) => i)));
    }
  };

  const handleSave = async () => {
    if (selectedAtoms.size === 0) {
      setError("Select at least one achievement to save");
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(null);

    const atomsToSave = previewAtoms.filter((_, i) => selectedAtoms.has(i));

    try {
      const response = await fetch("/api/v1/atoms/import/bulk", {
        method: "POST",
        headers: { "Content-Type:": "application/json" },
        body: JSON.stringify({ atoms: atomsToSave }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data: BulkCreateResponse = await response.json();
      setSuccess(`Created ${data.created} achievements${data.failed > 0 ? `, ${data.failed} failed` : ""}`);
      if (data.errors.length > 0) {
        setError(data.errors.join("; "));
      }
      setStep("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    setStep("upload");
    setFile(null);
    setText("");
    setPreviewAtoms([]);
    setSelectedAtoms(new Set());
    setError(null);
    setSuccess(null);
    setParseErrors([]);
  };

  const formatDate = (dateStr: string) => new Date(dateStr).toLocaleDateString();

  const getContextLabel = (ctx: ParsedAtom) => {
    switch (ctx.context_kind) {
      case "experience": return `${ctx.role_title} @ ${ctx.employer}`;
      case "education": return `${ctx.degree} in ${ctx.field_of_study} @ ${ctx.institution}`;
      case "project": return ctx.project_name || "Project";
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

  // Upload Step
  if (step === "upload") {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "42rem" }}>
          <header className="page-header text-center">
            <h1 className="page-title">Bulk Import Achievements</h1>
            <p className="page-subtitle">Upload a resume or paste text to extract career achievements</p>
          </header>

          <div className="card">
            <div className="card-body">
              <form onSubmit={handleParse} className="space-y-5">
                <div>
                  <label className="label">Upload Resume (PDF, DOCX, TXT)</label>
                  <input
                    type="file"
                    accept=".pdf,.docx,.txt,.md"
                    onChange={handleFileChange}
                    className="input"
                  />
                  {file && (
                    <p className="help-text">
                      Selected: {file.name} ({Math.round(file.size / 1024)} KB)
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-4 my-4" style={{ color: "var(--text-muted)" }}>
                  <span className="flex-1 divider" />
                  <span>or</span>
                  <span className="flex-1 divider" />
                </div>

                <div>
                  <label htmlFor="text" className="label">Paste Text / LinkedIn Profile</label>
                  <textarea
                    id="text"
                    value={text}
                    onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setText(e.target.value)}
                    placeholder="Paste your resume text, LinkedIn profile, or career highlights here..."
                    rows={8}
                    className="input textarea"
                  />
                </div>

                {error && (
                  <div className="alert alert-error">
                    <strong>Error:</strong> {error}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={loading || (!file && !text.trim())}
                  className="btn btn-primary w-full py-3"
                >
                  {loading ? "Parsing..." : "Parse & Preview"}
                </button>
              </form>
            </div>
          </div>

          <div className="mt-5 text-center text-sm" style={{ color: "var(--text-muted)" }}>
            <p>Supported formats: PDF, DOCX, TXT, MD (max 10MB)</p>
            <p>The AI will extract verifiable achievements with metrics and tools.</p>
          </div>
        </div>
      </div>
    );
  }

  // Preview Step
  if (step === "preview") {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <header className="page-header flex items-center justify-between">
            <div>
              <h1 className="page-title" style={{ fontSize: "clamp(1.5rem, 3vw, 2rem)" }}>Review Parsed Achievements</h1>
              <p className="page-subtitle">Found {previewAtoms.length} achievements. Select which to save.</p>
            </div>
            <button onClick={() => setStep("upload")} className="btn btn-secondary">← Back</button>
          </header>

          {parseErrors.length > 0 && (
            <div className="alert alert-warning mb-4">
              <strong>Warnings:</strong>
              <ul className="mt-2 list-disc list-inside" style={{ color: "var(--text-secondary)" }}>
                {parseErrors.map((e, i) => <li key={i}>{e}</li>)}
              </ul>
            </div>
          )}

          <div className="card">
            <div className="card-header flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer m-0">
                <input
                  type="checkbox"
                  checked={selectedAtoms.size === previewAtoms.length}
                  onChange={toggleAll}
                  className="h-4 w-4"
                  style={{ accentColor: "var(--accent-gold)" }}
                />
                <span className="text-sm font-medium" style={{ color: "var(--text-secondary)" }}>
                  Select All ({previewAtoms.length})
                </span>
              </label>
            </div>

            <div className="divide-y" style={{ borderColor: "var(--border-subtle)", maxHeight: "60vh", overflowY: "auto" }}>
              {previewAtoms.map((atom, index) => (
                <article
                  key={index}
                  className="card-body"
                  style={{ border: "none", backgroundColor: selectedAtoms.has(index) ? "rgba(212, 168, 67, 0.05)" : "transparent" }}
                >
                  <div className="flex items-start gap-4">
                    <input
                      type="checkbox"
                      checked={selectedAtoms.has(index)}
                      onChange={() => toggleAtom(index)}
                      className="mt-1 h-4 w-4"
                      style={{ accentColor: "var(--accent-gold)" }}
                    />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-3 mb-2 flex-wrap">
                        <span className={`badge ${getContextBadgeClass(atom.context_kind)} capitalize`}>
                          {atom.context_kind}
                        </span>
                        <span className={`badge ${getSourceBadgeClass(atom.source)}`}>
                          {atom.source.replace("_", " ")}
                        </span>
                      </div>
                      <h3 className="text-lg font-semibold mb-1" style={{ color: "var(--text-primary)" }}>{getContextLabel(atom)}</h3>
                      <p className="mb-2 line-clamp-2" style={{ color: "var(--text-secondary)" }}>{atom.action}</p>
                      <div className="flex flex-wrap gap-2 text-sm">
                        {atom.tools.slice(0, 5).map((tool, i) => (
                          <span key={i} className="badge badge-blue">{tool}</span>
                        ))}
                        {atom.tools.length > 5 && <span className="badge badge-gray">+{atom.tools.length - 5} more</span>}
                      </div>
                      {atom.metrics.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-2 text-sm">
                          {atom.metrics.map((m, i) => (
                            <span key={i} className="badge badge-green">{m.value} {m.unit} — {m.description}</span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </article>
              ))}
            </div>

            {previewAtoms.length === 0 && (
              <div className="card-body empty-state">
                <p className="empty-state-title">No achievements extracted</p>
                <p>Try with different text or check the warnings above.</p>
              </div>
            )}
          </div>

          <div className="mt-5 flex gap-3">
            <button
              onClick={() => setStep("upload")}
              className="btn btn-secondary flex-1"
            >
              ← Back
            </button>
            <button
              onClick={handleSave}
              disabled={loading || selectedAtoms.size === 0}
              className="btn btn-primary flex-1"
            >
              {loading ? "Saving..." : `Save ${selectedAtoms.size} Achievement${selectedAtoms.size !== 1 ? "s" : ""}`}
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Done Step
  return (
    <div className="page-container">
      <div className="page-wrapper text-center" style={{ maxWidth: "42rem" }}>
        <div className="card">
          <div className="card-body py-8">
            <div className="mx-auto mb-4 flex items-center justify-center w-16 h-16 rounded-full" style={{ backgroundColor: "rgba(34, 197, 94, 0.15)" }}>
              <svg className="w-8 h-8" style={{ color: "#4ade80" }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <h1 className="text-2xl font-semibold mb-2" style={{ color: "var(--text-primary)" }}>Import Complete</h1>
            {success && <p className="mb-4" style={{ color: "#4ade80" }}>{success}</p>}
            {error && <p className="mb-4" style={{ color: "#f87171" }}>{error}</p>}
            <div className="flex gap-3 justify-center">
              <button onClick={reset} className="btn btn-primary">Import More</button>
              <a href="/atoms" className="btn btn-secondary">View Achievements</a>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
