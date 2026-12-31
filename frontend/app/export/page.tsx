"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/app/lib/hooks";

type ExportFormat = "pdf" | "docx" | "md";

interface ExportRequest {
  atom_ids?: string[];
  format: ExportFormat;
  title: string;
  author: string;
  role_target: string;
}

interface Achievement {
  id: string;
  context_kind: string;
  employer?: string;
  role_title?: string;
  institution?: string;
  degree?: string;
  field_of_study?: string;
  project_name?: string;
  action: string;
  tools: string[];
  metrics: { value: number; unit: string; description: string }[];
  detail?: string;
}

export default function ExportPage() {
  const [achievements, setAchievements] = useState<Achievement[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [format, setFormat] = useState<ExportFormat>("pdf");
  const [title, setTitle] = useState("Career Achievements");
  const [author, setAuthor] = useState("Career Vault User");
  const [roleTarget, setRoleTarget] = useState("Software Engineer");
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const { data: user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  // Load achievements on mount
  const loadAchievements = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/v1/atoms", { credentials: "include" });
      if (!res.ok) throw new Error("Failed to fetch achievements");
      const data = await res.json();
      setAchievements(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  };

  // Handle export
  const handleExport = async (e: React.FormEvent) => {
    e.preventDefault();
    setExporting(true);
    setError(null);
    setSuccess(null);

    const payload: ExportRequest = {
      atom_ids: selectedIds.length > 0 ? selectedIds : undefined,
      format,
      title,
      author,
      role_target: roleTarget,
    };

    try {
      const res = await fetch("/api/v1/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Export failed");
      }

      // Trigger download
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `career-achievements.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);

      setSuccess(`Exported ${selectedIds.length > 0 ? selectedIds.length : achievements.length} achievements as ${format.toUpperCase()}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };

  // Toggle achievement selection
  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  // Select all / none
  const selectAll = () => setSelectedIds(achievements.map((a) => a.id));
  const selectNone = () => setSelectedIds([]);

  // Format context for display
  const formatContext = (a: Achievement) => {
    if (a.context_kind === "experience") {
      return `${a.role_title} at ${a.employer}`;
    }
    if (a.context_kind === "education") {
      return `${a.degree} in ${a.field_of_study} at ${a.institution}`;
    }
    if (a.context_kind === "project") {
      return a.project_name;
    }
    return "Unknown";
  };

  // Format metrics for display
  const formatMetrics = (metrics: Achievement["metrics"]) => {
    if (!metrics.length) return "";
    return metrics.map((m) => `${m.value} ${m.unit} (${m.description})`).join(", ");
  };

  if (authLoading) {
    return (
      <div className="page-container">
        <header className="page-header">
          <h1 className="page-title">Loading…</h1>
        </header>
      </div>
    );
  }

  return (
    <div className="page-container">
      <header className="page-header">
        <h1 className="page-title">Export Achievements</h1>
        <p className="page-subtitle">
          Generate a resume-ready document from your verified achievements
        </p>
      </header>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {/* Export Options */}
      <section className="card export-options">
        <h2 className="card-title">Export Settings</h2>

        <form onSubmit={handleExport} className="export-form">
          <div className="form-grid">
            <div className="form-group">
              <label htmlFor="format" className="form-label">
                Format
              </label>
              <select
                id="format"
                value={format}
                onChange={(e) => setFormat(e.target.value as ExportFormat)}
                className="form-select"
              >
                <option value="pdf">PDF (print-ready)</option>
                <option value="docx">DOCX (editable)</option>
                <option value="md">Markdown (plain text)</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="title" className="form-label">
                Document Title
              </label>
              <input
                id="title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="form-input"
                placeholder="Career Achievements"
              />
            </div>

            <div className="form-group">
              <label htmlFor="author" className="form-label">
                Author Name
              </label>
              <input
                id="author"
                type="text"
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
                className="form-input"
                placeholder="Your Name"
              />
            </div>

            <div className="form-group">
              <label htmlFor="role_target" className="form-label">
                Target Role
              </label>
              <input
                id="role_target"
                type="text"
                value={roleTarget}
                onChange={(e) => setRoleTarget(e.target.value)}
                className="form-input"
                placeholder="Software Engineer"
              />
            </div>
          </div>

          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={exporting || achievements.length === 0}
            >
              {exporting ? "Exporting..." : "Export Document"}
            </button>
          </div>
        </form>
      </section>

      {/* Achievements Selection */}
      <section className="card achievements-selection">
        <div className="card-header">
          <h2 className="card-title">Select Achievements to Export</h2>
          <div className="selection-actions">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={selectAll}
              disabled={achievements.length === 0 || selectedIds.length === achievements.length}
            >
              Select All
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={selectNone}
              disabled={selectedIds.length === 0}
            >
              Clear Selection
            </button>
          </div>
        </div>

        {loading ? (
          <div className="loading">Loading achievements...</div>
        ) : error && !achievements.length ? (
          <div className="empty">Failed to load achievements</div>
        ) : achievements.length === 0 ? (
          <div className="empty">
            <p>No achievements found.</p>
            <a href="/import" className="btn btn-primary btn-sm">
              Import Achievements
            </a>
          </div>
        ) : (
          <div className="achievements-list">
            {achievements.map((achievement) => (
              <label
                key={achievement.id}
                className={`achievement-row ${selectedIds.includes(achievement.id) ? "selected" : ""}`}
              >
                <input
                  type="checkbox"
                  checked={selectedIds.includes(achievement.id)}
                  onChange={() => toggleSelect(achievement.id)}
                  className="achievement-checkbox"
                />
                <div className="achievement-content">
                  <div className="achievement-context">{formatContext(achievement)}</div>
                  <div className="achievement-action">{achievement.action}</div>
                  {achievement.tools.length > 0 && (
                    <div className="achievement-tools">
                      {achievement.tools.map((t) => (
                        <span key={t} className="tool-tag">{t}</span>
                      ))}
                    </div>
                  )}
                  {formatMetrics(achievement.metrics) && (
                    <div className="achievement-metrics">
                      {formatMetrics(achievement.metrics)}
                    </div>
                  )}
                </div>
              </label>
            ))}
          </div>
        )}
      </section>

      {/* Preview */}
      <section className="card export-preview">
        <h2 className="card-title">Preview</h2>
        <div className="preview-content">
          <p className="preview-title">{title}</p>
          <p className="preview-meta">
            By {author} • Targeting: {roleTarget} •{" "}
            {selectedIds.length > 0
              ? `${selectedIds.length} of ${achievements.length} achievements`
              : `${achievements.length} achievements`}
          </p>
          <div className="preview-divider" />
          {selectedIds.length > 0
            ? achievements
                .filter((a) => selectedIds.includes(a.id))
                .map((a) => (
                  <div key={a.id} className="preview-item">
                    <strong>{formatContext(a)}</strong>
                    <p>{a.action}</p>
                  </div>
                ))
            : achievements.map((a) => (
                <div key={a.id} className="preview-item">
                  <strong>{formatContext(a)}</strong>
                  <p>{a.action}</p>
                </div>
              ))}
        </div>
      </section>
    </div>
  );
}
