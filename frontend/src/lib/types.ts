export type JobStatus = "pending" | "running" | "completed" | "failed";

export interface VideoMetadata {
  video_id: string;
  title: string;
  url: string;
  channel?: string | null;
  duration?: number | null;
  upload_date?: string | null;
  view_count?: number | null;
  description?: string | null;
  thumbnail?: string | null;
}

export interface IngestResponse {
  job_id: string;
  kb_id: string;
  status: JobStatus;
  message: string;
}

export interface JobInfo {
  job_id: string;
  kb_id?: string | null;
  status: JobStatus;
  message: string;
  progress: number;
  created_at: string;
  updated_at: string;
  error?: string | null;
  result?: Record<string, unknown> | null;
}

export interface Source {
  video_id: string;
  title: string;
  url: string;
  chunk_text: string;
  score: number;
  start?: number | null;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
  kb_id: string;
  provider: string;
}

export interface KnowledgeBaseInfo {
  kb_id: string;
  chunk_count: number;
  video_count: number;
  videos: VideoMetadata[];
  embedding_provider: string;
  embedding_dim: number;
}

export interface SearchResponse {
  query: string;
  results: VideoMetadata[];
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  environment: string;
  embedding_provider: string;
  llm_provider: string;
  gemini_enabled: boolean;
}
