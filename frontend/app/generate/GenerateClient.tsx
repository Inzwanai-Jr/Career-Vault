"use client";

import { useState, type FormEvent, type ChangeEvent, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import { generateApi, type VerifyAndGenerateRequest, type VerifyAndGenerateResponse, type GeneratedDocument } from "@/app/lib/api";

interface VerifyState {
  verification: VerifyAndGenerateResponse["verification"] | null;
  documents: GeneratedDocument[];
  loading: boolean;
  error: string | null;
  copiedSection: string | null;
}

export default function GenerateClient() {
  const [jobDescription, setJobDescription] = useState("");
  const [generateResume, setGenerateResume] = useState(true);
  const [generateCoverLetter, setGenerateCoverLetter] = useState(true);
  const [template, setTemplate] = useState<"modern" | "classic" | "minimal">("modern");
  const [sections, setSections] = useState<
    Array<"summary" | "experience" | "skills" | "education" | "certifications" | "projects">
  >(["summary", "experience", "skills", "education"]);
  const [maxBulletsPerRole, setMaxBulletsPerRole] = useState(5);
  const [state, setState] = useState<VerifyState>({
    verification: null,
    documents: [],
    loading: false,
    error: null,
    copiedSection: null,
  });

  // Initialize job description from sessionStorage on mount
  useEffect(() => {
    const jd = sessionStorage.getItem("pendingJobDescription");
    if (jd) {
      setJobDescription(jd);
      sessionStorage.removeItem("pendingJobDescription");
    }
  }, []);

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (!jobDescription.trim()) {
      setState((s) => ({ ...s, error: "Please enter a job description" }));
      return;
    }

    setState((s) => ({ ...s, loading: true, error: null, verification: null, documents: [], copiedSection: null }));

    try {
      const request: VerifyAndGenerateRequest = {
        jd_text: jobDescription.trim(),
        generate_resume: generateResume,
        generate_cover_letter: generateCoverLetter,
        template,
        sections,
        max_bullets_per_role: maxBulletsPerRole,
      };

      const response: VerifyAndGenerateResponse = await generateApi.verifyAndGenerate(request);
      setState({
        verification: response.verification,
        documents: response.documents,
        loading: false,
        error: null,
        copiedSection: null,
      });
    } catch (err) {
      setState((s) => ({
        ...s,
        loading: false,
        error: err instanceof Error ? err.message : "Generation failed",
      }));
    }
  };

  const handleCopy = async (text: string, section: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setState((s) => ({ ...s, copiedSection: section }));
      setTimeout(() => setState((s) => ({ ...s, copiedSection: null })), 2000);
    } catch {
      // Clipboard API might not be available
    }
  };

  const copyAll = async () => {
    const allContent = state.documents.map((d) => d.markdown_content).join("\n\n---\n\n");
    try {
      await navigator.clipboard.writeText(allContent);
      alert("All content copied to clipboard!");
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

  const renderMarkdown = (markdown: string) => {
    // Strip frontmatter if present
    const content = markdown.replace(/^---[\s\S]*?---\n/, "");
    return (
      <div className="markdown-content" style={{ color: "var(--text-primary)" }}>
        <ReactMarkdown>{content}</ReactMarkdown>
      </div>
    );
  };

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
        {/* Header */}
        <header className="page-header mb-5">
          <h1 className="page-title">AI Resume & Cover Letter Generator</h1>
          <p className="page-subtitle">
            Paste a job description and AI will generate a tailored resume and cover letter based on your career achievements.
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
                  <label htmlFor="template" className="label">Template</label>
                  <select
                    id="template"
                    value={template}
                    onChange={(e) => setTemplate(e.target.value as "modern" | "classic" | "minimal")}
                    className="input"
                  >
                    <option value="modern">Modern</option>
                    <option value="classic">Classic</option>
                    <option value="minimal">Minimal</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="max-bullets" className="label">
                    Max Bullets per Role ({maxBulletsPerRole})
                  </label>
                  <input
                    id="max-bullets"
                    type="range"
                    min="1"
                    max="10"
                    value={maxBulletsPerRole}
                    onChange={(e) => setMaxBulletsPerRole(Number(e.target.value))}
                    className="w-full h-2 rounded-lg appearance-none cursor-pointer"
                    style={{
                      backgroundColor: "var(--border-subtle)",
                      accentColor: "var(--accent-gold)",
                    }}
                  />
                </div>
              </div>

              <div className="grid-2">
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="generate-resume"
                    checked={generateResume}
                    onChange={(e) => setGenerateResume(e.target.checked)}
                    className="checkbox"
                  />
                  <label htmlFor="generate-resume" className="label mb-0 cursor-pointer">
                    Generate Resume
                  </label>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="generate-cover-letter"
                    checked={generateCoverLetter}
                    onChange={(e) => setGenerateCoverLetter(e.target.checked)}
                    className="checkbox"
                  />
                  <label htmlFor="generate-cover-letter" className="label mb-0 cursor-pointer">
                    Generate Cover Letter
                  </label>
                </div>
              </div>

              <div>
                <label className="label">Resume Sections</label>
                <div className="flex flex-wrap gap-2">
                  {(["summary", "experience", "skills", "education", "certifications", "projects"] as const).map((section) => (
                    <label key={section} className="flex items-center gap-1 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={sections.includes(section)}
                        onChange={(e) =>
                          setSections((prev) =>
                            e.target.checked ? [...prev, section] : prev.filter((s) => s !== section)
                          )
                        }
                        className="checkbox"
                      />
                      <span className="text-sm capitalize">{section}</span>
                    </label>
                  ))}
                </div>
              </div>

              {state.error && (
                <div className="alert alert-error">
                  <strong>Error:</strong> {state.error}
                </div>
              )}

              <button
                type="submit"
                disabled={state.loading || !jobDescription.trim() || (!generateResume && !generateCoverLetter)}
                className="btn btn-primary w-full py-3"
              >
                {state.loading ? "Generating..." : "Generate Resume & Cover Letter"}
              </button>
            </form>
          </div>
        </div>

        {/* Results */}
        {state.verification && (
          <>
            {/* Summary & Verification Score */}
            <div className="card mb-5">
              <div className="card-body">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-xl font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                    Verification Results
                  </h2>
                  <div className="flex items-center gap-3">
                    <span className="text-sm" style={{ color: "var(--text-muted)" }}>
                      {state.verification.matched_atom_ids.length} achievements matched
                    </span>
                    <div className="flex items-center gap-2">
                      <div
                        className="w-24 h-2 rounded-full"
                        style={{ backgroundColor: "var(--border-subtle)" }}
                      >
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${state.verification.overall_score * 100}%`,
                            backgroundColor:
                              state.verification.overall_score >= 0.8
                                ? "var(--accent-green)"
                                : state.verification.overall_score >= 0.6
                                ? "var(--accent-gold)"
                                : "var(--accent-red)",
                          }}
                        />
                      </div>
                      <span
                        className={`text-sm font-semibold ${getConfidenceClass(state.verification.overall_score)}`}
                      >
                        {Math.round(state.verification.overall_score * 100)}%
                      </span>
                    </div>
                  </div>
                </div>
                <p className="whitespace-pre-wrap m-0" style={{ color: "var(--text-secondary)", lineHeight: 1.7 }}>
                  {state.verification.bullets.length} bullets generated, {state.verification.unmatched_bullets.length} unverified
                </p>
              </div>
            </div>

            {/* Generated Documents */}
            {state.documents.length > 0 && (
              <>
                {state.documents.map((doc) => (
                  <div key={doc.id} className="card mb-5">
                    <div className="card-header flex items-center justify-between">
                      <h2 className="text-xl font-semibold m-0 capitalize" style={{ color: "var(--text-primary)" }}>
                        {doc.kind.replace("_", " ")}
                      </h2>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleCopy(doc.markdown_content, doc.id)}
                          disabled={state.loading}
                          className="btn btn-ghost p-2"
                          title={state.copiedSection === doc.id ? "Copied!" : "Copy to clipboard"}
                          style={{ color: state.copiedSection === doc.id ? "var(--accent-green)" : "var(--text-muted)" }}
                        >
                          {state.copiedSection === doc.id ? (
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                            </svg>
                          ) : (
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
                            </svg>
                          )}
                        </button>
                        {doc.pdf_path && (
                          <a
                            href={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${doc.pdf_path}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="btn btn-secondary text-sm"
                          >
                            Download PDF
                          </a>
                        )}
                      </div>
                    </div>
                    <div className="card-body" style={{ maxHeight: "60vh", overflow: "auto" }}>
                      {renderMarkdown(doc.markdown_content)}
                    </div>
                  </div>
                ))}

                {/* Copy All Button */}
                <div className="card mb-5">
                  <div className="card-body text-center">
                    <button onClick={copyAll} className="btn btn-secondary">
                      Copy All Content
                    </button>
                    <p className="help-text mt-2">Copies both resume and cover letter markdown</p>
                  </div>
                </div>
              </>
            )}

            {/* Bullets Detail (Expandable) */}
            {state.verification.bullets.length > 0 && (
              <details className="card mb-5">
                <summary className="card-header cursor-pointer">
                  <h2 className="text-xl font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                    Generated Bullets & Verification ({state.verification.bullets.length})
                  </h2>
                </summary>
                <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
                  {state.verification.bullets.map((bullet, index) => (
                    <article key={index} className="card-body" style={{ border: "none" }}>
                      <div className="flex items-start gap-3">
                        <div className="flex-1 min-w-0">
                          <p className="mb-2 leading-relaxed" style={{ color: "var(--text-primary)" }}>{bullet.bullet}</p>
                          <div className="flex flex-wrap items-center gap-2 text-sm">
                            <span className={`badge ${getConfidenceClass(bullet.confidence)}`}>
                              Confidence: {formatConfidence(bullet.confidence)}
                            </span>
                            <span className={`badge ${bullet.verification.matched_count > 0 ? "badge-green" : "badge-red"}`}>
                              Verified: {bullet.verification.matched_count > 0 ? "Yes" : "No"}
                            </span>
                            {bullet.atom_ids.length > 0 && (
                              <span className="badge badge-blue">
                                Cites {bullet.atom_ids.length} achievement{bullet.atom_ids.length !== 1 ? "s" : ""}
                              </span>
                            )}
                            <span className="badge badge-gray">
                              Match Score: {Math.round(bullet.verification.top_score * 100)}%
                            </span>
                          </div>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              </details>
            )}

            {/* Help Section */}
            <section className="mt-5 text-center text-sm" style={{ color: "var(--text-muted)" }}>
              <p className="mb-2">How it works:</p>
              <div className="max-w-xl mx-auto text-left space-y-1">
                <p>1. Paste a job description with requirements and tech stack</p>
                <p>2. AI searches your career achievements for relevant matches</p>
                <p>3. Generates tailored resume and cover letter citing specific achievements</p>
                <p>4. Each bullet is verified against your career vault for accuracy</p>
                <p>5. Download as PDF or copy markdown to customize further</p>
              </div>
            </section>
          </>
        )}

        {/* Empty State - No Results Yet */}
        {!state.verification && !state.loading && !state.error && (
          <div className="card">
            <div className="card-body empty-state text-center" style={{ padding: "4rem 2rem" }}>
              <svg className="w-16 h-16 mx-auto mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" style={{ color: "var(--text-muted)" }}>
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <p className="empty-state-title text-xl mb-2">Ready to Generate</p>
              <p style={{ color: "var(--text-secondary)" }}>Paste a job description above and click Generate to create your tailored resume and cover letter.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
