"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { HealthResponse, KnowledgeBaseInfo } from "@/lib/types";
import { IngestPanel } from "@/components/IngestPanel";
import { JobProgress } from "@/components/JobProgress";
import { KnowledgeBaseBar } from "@/components/KnowledgeBaseBar";
import { ChatPanel } from "@/components/ChatPanel";

export default function Home() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [kbId, setKbId] = useState<string | null>(null);
  const [kbInfo, setKbInfo] = useState<KnowledgeBaseInfo | null>(null);

  useEffect(() => {
    // just a ping on mount, no polling - refresh the page if the backend restarts
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  const refreshKb = async (id: string) => {
    setKbId(id);
    try {
      setKbInfo(await api.kbInfo(id));
    } catch {
      setKbInfo(null);
    }
  };

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-4 py-8">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            🧠 YouTube RAG WebScraper
          </h1>
          <p className="text-sm text-slate-400">
            Turn YouTube videos, playlists, and channels into a searchable,
            chat-ready knowledge base.
          </p>
        </div>
        <HealthBadge health={health} />
      </header>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="space-y-6">
          <IngestPanel
            onJobStarted={(jid, kid) => {
              setJobId(jid);
              refreshKb(kid);
            }}
          />
          {jobId && (
            <JobProgress jobId={jobId} onComplete={(id) => refreshKb(id)} />
          )}
          {kbInfo && <KnowledgeBaseBar info={kbInfo} />}
        </section>

        <section className="h-[70vh] lg:h-auto">
          <ChatPanel kbId={kbId} />
        </section>
      </div>

      <footer className="mt-10 text-center text-xs text-slate-600">
        FastAPI + Next.js · RAG over YouTube transcripts ·{" "}
        <a className="hover:text-slate-400" href={`${api.base}/docs`}>
          API docs
        </a>
      </footer>
    </main>
  );
}

function HealthBadge({ health }: { health: HealthResponse | null }) {
  const ok = health?.status === "ok";
  return (
    <div
      className={`flex items-center gap-2 rounded-full border px-3 py-1 text-xs ${
        ok
          ? "border-emerald-700 bg-emerald-950/50 text-emerald-300"
          : "border-red-800 bg-red-950/50 text-red-300"
      }`}
    >
      <span
        className={`h-2 w-2 rounded-full ${
          ok ? "bg-emerald-400" : "bg-red-400"
        }`}
      />
      {ok
        ? `API online · ${health?.llm_provider}${
            health?.gemini_enabled ? " (Gemini)" : ""
          }`
        : "API offline"}
    </div>
  );
}
