"use client";

import { useState } from "react";
import { api } from "@/lib/api";

type Mode = "url" | "query";

export function IngestPanel({
  onJobStarted,
  disabled,
}: {
  onJobStarted: (jobId: string, kbId: string) => void;
  disabled?: boolean;
}) {
  const [mode, setMode] = useState<Mode>("url");
  const [value, setValue] = useState("");
  const [maxResults, setMaxResults] = useState(5);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    if (!value.trim()) {
      setError("Enter a YouTube URL or a search query.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const payload =
        mode === "url"
          ? { url: value.trim(), max_results: maxResults }
          : { query: value.trim(), max_results: maxResults };
      const res = await api.index(payload);
      onJobStarted(res.job_id, res.kb_id);
      setValue("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start indexing.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Index content</h2>
        <div className="flex rounded-lg bg-slate-800 p-1 text-sm">
          {(["url", "query"] as Mode[]).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded-md px-3 py-1 transition ${
                mode === m
                  ? "bg-brand text-white"
                  : "text-slate-300 hover:text-white"
              }`}
            >
              {m === "url" ? "URL" : "Search"}
            </button>
          ))}
        </div>
      </div>

      <input
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && submit()}
        placeholder={
          mode === "url"
            ? "Paste a video, playlist, or channel URL…"
            : "Search YouTube (top results get indexed)…"
        }
        className="w-full rounded-lg border border-slate-700 bg-slate-950 px-4 py-3 text-sm outline-none focus:border-brand"
        data-testid="ingest-input"
      />

      <div className="mt-4 flex items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-slate-400">
          Max videos
          <input
            type="number"
            min={1}
            max={50}
            value={maxResults}
            onChange={(e) => setMaxResults(Number(e.target.value))}
            className="w-16 rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-slate-100"
          />
        </label>
        <button
          onClick={submit}
          disabled={submitting || disabled}
          className="ml-auto rounded-lg bg-brand px-5 py-2 font-medium text-white transition hover:bg-brand-dark disabled:opacity-50"
          data-testid="ingest-button"
        >
          {submitting ? "Starting…" : "Learn"}
        </button>
      </div>

      {error && <p className="mt-3 text-sm text-red-400">{error}</p>}
    </div>
  );
}
