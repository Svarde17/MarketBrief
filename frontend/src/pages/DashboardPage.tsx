import { useRef, useState } from "react";
import { logout, type User } from "../api/auth";

interface DashboardPageProps {
  user: User;
  onLoggedOut: () => void;
}

const SUGGESTED_QUESTIONS = [
  "How has Apple moved this month?",
  "What is the latest quote for AAPL?",
  "How has Tata done this month?",
];

export function DashboardPage({ user, onLoggedOut }: DashboardPageProps) {
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const chatInputRef = useRef<HTMLInputElement>(null);

  async function handleLogout() {
    setLogoutError(null);
    setLoggingOut(true);
    try {
      await logout();
      onLoggedOut();
    } catch (err) {
      setLogoutError(err instanceof Error ? err.message : "Logout failed.");
    } finally {
      setLoggingOut(false);
    }
  }

  function handleAskFocus(preset?: string) {
    if (preset) {
      setQuestion(preset);
    } else if (!question.trim()) {
      setQuestion("How has Apple moved this month?");
    }
    chatInputRef.current?.focus();
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-brand">
          <div className="topbar-logo" aria-hidden="true">
            MB
          </div>
          <h1 className="topbar-title">Market Brief</h1>
          <span className="topbar-edition">Equity Research Edition</span>
        </div>

        <div className="topbar-actions">
          <span className="user-pill">{user.email}</span>
          <button
            type="button"
            className="btn-outline"
            onClick={handleLogout}
            disabled={loggingOut}
          >
            {loggingOut ? "Signing out..." : "Sign out"}
          </button>
        </div>
      </header>

      <div className="dashboard-container">
        <section className="report-banner">
          <div>
            <p className="section-tag">01 / WORKSPACE SHELL</p>
            <h2 className="report-title">Company Brief &amp; Price Action</h2>
          </div>

          <div className="search-preview" aria-label="Company search placeholder">
            <span>Search company or ticker (Module 2)...</span>
            <span className="search-kbd">AAPL / TATA</span>
          </div>
        </section>

        {logoutError && (
          <div className="error-banner" role="alert">
            {logoutError}
          </div>
        )}

        <main className="dashboard-main">
          <section className="panel" aria-label="Company analytics">
            <div className="panel-header">
              <div>
                <p className="section-tag">02 / HISTORICAL METRICS</p>
                <h3 className="panel-heading">Performance Snapshot</h3>
              </div>
              <span className="status-badge">Awaiting selection</span>
            </div>

            <div className="metrics-grid">
              <div className="metric-card">
                <p className="metric-label">30-Day Return</p>
                <p className="metric-value">--.--%</p>
                <p className="metric-sub">PostgreSQL history</p>
              </div>
              <div className="metric-card">
                <p className="metric-label">Period High / Low</p>
                <p className="metric-value">-- / --</p>
                <p className="metric-sub">30-day trading range</p>
              </div>
              <div className="metric-card">
                <p className="metric-label">Latest Quote</p>
                <p className="metric-value">$--.--</p>
                <p className="metric-sub">Timestamp pending</p>
              </div>
            </div>

            <div className="chart-frame">
              <svg
                className="chart-bg-svg"
                viewBox="0 0 600 200"
                preserveAspectRatio="none"
                aria-hidden="true"
              >
                <path
                  d="M0,150 Q90,120 160,135 T320,90 T470,105 T600,48"
                  fill="none"
                  stroke="#F6EFE2"
                  strokeWidth="2"
                />
              </svg>
              <div className="chart-empty-content">
                <strong>Historical Price Trajectory</strong>
                <span>
                  Once Module 2 &amp; 3 connect, selecting a company renders its
                  interactive price curve and SQL-verified metrics here.
                </span>
              </div>
            </div>
          </section>

          <aside className="panel chat-panel" aria-label="Market Brief assistant">
            <div>
              <div className="panel-header">
                <div>
                  <p className="section-tag">03 / AI ASSISTANT</p>
                  <h3 className="panel-heading">Market Brief Chat</h3>
                </div>
                <span className="status-badge">MCP Ready</span>
              </div>

              <div className="chat-prompts">
                {SUGGESTED_QUESTIONS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    className="prompt-chip"
                    onClick={() => handleAskFocus(prompt)}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>

            <form
              className="chat-form"
              onSubmit={(e) => {
                e.preventDefault();
                handleAskFocus();
              }}
            >
              <input
                ref={chatInputRef}
                className="chat-input"
                type="text"
                aria-label="Ask a market question"
                placeholder="Ask about a company, return, or quote..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
              <button
                type="submit"
                className="btn-ask-coral"
                onClick={() => handleAskFocus()}
              >
                Ask Market Brief
              </button>
            </form>
          </aside>
        </main>
      </div>
    </div>
  );
}
