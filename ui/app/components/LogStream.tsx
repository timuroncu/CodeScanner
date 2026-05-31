"use client";

import { useEffect, useRef, useState } from "react";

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

const TYPING_SPEED_MS = 12; // ms per char on the most recent line

export default function LogStream({
  logs,
  live = true,
}: {
  logs: LogEntry[];
  /** When true, the most recent line is animated with a typewriter effect. */
  live?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement>(null);

  // Track the latest log so we can animate just its message.
  const latestKey = logs.length === 0 ? "" : `${logs.length - 1}|${logs[logs.length - 1].ts}`;
  const latest = logs[logs.length - 1];

  const [typedChars, setTypedChars] = useState(0);
  const lastKeyRef = useRef<string>("");

  useEffect(() => {
    if (!live || !latest) return;
    if (lastKeyRef.current === latestKey) return;
    lastKeyRef.current = latestKey;
    setTypedChars(0);
    const target = latest.message.length;
    if (target === 0) return;
    const id = window.setInterval(() => {
      setTypedChars((n) => {
        if (n >= target) {
          window.clearInterval(id);
          return target;
        }
        return Math.min(target, n + 2); // 2 chars per tick for a snappier feel
      });
    }, TYPING_SPEED_MS);
    return () => window.clearInterval(id);
  }, [latest, latestKey, live]);

  useEffect(() => {
    const el = containerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [logs.length, typedChars]);

  const lastIdx = logs.length - 1;
  const showCursor = live && latest && typedChars < latest.message.length;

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
          logs.map((l, i) => {
            const isLast = i === lastIdx;
            const visibleText = isLast && live ? l.message.slice(0, typedChars) : l.message;
            return (
              <div key={i} className="flex gap-3">
                <span className="text-zinc-600 shrink-0">{formatTime(l.ts)}</span>
                <span
                  className={`shrink-0 w-12 font-bold ${
                    LEVEL_COLOR[l.level] ?? "text-zinc-300"
                  }`}
                >
                  {l.level}
                </span>
                <span className="text-zinc-300 break-all">
                  {visibleText}
                  {isLast && showCursor && (
                    <span className="inline-block w-1.5 h-3 bg-yellow-400 align-middle ml-0.5 animate-pulse" />
                  )}
                </span>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    // Use local time (browser's timezone) — backend timestamps are in UTC,
    // toISOString() would print them as UTC and skew by the user's offset.
    const pad = (n: number) => n.toString().padStart(2, "0");
    return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
  } catch {
    return iso;
  }
}
