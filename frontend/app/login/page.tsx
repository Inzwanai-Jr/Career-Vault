"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useLogin } from "@/app/lib/hooks";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const login = useLogin();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login.mutateAsync({ email, password });
      router.push("/");
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Login failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "42rem" }}>
        <header className="page-header text-center">
          <h1 className="page-title">Sign In</h1>
          <p className="page-subtitle">Welcome back to Career Vault</p>
        </header>

        <div className="card">
          <div className="card-body">
            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label htmlFor="email" className="label label-required">
                  Email
                </label>
                <input
                  id="email"
                  name="email"
                  type="email"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  className="input"
                  autoComplete="email"
                />
              </div>
              <div>
                <label htmlFor="password" className="label label-required">
                  Password
                </label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="input"
                  autoComplete="current-password"
                />
              </div>
              {error && <div className="alert alert-error">{error}</div>}
              <button
                type="submit"
                disabled={loading}
                className="btn btn-primary w-full py-3"
              >
                {loading ? "Signing in…" : "Sign In"}
              </button>
            </form>
            <p className="text-center text-sm" style={{ color: "var(--text-muted)" }}>
              No account?{" "}
              <a href="/profile" className="underline">
                Create your profile
              </a>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
