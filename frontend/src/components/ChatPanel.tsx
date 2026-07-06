"use client";

import { useRef, useState } from "react";
import { api } from "@/lib/api";
import type { Source } from "@/lib/types";
import { formatTimestamp, videoUrlAt } from "@/lib/format";

interface Message {
  role: "user" | "assistant";
  text: string;
  sources?: Source[];
  provider?: string;
}

export function ChatPanel({ kbId }: { kbId: string | null }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);

  const scrollDown = () =>
    requestAnimationFrame(() => {
      listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
    });

  // TODO: no streaming yet, just waits for the full response. would be
  // nicer with token-by-token streaming but that means SSE plumbing on
  // both ends, punting on it for now
  const ask = async () => {
    if (!kbId || !question.trim() || loading) return;
    const q = question.trim();
    setMessages((m) => [...m, { role: "user", text: q }]);
    setQuestion("");
    setLoading(true);
    scrollDown();
    try {
      const res = await api.chat(q, kbId);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: res.answer,
          sources: res.sources,
          provider: res.provider,
        },
      ]);
    } catch (e) {
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: e instanceof Error ? e.message : "Something went wrong.",
        },
      ]);
    } finally {
      setLoading(false);
      scrollDown();
    }
  };

  return (
    <div className="flex h-full flex-col rounded-xl border border-slate-800 bg-slate-900/60">
      <div className="border-b border-slate-800 p-4">
        <h2 className="text-lg font-semibold">Ask the knowledge base</h2>
        <p className="text-sm text-slate-500">
          {kbId
            ? "Answers are grounded in the indexed transcripts, with sources."
            : "Index a video first, then ask questions about it."}
        </p>
      </div>

      <div
        ref={listRef}
        className="flex-1 space-y-4 overflow-y-auto scrollbar-thin p-4"
        data-testid="chat-messages"
      >
        {messages.length === 0 && (
          <div className="mt-10 text-center text-sm text-slate-600">
            No messages yet.
          </div>
        )}
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`animate-fade-in ${
              msg.role === "user" ? "text-right" : "text-left"
            }`}
          >
            <div
              className={`inline-block max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2 text-sm ${
                msg.role === "user"
                  ? "bg-brand text-white"
                  : "bg-slate-800 text-slate-100"
              }`}
            >
              {msg.text}
            </div>
            {msg.sources && msg.sources.length > 0 && (
              <div className="mt-2 space-y-2">
                {msg.sources.map((s, j) => (
                  <SourceCard key={j} source={s} index={j + 1} />
                ))}
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div className="text-left text-sm text-slate-500">Thinking…</div>
        )}
      </div>

      <div className="border-t border-slate-800 p-4">
        <div className="flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && ask()}
            disabled={!kbId}
            placeholder="Ask a question…"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2 text-sm outline-none focus:border-brand disabled:opacity-50"
            data-testid="chat-input"
          />
          <button
            onClick={ask}
            disabled={!kbId || loading}
            className="rounded-lg bg-brand px-5 py-2 font-medium text-white transition hover:bg-brand-dark disabled:opacity-50"
            data-testid="chat-send"
          >
            Ask
          </button>
        </div>
      </div>
    </div>
  );
}

function SourceCard({ source, index }: { source: Source; index: number }) {
  const stamp = formatTimestamp(source.start);
  return (
    <a
      href={videoUrlAt(source.url, source.start)}
      target="_blank"
      rel="noreferrer"
      className="block max-w-[85%] rounded-lg border border-slate-800 bg-slate-950/80 p-3 text-left text-xs text-slate-400 transition hover:border-brand"
    >
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="font-medium text-slate-200">
          [{index}] {source.title}
        </span>
        {stamp && <span className="shrink-0 text-brand">{stamp}</span>}
      </div>
      <p className="line-clamp-3">{source.chunk_text}</p>
    </a>
  );
}
