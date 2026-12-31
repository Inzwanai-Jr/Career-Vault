"use client";

import { useState, type FormEvent, type ChangeEvent } from "react";
import ReactMarkdown from "react-markdown";
import { tailorApi, authApi, type TailorResponse } from "@/app/lib/api";
import { useTailor, useAuth } from "@/app/lib/hooks";

export default function TailorClient() {
  const { data: user, isLoading: authLoading } = useAuth();
  const { mutateAsync: tailorAsync, isPending: isTailoring } = useTailor();

  const [jobDescription, setJobDescription] = useState("");
  const [result, setResult] = useState<TailorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showRegister, setShowRegister] = useState(false);
  const [registerEmail, setRegisterEmail] = useState("");
  const [registerPassword, setRegisterPassword] = useState("");
  const [registerLoading, setRegisterLoading] = useState(false);
  const [registerError, setRegisterError] = useState<string | null>(null);

  const isGuest = !authLoading && !user;

  const runTailor = async () => {
    setError(null);
    setResult(null);
    try {
      const response: TailorResponse = await tailorAsync({
        job_description: jobDescription.trim(),
      });
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tailoring failed");
    }
  };

  const handleTailor = (e: FormEvent) => {
    e.preventDefault();
    if (!jobDescription.trim()) {
      setError("Please enter a job description");
      return;
    }
    runTailor();
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    if (!registerEmail || !registerPassword) {
      setRegisterError("Please enter email and password");
      return;
    }
    setRegisterLoading(true);
    setRegisterError(null);
    try {
      await authApi.register({ email: registerEmail, password: registerPassword });
      setShowRegister(false);
      setResult(null);
      if (jobDescription.trim()) {
        runTailor();
      }
    } catch (err) {
      setRegisterError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setRegisterLoading(false);
    }
  };

  const renderMarkdown = (markdown: string) => {
    const content = markdown.replace(/^---[\s\S]*?---\n/, "");
    return (
      <div className="markdown-content" style={{ color: "var(--text-primary)" }}>
        <ReactMarkdown>{content}</ReactMarkdown>
      </div>
    );
  };

  if (authLoading) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body" style={{ padding: "4rem 2rem", textAlign: "center" }}>
              <p style={{ color: "var(--text-muted)" }}>Loading…</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
        {/* Header */}
        <header className="page-header mb-5">
          <h1 className="page-title">Tailor Resume</h1>
          <p className="page-subtitle">
            Paste a job description to generate a tailored resume based on your career achievements.
          </p>
        </header>

        {/* Guest banner */}
        {isGuest && (
          <div className="card mb-5">
            <div className="card-body" style={{ color: "var(--text-primary)" }}>
              <p className="font-medium mb-2">Add your experience to see your tailored resume.</p>
              <p className="text-sm mb-3" style={{ color: "var(--text-secondary)" }}>
                Sign in or register to get real tailored output from your career atoms. Guests see an
                empty state until they add experience.
              </p>
              <button
                onClick={() => setShowRegister(true)}
                className="btn btn-primary w-auto py-2.5 px-5"
              >
                Register
              </button>
            </div>
          </div>
        )}

        {/* Input form */}
        <div className="card mb-5">
          <div className="card-body">
            <form onSubmit={handleTailor} className="space-y-4">
              <div>
                <label htmlFor="job-description" className="label">Job Description</label>
                <textarea
                  id="job-description"
                  value={jobDescription}
                  onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setJobDescription(e.target.value)}
                  placeholder="Paste the full job description here..."
                  rows={6}
                  className="input textarea"
                />
              </div>
              {error && (
                <div className="alert alert-error">{error}</div>
              )}
              <button
                type="submit"
                disabled={isTailoring || !jobDescription.trim()}
                className="btn btn-primary w-full py-3"
              >
                {isTailoring ? "Tailoring…" : "Tailor Resume"}
              </button>
            </form>
          </div>
        </div>

        {/* Result */}
        {result && (
          <div className="card mb-5">
            <div className="card-header flex items-center justify-between">
              <h2 className="text-xl font-semibold m-0" style={{ color: "var(--text-primary)" }}>
                Tailored Resume
              </h2>
              <button
                onClick={() => navigator.clipboard.writeText(result.tailored_output)}
                className="btn btn-ghost p-2"
                title="Copy to clipboard"
              >
                Copy
              </button>
            </div>
            <div className="card-body" style={{ maxHeight: "60vh", overflow: "auto" }}>
              {renderMarkdown(result.tailored_output)}
            </div>
            <div className="card-body" style={{ paddingTop: 0 }}>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                Document {result.document_id} &nbsp;·&nbsp; Actor: {result.actor}
              </p>
            </div>
          </div>
        )}

        {/* Empty state */}
        {!result && !isTailoring && !error && (
          <div className="card">
            <div className="card-body empty-state text-center" style={{ padding: "4rem 2rem" }}>
              <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                Paste a job description above and click Tailor Resume to get started.
              </p>
            </div>
          </div>
        )}

        {/* Inline registration modal */}
        {showRegister && (
          <div className="card mb-5">
            <div className="card-body">
              <h2 className="text-lg font-semibold mb-3" style={{ color: "var(--text-primary)" }}>
                Create Account
              </h2>
              <form onSubmit={handleRegister} className="space-y-3">
                <div>
                  <label htmlFor="register-email" className="label">Email</label>
                  <input
                    id="register-email"
                    type="email"
                    value={registerEmail}
                    onChange={(e: ChangeEvent<HTMLInputElement>) => setRegisterEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="input"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="register-password" className="label">Password</label>
                  <input
                    id="register-password"
                    type="password"
                    value={registerPassword}
                    onChange={(e: ChangeEvent<HTMLInputElement>) => setRegisterPassword(e.target.value)}
                    placeholder="••••••••"
                    className="input"
                    required
                  />
                </div>
                {registerError && <div className="alert alert-error">{registerError}</div>}
                <div className="flex gap-2">
                  <button
                    type="submit"
                    disabled={registerLoading}
                    className="btn btn-primary w-full py-3"
                  >
                    {registerLoading ? "Registering…" : "Register"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowRegister(false)}
                    className="btn btn-ghost w-full py-3"
                  >
                    Cancel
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
