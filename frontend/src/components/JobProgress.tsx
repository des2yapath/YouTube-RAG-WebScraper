"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { JobInfo } from "@/lib/types";

export function JobProgress({
  jobId,
  onComplete,
}: {
  jobId: string;
  onComplete: (kbId: string) => void;
}) {
  const [job, setJob] = useState<JobInfo | null>(null);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;

    const poll = async () => {
      try {
        const info = await api.job(jobId);
        if (!active) return;
        setJob(info);
        if (info.status === "completed" && info.kb_id) {
          onComplete(info.kb_id);
          return;
        }
        if (info.status === "failed") return;
      } catch {
        /* keep polling */
      }
      timer = setTimeout(poll, 1200);
    };
    poll();

    return () => {
      active = false;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  if (!job) return null;

  const pct = Math.round((job.progress || 0) * 100);
  const failed = job.status === "failed";
  const done = job.status === "completed";

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 animate-fade-in">
      <div className="mb-2 flex items-center justify-between text-sm">
        <span className="font-medium capitalize">
          {failed ? "Failed" : done ? "Indexed" : "Indexing…"}
        </span>
        <span className="text-slate-400">{pct}%</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
        <div
          className={`h-full rounded-full transition-all ${
            failed ? "bg-red-500" : "bg-brand"
          }`}
          style={{ width: `${failed ? 100 : pct}%` }}
        />
      </div>
      <p className={`mt-2 text-sm ${failed ? "text-red-400" : "text-slate-400"}`}>
        {job.error || job.message}
      </p>
    </div>
  );
}
