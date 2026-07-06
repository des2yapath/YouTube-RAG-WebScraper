"use client";

import { api } from "@/lib/api";
import type { KnowledgeBaseInfo } from "@/lib/types";

const FORMATS = ["json", "jsonl", "csv", "parquet"] as const;

export function KnowledgeBaseBar({ info }: { info: KnowledgeBaseInfo }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-500">
            Active knowledge base
          </div>
          <div className="font-mono text-sm text-brand">{info.kb_id}</div>
        </div>
        <div className="flex gap-4 text-sm text-slate-300">
          <Stat label="Videos" value={info.video_count} />
          <Stat label="Chunks" value={info.chunk_count} />
          <Stat label="Embeddings" value={info.embedding_provider} />
        </div>
      </div>

      {info.videos.length > 0 && (
        <ul className="mt-3 max-h-28 space-y-1 overflow-y-auto scrollbar-thin text-sm text-slate-400">
          {info.videos.map((v) => (
            <li key={v.video_id} className="truncate">
              <a
                href={v.url}
                target="_blank"
                rel="noreferrer"
                className="hover:text-slate-200"
              >
                • {v.title}
              </a>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <span className="text-slate-500">Export dataset:</span>
        {FORMATS.map((fmt) => (
          <a
            key={fmt}
            href={api.exportUrl(info.kb_id, fmt)}
            className="rounded-md border border-slate-700 px-2 py-1 text-slate-300 hover:border-brand hover:text-white"
          >
            {fmt.toUpperCase()}
          </a>
        ))}
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="text-center">
      <div className="font-semibold text-white">{value}</div>
      <div className="text-xs text-slate-500">{label}</div>
    </div>
  );
}
