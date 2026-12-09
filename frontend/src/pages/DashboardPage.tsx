import { useEffect, useRef, useState, type FormEvent } from "react";
import { logout, type User } from "../api/auth";
import {
  getSessionMessages,
  listChatSessions,
  sendChatMessage,
  type ChatMessage,
} from "../api/chat";
import {
  getLatestQuote,
  getListingHistory,
  resolveCompany,
  suggestCompanies,
  type HistoryResponse,
  type QuoteResponse,
  type ResolutionResponse,
  type ResolvedListing,
} from "../api/companies";
import { PriceChart } from "../components/PriceChart";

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

  const [days, setDays] = useState<30 | 90>(30);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const [quote, setQuote] = useState<QuoteResponse | null>(null);
  const [quoteLoading, setQuoteLoading] = useState(false);

  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatSending, setChatSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const resolveRequestIdRef = useRef(0);

  useEffect(() => {
    let active = true;
    listChatSessions()
      .then((sessions) => {
        if (!active || sessions.length === 0) return;
        const latest = sessions[0];
        setSessionId(latest.id);
        return getSessionMessages(latest.id);
      })
      .then((msgs) => {
        if (active && msgs) setMessages(msgs);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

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

  useEffect(() => {
    if (!selected?.listing_id) {
      setHistory(null);
      setHistoryError(null);
      setHistoryLoading(false);
      return;
    }

    let active = true;
    const controller = new AbortController();
    setHistoryLoading(true);
    setHistoryError(null);

    getListingHistory(selected.listing_id, days, controller.signal)
      .then((data) => {
        if (active) setHistory(data);
      })
      .catch((err) => {
        if (active && err?.name !== "AbortError") {
          setHistoryError(
            err instanceof Error ? err.message : "Could not load history."
          );
          setHistory(null);
        }
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [selected, days]);

  useEffect(() => {
    if (!selected) {
      setQuote(null);
      setQuoteLoading(false);
      return;
    }

    let active = true;
    const controller = new AbortController();
    setQuoteLoading(true);

    getLatestQuote(
      {
        listingId: selected.listing_id,
        providerSymbol: selected.listing_id ? null : selected.provider_symbol,
      },
      controller.signal
    )
      .then((q) => {
        if (active) setQuote(q);
      })
      .catch((err) => {
        if (active && err?.name !== "AbortError") {
          setQuote({
            provider_symbol: selected.provider_symbol,
            status: "unavailable",
            price: null,
            currency: null,
            as_of: null,
            source: "yahoo_finance",
            is_delayed: false,
            is_stale: false,
            cache_hit: false,
            message: err instanceof Error ? err.message : "Quote unavailable.",
          });
        }
      })
      .finally(() => {
        if (active) setQuoteLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [selected]);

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

    const reqId = ++resolveRequestIdRef.current;
    setShowSuggestions(false);
    setSearchError(null);
    setResolving(true);
    try {
      const res = await resolveCompany(trimmed);
      if (reqId !== resolveRequestIdRef.current) return;
      setResolution(res);
      if (res.status === "resolved" && res.match) {
        setSelected(res.match);
      }
    } catch (err) {
      if (reqId !== resolveRequestIdRef.current) return;
      setSearchError(err instanceof Error ? err.message : "Lookup failed.");
    } finally {
      if (reqId === resolveRequestIdRef.current) {
        setResolving(false);
      }
    }
  }

  function handleSelectListing(item: ResolvedListing) {
    resolveRequestIdRef.current += 1;
    setResolving(false);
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

  async function submitChatText(text: string) {
    const trimmed = text.trim();
    if (!trimmed || chatSending) return;

    setChatError(null);
    const tempUserMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      session_id: sessionId ?? "",
      role: "user",
      content: trimmed,
      citations: null,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    setQuestion("");
    setChatSending(true);

    try {
      const res = await sendChatMessage(trimmed, sessionId);
      setSessionId(res.session.id);
      setMessages((prev) => [...prev, res.reply]);
    } catch (err) {
      setChatError(err instanceof Error ? err.message : "Chat failed.");
    } finally {
      setChatSending(false);
    }
  }

  function handleAskClickOrSubmit(e?: FormEvent) {
    e?.preventDefault();
    if (!question.trim()) {
      setQuestion(suggestedPrompts[0]);
      chatInputRef.current?.focus();
      return;
    }
    void submitChatText(question);
  }

  const formattedReturn =
    history?.return_pct !== null && history?.return_pct !== undefined
      ? `${history.return_pct >= 0 ? "+" : ""}${history.return_pct.toFixed(2)}%`
      : "--.--%";

  const formattedHighLow =
    history?.period_high !== null &&
    history?.period_high !== undefined &&
    history?.period_low !== null &&
    history?.period_low !== undefined
      ? `${history.period_high.toFixed(2)} / ${history.period_low.toFixed(2)}`
      : "-- / --";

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
              <ul
                className="search-dropdown"
                role="listbox"
                aria-label="Company suggestions"
              >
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

        {(logoutError || searchError || historyError) && (
          <div className="error-banner" role="alert">
            {logoutError ?? searchError ?? historyError}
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
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                {selected?.has_local_history && (
                  <div className="range-group" role="group" aria-label="Date range">
                    {([30, 90] as const).map((d) => (
                      <button
                        key={d}
                        type="button"
                        className={`range-btn ${days === d ? "is-active" : ""}`}
                        onClick={() => setDays(d)}
                      >
                        {d}D
                      </button>
                    ))}
                  </div>
                )}
                <span className="status-badge">
                  {selected
                    ? selected.has_local_history
                      ? "Local History + Quote"
                      : "Quote Only (External)"
                    : "Awaiting selection"}
                </span>
              </div>
            </div>

            {selected && (
              <p className="company-description">{selected.description}</p>
            )}

            <div className="metrics-grid">
              <div className="metric-card">
                <p className="metric-label">{days}-Day Return</p>
                <p className="metric-value">
                  {historyLoading ? "..." : formattedReturn}
                </p>
                <p className="metric-sub">
                  {history?.start_date && history?.end_date
                    ? `${history.start_date} to ${history.end_date}`
                    : selected?.has_local_history
                      ? "PostgreSQL daily_prices"
                      : "No local history"}
                </p>
              </div>
              <div className="metric-card">
                <p className="metric-label">Period High / Low</p>
                <p className="metric-value">
                  {historyLoading ? "..." : formattedHighLow}
                </p>
                <p className="metric-sub">
                  {selected ? `Currency: ${selected.currency}` : "Trading range"}
                </p>
              </div>
              <div className="metric-card">
                <p className="metric-label">Latest Quote</p>
                <p className="metric-value">
                  {quoteLoading
                    ? "..."
                    : quote?.status === "ok" && quote.price !== null
                      ? `${quote.price.toFixed(2)} ${quote.currency ?? ""}`
                      : quote
                        ? quote.status === "rate_limited"
                          ? "Rate Limited"
                          : "Unavailable"
                        : "--.--"}
                </p>
                <p className="metric-sub">
                  {quote?.status === "ok" && quote.as_of
                    ? `As of ${new Date(quote.as_of).toLocaleString()} (${quote.source})`
                    : quote?.message ?? "Select a company"}
                </p>
                {quote && quote.status === "ok" && (
                  <div className="quote-badges">
                    <span className="quote-tag">
                      {quote.cache_hit ? "Cached" : "Fresh"}
                    </span>
                    {quote.is_delayed && (
                      <span className="quote-tag is-warn">Delayed</span>
                    )}
                    {quote.is_stale && (
                      <span className="quote-tag is-warn">Stale</span>
                    )}
                  </div>
                )}
              </div>
            </div>

            {historyLoading ? (
              <div className="chart-frame">
                <div className="chart-empty-content">
                  <strong>Loading historical prices...</strong>
                  <span>Querying PostgreSQL daily_prices index.</span>
                </div>
              </div>
            ) : history && history.points.length > 0 ? (
              <PriceChart points={history.points} currency={history.currency} />
            ) : (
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
                      ? "Quote-only listing: no local historical bars stored. Live quote connects in Module 4."
                      : "Search a company above to inspect its chart, return, and period high/low."}
                  </span>
                </div>
              </div>
            )}
          </section>

          <aside className="panel chat-panel" aria-label="Market Brief assistant">
            <div>
              <div className="panel-header">
                <div>
                  <p className="section-tag">03 / AI ASSISTANT</p>
                  <h3 className="panel-heading">Market Brief Chat</h3>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  {messages.length > 0 && (
                    <button
                      type="button"
                      className="new-chat-btn"
                      onClick={() => {
                        setSessionId(null);
                        setMessages([]);
                        setChatError(null);
                      }}
                    >
                      New chat
                    </button>
                  )}
                  <span className="status-badge">MCP Ready</span>
                </div>
              </div>

              {chatError && (
                <div className="error-banner" role="alert" style={{ marginBottom: 12 }}>
                  {chatError}
                </div>
              )}

              {messages.length === 0 ? (
                <div className="chat-prompts">
                  {suggestedPrompts.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      className="prompt-chip"
                      onClick={() => void submitChatText(prompt)}
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="chat-messages">
                  {messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`chat-bubble ${
                        msg.role === "user" ? "is-user" : "is-assistant"
                      }`}
                    >
                      <div className="chat-role">{msg.role}</div>
                      <div>{msg.content}</div>

                      {msg.citations?.clarification_required &&
                        msg.citations.candidates &&
                        msg.citations.candidates.length > 0 && (
                          <div className="candidate-list" style={{ marginTop: 10 }}>
                            {msg.citations.candidates.map((cand) => (
                              <button
                                key={`${cand.exchange}-${cand.ticker}-${cand.provider_symbol}`}
                                type="button"
                                className="candidate-pill"
                                disabled={chatSending}
                                onClick={() =>
                                  void submitChatText(
                                    `${cand.exchange}:${cand.ticker}`
                                  )
                                }
                              >
                                <span>{cand.name}</span>
                                <span className="candidate-code">
                                  {cand.exchange}:{cand.ticker}
                                </span>
                              </button>
                            ))}
                          </div>
                        )}

                      {msg.role === "assistant" && msg.citations && (
                        <div className="chat-citations">
                          {msg.citations.company_source && (
                            <span className="citation-chip">
                              src: {msg.citations.company_source}
                            </span>
                          )}
                          {msg.citations.history?.start_date && (
                            <span className="citation-chip">
                              range: {msg.citations.history.start_date}..
                              {msg.citations.history.end_date}
                            </span>
                          )}
                          {msg.citations.quote?.as_of && (
                            <span className="citation-chip">
                              quote: {new Date(msg.citations.quote.as_of).toLocaleString()}
                            </span>
                          )}
                          {msg.citations.tool_trace &&
                            msg.citations.tool_trace.length > 0 && (
                              <span className="citation-chip">
                                mcp:{" "}
                                {msg.citations.tool_trace
                                  .map((t) => t.tool)
                                  .join(" -> ")}
                              </span>
                            )}
                        </div>
                      )}
                    </div>
                  ))}
                  <div ref={chatEndRef} />
                </div>
              )}
            </div>

            <form className="chat-form" onSubmit={handleAskClickOrSubmit}>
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
                disabled={chatSending}
              >
                {chatSending ? "Querying MCP..." : "Ask Market Brief"}
              </button>
            </form>
          </aside>
        </main>
      </div>
    </div>
  );
}
