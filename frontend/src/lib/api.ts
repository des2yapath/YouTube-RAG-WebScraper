import type {
  ChatResponse,
  HealthResponse,
  IngestResponse,
  JobInfo,
  KnowledgeBaseInfo,
  SearchResponse,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      /* ignore parse errors */
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  base: API_BASE,

  health: () => request<HealthResponse>("/api/health"),

  search: (query: string, maxResults = 8) =>
    request<SearchResponse>("/api/search", {
      method: "POST",
      body: JSON.stringify({ query, max_results: maxResults }),
    }),

  index: (payload: {
    url?: string;
    query?: string;
    kb_id?: string;
    max_results?: number;
  }) =>
    request<IngestResponse>("/api/index", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  job: (jobId: string) => request<JobInfo>(`/api/jobs/${jobId}`),

  kbInfo: (kbId: string) =>
    request<KnowledgeBaseInfo>(`/api/chat/${kbId}/info`),

  chat: (question: string, kbId: string, topK = 5) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ question, kb_id: kbId, top_k: topK }),
    }),

  exportUrl: (kbId: string, format: string) =>
    `${API_BASE}/api/export/${kbId}?format=${format}`,
};
