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
