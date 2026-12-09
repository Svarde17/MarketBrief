import type { ResolvedListing } from "./companies";

export interface ToolTraceItem {
  tool: string;
  args: Record<string, unknown>;
  status?: string;
}

export interface ChatCitations {
  clarification_required?: boolean;
  pending_question?: string;
  candidates?: ResolvedListing[];
  company?: string;
  company_source?: string;
  history?: {
    found?: boolean;
    start_date?: string | null;
    end_date?: string | null;
    return_pct?: number | null;
    source?: string;
  } | null;
  quote?: {
    status?: string;
    price?: number | null;
    currency?: string | null;
    as_of?: string | null;
    source?: string;
    is_delayed?: boolean;
    is_stale?: boolean;
    cache_hit?: boolean;
    message?: string | null;
  } | null;
  tool_trace?: ToolTraceItem[];
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  citations: ChatCitations | null;
  created_at: string;
}

export interface ChatSession {
  id: string;
  pending_question: string | null;
  pending_intent: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatTurnResponse {
  session: ChatSession;
  reply: ChatMessage;
}

const API_BASE = "/api";

function getCookie(name: string): string | null {
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=").slice(1).join("=")) : null;
}

export async function listChatSessions(): Promise<ChatSession[]> {
  const res = await fetch(`${API_BASE}/chat/sessions`, {
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error(`Failed to load chat sessions (${res.status})`);
  }
  return (await res.json()) as ChatSession[];
}

export async function getSessionMessages(
  sessionId: string
): Promise<ChatMessage[]> {
  const res = await fetch(
    `${API_BASE}/chat/sessions/${encodeURIComponent(sessionId)}/messages`,
    { credentials: "include" }
  );
  if (!res.ok) {
    throw new Error(`Failed to load messages (${res.status})`);
  }
  return (await res.json()) as ChatMessage[];
}

export async function sendChatMessage(
  message: string,
  sessionId?: string | null
): Promise<ChatTurnResponse> {
  const csrfToken = getCookie("mb_csrf");
  const res = await fetch(`${API_BASE}/chat/message`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
    },
    body: JSON.stringify({
      message,
      session_id: sessionId ?? null,
    }),
  });
  if (!res.ok) {
    throw new Error(`Chat request failed (${res.status})`);
  }
  return (await res.json()) as ChatTurnResponse;
}
