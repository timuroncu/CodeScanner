"use client";

import { useEffect, useRef } from "react";

export interface LogEntry {
  ts: string;
  level: string;
  message: string;
}

const LEVEL_COLOR: Record<string, string> = {
  ERROR: "text-rose-300",
  WARNING: "text-amber-300",
  INFO: "text-slate-300",
  DEBUG: "text-slate-500",
};

export default function LogStream({ logs }: { logs: LogEntry[] }) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [logs.length]);

  return (
    <div className="bg-slate-900/50 border border-slate-800 rounded-xl overflow-hidden">
      <div className="px-5 py-3 border-b border-slate-800 flex items-center justify-between">
        <h2 className="text-sm font-medium text-slate-300">Live log</h2>
        <span className="text-xs text-slate-500 font-mono">{logs.length} lines</span>
      </div>
      <div
        ref={containerRef}
        className="h-72 overflow-y-auto px-4 py-3 font-mono text-[11px] leading-relaxed"
      >
        {logs.length === 0 ? (
          <p className="text-slate-600 italic">Waiting for log output…</p>
        ) : (
          logs.map((l, i) => (
            <div key={i} className="flex gap-3">
              <span className="text-slate-600 shrink-0">{formatTime(l.ts)}</span>
              <span className={`shrink-0 w-12 ${LEVEL_COLOR[l.level] ?? "text-slate-300"}`}>
                {l.level}
              </span>
              <span className="text-slate-300 break-all">{l.message}</span>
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
