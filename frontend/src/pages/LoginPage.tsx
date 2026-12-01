import { useState, type FormEvent } from "react";
import { login, type User } from "../api/auth";

interface LoginPageProps {
  onSuccess: (user: User) => void;
  onSwitchToSignup: () => void;
}

export function LoginPage({ onSuccess, onSwitchToSignup }: LoginPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await login(email, password);
      onSuccess(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-split">
      <section className="auth-hero" aria-label="Market Brief overview">
        <div>
          <span className="editorial-kicker">
            <span className="kicker-dot" aria-hidden="true" />
            MARKET BRIEF · RESEARCH TERMINAL
          </span>
          <h1 className="hero-headline">
            Plain-English market intelligence, cited to the timestamp.
          </h1>
          <p className="hero-lead">
            Look up any company by name or ticker, inspect 30-day historical
            moves from PostgreSQL, and combine them with live quotes in one
            brief.
          </p>
        </div>

        <div className="hero-stats">
          <div>
            <p className="hero-stat-num">30D</p>
            <p className="hero-stat-label">Historical return &amp; range</p>
          </div>
          <div>
            <p className="hero-stat-num">MCP</p>
            <p className="hero-stat-label">Tool-grounded answers</p>
          </div>
          <div>
            <p className="hero-stat-num">UTC</p>
            <p className="hero-stat-label">Source &amp; quote timestamps</p>
          </div>
        </div>
      </section>

      <main className="auth-panel">
        <section className="auth-card" aria-labelledby="login-heading">
          <p className="section-tag">01 / AUTHENTICATION</p>
          <h2 id="login-heading" className="auth-title">
            Sign in
          </h2>
          <p className="auth-subtitle">
            Continue to your Market Brief workspace.
          </p>

          <form className="form-stack" onSubmit={handleSubmit}>
            {error && (
              <div className="error-banner" role="alert">
                {error}
              </div>
            )}

            <div className="field">
              <label htmlFor="login-email">Email</label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="login-password">Password</label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                required
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            <button className="btn-cream" type="submit" disabled={submitting}>
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <div className="divider">or</div>

          <a
            className="btn-outline"
            href="/api/auth/google/login"
            style={{ width: "100%" }}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
              <path
                fill="currentColor"
                d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27c3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12c0 5.05 4.13 10 10.22 10c5.35 0 9.25-3.67 9.25-9.09c0-1.15-.15-1.81-.15-1.81"
              />
            </svg>
            Continue with Google
          </a>

          <p className="auth-footer">
            Need an account?{" "}
            <button
              type="button"
              className="link-btn"
              onClick={onSwitchToSignup}
            >
              Create one
            </button>
          </p>
        </section>
      </main>
    </div>
  );
}
