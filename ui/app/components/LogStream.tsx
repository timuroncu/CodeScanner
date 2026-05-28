"use client";

import { useEffect, useRef } from "react";

export interface LogEntry {
  ts: string;
  level: string;
  message: string;
}

const LEVEL_COLOR: Record<string, string> = {
  ERROR: "text-red-300",
  WARNING: "text-yellow-300",
  INFO: "text-zinc-300",
  DEBUG: "text-zinc-500",
};

export default function LogStream({ logs }: { logs: LogEntry[] }) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [logs.length]);

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl overflow-hidden">
      <div className="px-5 py-3 border-b border-zinc-800/80 bg-zinc-900/40 flex items-center justify-between">
        <h2 className="text-xs font-bold font-mono tracking-wider text-yellow-400">
          LIVE_LOG
        </h2>
        <span className="text-[10px] text-zinc-500 font-mono">
          {logs.length} lines
        </span>
      </div>
      <div
        ref={containerRef}
        className="h-72 overflow-y-auto px-4 py-3 font-mono text-[11px] leading-relaxed bg-black/50"
      >
        {logs.length === 0 ? (
          <p className="text-zinc-600 italic">// awaiting output…</p>
        ) : (
          logs.map((l, i) => (
            <div key={i} className="flex gap-3">
              <span className="text-zinc-600 shrink-0">{formatTime(l.ts)}</span>
              <span
                className={`shrink-0 w-12 font-bold ${
                  LEVEL_COLOR[l.level] ?? "text-zinc-300"
                }`}
              >
                {l.level}
              </span>
              <span className="text-zinc-300 break-all">{l.message}</span>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toISOString().slice(11, 19);
  } catch {
    return iso;
  }
}
