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
      setError("Select at least one atom to save");
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(null);

    const atomsToSave = previewAtoms.filter((_, i) => selectedAtoms.has(i));

    try {
      const response = await fetch("/api/v1/atoms/import/bulk", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ atoms: atomsToSave }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data: BulkCreateResponse = await response.json();
      setSuccess(`Created ${data.created} atoms${data.failed > 0 ? `, ${data.failed} failed` : ""}`);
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

  // Upload Step
  if (step === "upload") {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4">
        <div className="max-w-2xl mx-auto">
          <header className="mb-8 text-center">
            <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">
              Bulk Import Atoms
            </h1>
            <p className="text-gray-600 dark:text-gray-300">
              Upload a resume or paste text to extract career achievements
            </p>
          </header>

          <section className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6">
            <form onSubmit={handleParse} className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-2">
                  Upload Resume (PDF, DOCX, TXT)
                </label>
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  onChange={handleFileChange}
                  className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
                {file && (
                  <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                    Selected: {file.name} ({Math.round(file.size / 1024)} KB)
                  </p>
                )}
              </div>

              <div className="flex items-center text-gray-500 dark:text-gray-400 my-4">
                <span className="flex-grow border-t border-gray-200 dark:border-gray-700" />
                <span className="px-4">or</span>
                <span className="flex-grow border-t border-gray-200 dark:border-gray-700" />
              </div>

              <div>
                <label htmlFor="text" className="block text-sm font-medium text-gray-700 dark:text-gray-200 mb-1">
                  Paste Text / LinkedIn Profile
                </label>
                <textarea
                  id="text"
                  value={text}
                  onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setText(e.target.value)}
                  placeholder="Paste your resume text, LinkedIn profile, or career highlights here..."
                  rows={8}
                  className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>

              {error && (
                <div className="p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-300 text-sm">
                  <strong>Error:</strong> {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading || (!file && !text.trim())}
                className="w-full py-3 px-6 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {loading ? "Parsing..." : "Parse & Preview"}
              </button>
            </form>
          </section>

          <div className="mt-6 text-center text-sm text-gray-500 dark:text-gray-400">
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
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-8 px-4">
        <div className="max-w-4xl mx-auto">
          <header className="mb-6 flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-1">
                Review Parsed Atoms
              </h1>
              <p className="text-gray-600 dark:text-gray-300">
                Found {previewAtoms.length} achievements. Select which to save.
              </p>
            </div>
            <button onClick={() => setStep("upload")} className="px-4 py-2 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-200 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700">
              ← Back
            </button>
          </header>

          {parseErrors.length > 0 && (
            <div className="mb-4 p-3 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg text-yellow-700 dark:text-yellow-300 text-sm">
              <strong>Warnings:</strong>
              <ul className="mt-1 list-disc list-inside">
                {parseErrors.map((e, i) => <li key={i}>{e}</li>)}
              </ul>
            </div>
          )}

          <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
            <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedAtoms.size === previewAtoms.length}
                  onChange={toggleAll}
                  className="h-4 w-4 text-blue-600 border-gray-300 focus:ring-blue-500"
                />
                <span className="text-sm font-medium text-gray-700 dark:text-gray-200">
                  Select All ({previewAtoms.length})
                </span>
              </label>
            </div>

            <div className="divide-y divide-gray-200 dark:divide-gray-700 max-h-[60vh] overflow-y-auto">
              {previewAtoms.map((atom, index) => (
                <article
                  key={index}
                  className={`p-4 hover:bg-gray-50 dark:hover:bg-gray-700/50 ${selectedAtoms.has(index) ? "bg-blue-50 dark:bg-blue-900/20" : ""}`}
                >
                  <div className="flex items-start gap-4">
                    <input
                      type="checkbox"
                      checked={selectedAtoms.has(index)}
                      onChange={() => toggleAtom(index)}
                      className="mt-1 h-4 w-4 text-blue-600 border-gray-300 focus:ring-blue-500"
                    />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-3 mb-2">
                        <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 capitalize">
                          {atom.context_kind}
                        </span>
                        <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-700 dark:bg-gray-700 dark:text-gray-300">
                          {atom.source.replace("_", " ")}
                        </span>
                      </div>
                      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">{getContextLabel(atom)}</h3>
                      <p className="text-gray-600 dark:text-gray-300 mb-2 line-clamp-2">{atom.action}</p>
                      <div className="flex flex-wrap gap-2 text-sm">
                        {atom.tools.slice(0, 5).map((tool, i) => (
                          <span key={i} className="px-2 py-0.5 bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 rounded">{tool}</span>
                        ))}
                        {atom.tools.length > 5 && <span className="px-2 py-0.5 bg-gray-100 text-gray-600 dark:bg-gray-700 dark:text-gray-400 rounded">+{atom.tools.length - 5} more</span>}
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
                    </div>
                  </div>
                </article>
              ))}
            </div>

            {previewAtoms.length === 0 && (
              <div className="p-12 text-center text-gray-500 dark:text-gray-400">
                <p className="text-lg font-medium mb-2">No atoms extracted</p>
                <p>Try with different text or check the warnings above.</p>
              </div>
            )}
          </div>

          <div className="mt-6 flex gap-3">
            <button
              onClick={() => setStep("upload")}
              className="flex-1 px-4 py-2 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-200 font-medium rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700"
            >
              ← Back
            </button>
            <button
              onClick={handleSave}
              disabled={loading || selectedAtoms.size === 0}
              className="flex-1 px-4 py-2 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? "Saving..." : `Save ${selectedAtoms.size} Atom${selectedAtoms.size !== 1 ? "s" : ""}`}
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Done Step
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4">
      <div className="max-w-2xl mx-auto text-center">
        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-8">
          <div className="w-16 h-16 mx-auto mb-4 bg-green-100 dark:bg-green-900/30 rounded-full flex items-center justify-center">
            <svg className="w-8 h-8 text-green-600 dark:text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
          </div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-2">Import Complete</h1>
          {success && <p className="text-green-600 dark:text-green-400 mb-4">{success}</p>}
          {error && <p className="text-red-600 dark:text-red-400 mb-4">{error}</p>}
          <div className="flex gap-3 justify-center">
            <button onClick={reset} className="px-6 py-2 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700">
              Import More
            </button>
            <a href="/atoms" className="px-6 py-2 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-200 font-medium rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700">
              View Atoms
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}