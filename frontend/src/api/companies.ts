export type ResolutionStatus =
  | "resolved"
  | "ambiguous_company"
  | "ambiguous_exchange"
  | "typo_suggestion"
  | "not_found";

export interface ResolvedListing {
  company_id: string | null;
  listing_id: string | null;
  name: string;
  description: string;
  exchange: string;
  ticker: string;
  provider_symbol: string;
  currency: string;
  has_local_history: boolean;
  source: "local" | "external";
}

export interface ResolutionResponse {
  status: ResolutionStatus;
  query: string;
  message: string;
  match: ResolvedListing | null;
  candidates: ResolvedListing[];
}

const API_BASE = "/api";

export async function suggestCompanies(
  q: string,
  signal?: AbortSignal
): Promise<ResolvedListing[]> {
  const trimmed = q.trim();
  if (!trimmed) return [];
  const res = await fetch(
    `${API_BASE}/companies/suggest?q=${encodeURIComponent(trimmed)}`,
    { credentials: "include", signal }
  );
  if (!res.ok) {
    throw new Error(`Suggest failed (${res.status})`);
  }
  return (await res.json()) as ResolvedListing[];
}

export async function resolveCompany(q: string): Promise<ResolutionResponse> {
  const res = await fetch(
    `${API_BASE}/companies/resolve?q=${encodeURIComponent(q.trim())}`,
    { credentials: "include" }
  );
  if (!res.ok) {
    throw new Error(`Resolve failed (${res.status})`);
  }
  return (await res.json()) as ResolutionResponse;
}

export interface PricePoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface HistoryResponse {
  listing_id: string;
  exchange: string;
  ticker: string;
  currency: string;
  has_local_history: boolean;
  days_requested: number;
  start_date: string | null;
  end_date: string | null;
  return_pct: number | null;
  period_high: number | null;
  period_low: number | null;
  latest_close: number | null;
  points: PricePoint[];
}

export async function getListingHistory(
  listingId: string,
  days = 30,
  signal?: AbortSignal
): Promise<HistoryResponse> {
  const res = await fetch(
    `${API_BASE}/companies/${encodeURIComponent(listingId)}/history?days=${days}`,
    { credentials: "include", signal }
  );
  if (!res.ok) {
    throw new Error(`History failed (${res.status})`);
  }
  return (await res.json()) as HistoryResponse;
}

export interface QuoteResponse {
  provider_symbol: string;
  status: "ok" | "rate_limited" | "unavailable";
  price: number | null;
  currency: string | null;
  as_of: string | null;
  source: string;
  is_delayed: boolean;
  is_stale: boolean;
  cache_hit: boolean;
  message: string | null;
}

export async function getLatestQuote(
  params: { listingId?: string | null; providerSymbol?: string | null },
  signal?: AbortSignal
): Promise<QuoteResponse> {
  const qs = new URLSearchParams();
  if (params.listingId) {
    qs.set("listing_id", params.listingId);
  } else if (params.providerSymbol) {
    qs.set("provider_symbol", params.providerSymbol);
  }
  const res = await fetch(`${API_BASE}/companies/quote?${qs.toString()}`, {
    credentials: "include",
    signal,
  });
  if (!res.ok) {
    throw new Error(`Quote failed (${res.status})`);
  }
  return (await res.json()) as QuoteResponse;
}
