import { useEffect, useRef, useState, type FormEvent } from "react";
import { logout, type User } from "../api/auth";
import {
  resolveCompany,
  suggestCompanies,
  type ResolutionResponse,
  type ResolvedListing,
} from "../api/companies";

interface DashboardPageProps {
  user: User;
  onLoggedOut: () => void;
}

export function DashboardPage({ user, onLoggedOut }: DashboardPageProps) {
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [suggestions, setSuggestions] = useState<ResolvedListing[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [resolution, setResolution] = useState<ResolutionResponse | null>(null);
  const [selected, setSelected] = useState<ResolvedListing | null>(null);

  const [question, setQuestion] = useState("");
  const chatInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      setSuggestions([]);
      return;
    }

    let active = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      suggestCompanies(trimmed, controller.signal)
        .then((items) => {
          if (active) setSuggestions(items);
        })
        .catch(() => {
          if (active) setSuggestions([]);
        });
    }, 220);

    return () => {
      active = false;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [searchQuery]);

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

  async function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    if (!trimmed) return;

    setShowSuggestions(false);
    setSearchError(null);
    setResolving(true);
    try {
      const res = await resolveCompany(trimmed);
      setResolution(res);
      if (res.status === "resolved" && res.match) {
        setSelected(res.match);
      }
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "Lookup failed.");
    } finally {
      setResolving(false);
    }
  }

  function handleSelectListing(item: ResolvedListing) {
    setSelected(item);
    setResolution(null);
    setSuggestions([]);
    setShowSuggestions(false);
    setSearchQuery(`${item.exchange}:${item.ticker}`);
  }

  const suggestedPrompts = selected
    ? [
        `What is ${selected.name}?`,
        `How has ${selected.name} moved this month?`,
        `What is the latest quote for ${selected.ticker}?`,
      ]
    : [
        "How has Apple moved this month?",
        "What is the latest quote for AAPL?",
        "How has Tata done this month?",
      ];

  function handleAskFocus(preset?: string) {
    if (preset) {
      setQuestion(preset);
    } else if (!question.trim()) {
      setQuestion(suggestedPrompts[0]);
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
            <p className="section-tag">01 / COMPANY LOOKUP</p>
            <h2 className="report-title">
              {selected
                ? `${selected.name} (${selected.exchange}:${selected.ticker})`
                : "Company Brief & Price Action"}
            </h2>
          </div>

          <div className="search-wrap">
            <form className="search-form" onSubmit={handleSearchSubmit}>
              <input
                className="search-input"
                type="search"
                aria-label="Search company name or ticker"
                placeholder="Search Apple, AAPL, Tata, SHOP..."
                value={searchQuery}
                onFocus={() => setShowSuggestions(true)}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setShowSuggestions(true);
                }}
              />
              <button
                type="submit"
                className="btn-cream"
                disabled={resolving || !searchQuery.trim()}
              >
                {resolving ? "..." : "Lookup"}
              </button>
            </form>

            {showSuggestions && suggestions.length > 0 && (
              <ul className="search-dropdown" role="listbox" aria-label="Company suggestions">
                {suggestions.map((item) => (
                  <li key={`${item.exchange}-${item.ticker}`}>
                    <button
                      type="button"
                      className="search-option"
                      onClick={() => handleSelectListing(item)}
                    >
                      <span>{item.name}</span>
                      <span className="search-option-ticker">
                        {item.exchange}:{item.ticker}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        {(logoutError || searchError) && (
          <div className="error-banner" role="alert">
            {logoutError ?? searchError}
          </div>
        )}

        {resolution && resolution.status !== "resolved" && (
          <section className="clarify-banner" aria-live="polite">
            <p className="clarify-message">{resolution.message}</p>
            {resolution.candidates.length > 0 && (
              <div className="candidate-list">
                {resolution.candidates.map((cand) => (
                  <button
                    key={`${cand.exchange}-${cand.ticker}-${cand.provider_symbol}`}
                    type="button"
                    className="candidate-pill"
                    onClick={() => handleSelectListing(cand)}
                  >
                    <span>{cand.name}</span>
                    <span className="candidate-code">
                      {cand.exchange}:{cand.ticker}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>
        )}

        <main className="dashboard-main">
          <section className="panel" aria-label="Company analytics">
            <div className="panel-header">
              <div>
                <p className="section-tag">02 / HISTORICAL METRICS</p>
                <h3 className="panel-heading">Performance Snapshot</h3>
              </div>
              <span className="status-badge">
                {selected
                  ? selected.has_local_history
                    ? "Local History + Quote"
                    : "Quote Only (External)"
                  : "Awaiting selection"}
              </span>
            </div>

            {selected && (
              <p className="company-description">{selected.description}</p>
            )}

            <div className="metrics-grid">
              <div className="metric-card">
                <p className="metric-label">30-Day Return</p>
                <p className="metric-value">--.--%</p>
                <p className="metric-sub">
                  {selected?.has_local_history
                    ? "Chart connects in Module 3"
                    : "No local history yet"}
                </p>
              </div>
              <div className="metric-card">
                <p className="metric-label">Period High / Low</p>
                <p className="metric-value">-- / --</p>
                <p className="metric-sub">
                  {selected ? `Currency: ${selected.currency}` : "30-day trading range"}
                </p>
              </div>
              <div className="metric-card">
                <p className="metric-label">Latest Quote</p>
                <p className="metric-value">--.--</p>
                <p className="metric-sub">Live quote in Module 4</p>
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
                <strong>
                  {selected
                    ? `${selected.name} — Price Trajectory`
                    : "Historical Price Trajectory"}
                </strong>
                <span>
                  {selected
                    ? selected.has_local_history
                      ? "Ready for Module 3 historical dataset import and interactive chart."
                      : "External / quote-only listing: only latest quote will be shown when Module 4 connects."
                    : "Search a company above to inspect its profile, exchange listing, and data availability."}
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
                {suggestedPrompts.map((prompt) => (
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
