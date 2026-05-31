"use client";

import { use, useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Download, ShieldX } from "lucide-react";
import Header from "@/app/components/Header";
import StatusBadge from "@/app/components/StatusBadge";
import PipelineProgress from "@/app/components/PipelineProgress";
import LogStream, { LogEntry } from "@/app/components/LogStream";
import SummaryCards from "@/app/components/SummaryCards";
import RiskScoreCard from "@/app/components/RiskScoreCard";
import VulnerabilityCard, {
  Fix,
  VerificationResult,
  Vulnerability,
} from "@/app/components/VulnerabilityCard";
import SeverityBadge from "@/app/components/SeverityBadge";
import SeverityDonut from "@/app/components/SeverityDonut";
import StageTimingChart from "@/app/components/StageTimingChart";
import CoverageChips from "@/app/components/CoverageChips";
import ScannerSweep from "@/app/components/ScannerSweep";
import {
  AgentState,
  getScan,
  reportDownloadUrl,
  ScanDetail,
  ScanEvent,
  ScanStatus,
  streamUrl,
} from "@/lib/api";

// ── State derived from the event log ───────────────────────────────────

type StageStatus = "pending" | "running" | "completed" | "failed" | "skipped";

interface State {
  status: ScanStatus;
  repoUrl: string | null;
  stageStatus: Record<string, { status: StageStatus; duration?: number }>;
  currentStage: string | null;
  agents: Record<string, AgentState>;
  logs: LogEntry[];
  startedAt: number | null;
  finishedAt: number | null;
  error: string | null;
  lastSeq: number;
}

const INITIAL: State = {
  status: "running",
  repoUrl: null,
  stageStatus: {},
  currentStage: null,
  agents: {},
  logs: [],
  startedAt: null,
  finishedAt: null,
  error: null,
  lastSeq: 0,
};

function reduce(state: State, event: ScanEvent): State {
  if (event.seq <= state.lastSeq) return state;
  const p = event.payload as Record<string, unknown>;
  const next: State = { ...state, lastSeq: event.seq };

  switch (event.type) {
    case "scan.started":
      next.repoUrl = (p.repo_url as string) ?? state.repoUrl;
      next.startedAt = Date.parse(event.ts);
      break;

    case "stage.started":
      next.currentStage = p.stage as string;
      next.stageStatus = {
        ...state.stageStatus,
        [p.stage as string]: { status: "running" },
      };
      break;

    case "stage.completed": {
      const stage = p.stage as string;
      const statusStr = (p.status as string) ?? "SUCCESS";
      const status: StageStatus =
        statusStr === "SUCCESS"
          ? "completed"
          : statusStr === "SKIPPED"
          ? "skipped"
          : "failed";
      next.stageStatus = {
        ...state.stageStatus,
        [stage]: { status, duration: p.duration_seconds as number | undefined },
      };
      if (state.currentStage === stage) next.currentStage = null;
      break;
    }

    case "agent.started":
      next.agents = {
        ...state.agents,
        [p.agent as string]: {
          name: p.agent as string,
          model: p.model as string | undefined,
          status: "running",
          current: 0,
          total: (p.total_findings as number) ?? 0,
        },
      };
      break;

    case "agent.progress": {
      const name = p.agent as string;
      const existing = state.agents[name] ?? {
        name,
        status: "running" as const,
        current: 0,
        total: 0,
      };
      next.agents = {
        ...state.agents,
        [name]: {
          ...existing,
          current: (p.current as number) ?? existing.current,
          total: (p.total as number) ?? existing.total,
        },
      };
      break;
    }

    case "agent.completed": {
      const name = p.agent as string;
      const existing = state.agents[name];
      if (existing) {
        next.agents = {
          ...state.agents,
          [name]: { ...existing, status: "done", current: existing.total || existing.current },
        };
      }
      break;
    }

    case "scan.completed":
      next.status = "done";
      next.finishedAt = Date.parse(event.ts);
      break;

    case "scan.failed":
      next.status = "failed";
      next.finishedAt = Date.parse(event.ts);
      next.error = (p.error as string) ?? "scan failed";
      break;

    case "log": {
      const entry: LogEntry = {
        ts: event.ts,
        level: (p.level as string) ?? "INFO",
        message: (p.message as string) ?? "",
      };
      // Keep only the last 500 log lines in memory.
      const logs = [...state.logs, entry];
      if (logs.length > 500) logs.splice(0, logs.length - 500);
      next.logs = logs;
      break;
    }
  }
  return next;
}

function reducer(state: State, action: { type: "replay"; events: ScanEvent[] } | { type: "apply"; event: ScanEvent }): State {
  if (action.type === "replay") {
    return action.events.reduce(reduce, state);
  }
  return reduce(state, action.event);
}

// ── Page ───────────────────────────────────────────────────────────────

export default function ScanDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  return <ScanDetailView id={id} />;
}

function ScanDetailView({ id }: { id: string }) {
  const [state, dispatch] = useReducer(reducer, INITIAL);
  const [scan, setScan] = useState<ScanDetail | null>(null);
  const [initLoaded, setInitLoaded] = useState(false);
  const [initError, setInitError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const refreshDetail = useCallback(async () => {
    try {
      const data = await getScan(id);
      setScan(data);
      dispatch({ type: "replay", events: data.events });
      setInitLoaded(true);
    } catch (e) {
      setInitError(e instanceof Error ? e.message : String(e));
      setInitLoaded(true);
    }
  }, [id]);

  useEffect(() => {
    refreshDetail();
  }, [refreshDetail]);

  // Open WebSocket when scan is running. Re-fetch the full detail when
  // the live stream tells us the scan has completed (so we get the
  // server-side report payload).
  useEffect(() => {
    if (!scan) return;
    if (scan.status !== "running") return;
    const ws = new WebSocket(streamUrl(id));
    wsRef.current = ws;
    ws.onmessage = (msg) => {
      try {
        const event = JSON.parse(msg.data) as ScanEvent;
        dispatch({ type: "apply", event });
        if (event.type === "scan.completed" || event.type === "scan.failed") {
          // Reload to pick up the persisted final report
          refreshDetail();
        }
      } catch {
        // ignore malformed frames
      }
    };
    ws.onerror = () => {};
    ws.onclose = () => {};
    return () => ws.close();
  }, [scan, id, refreshDetail]);

  // Must be called before any early returns so the hook order is stable
  // across renders (rules of hooks).
  const elapsed = useDerivedElapsed(state);

  if (initError) {
    return (
      <>
        <Header />
        <main className="max-w-3xl mx-auto px-6 py-12 text-center">
          <p className="text-red-300 font-mono">Failed to load scan: {initError}</p>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-yellow-400 hover:text-yellow-300 text-sm mt-4 font-mono"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to dashboard
          </Link>
        </main>
      </>
    );
  }

  if (!initLoaded || !scan) {
    return (
      <>
        <Header />
        <main className="max-w-3xl mx-auto px-6 py-12 text-center text-zinc-500 font-mono">
          // loading…
        </main>
      </>
    );
  }

  const repoName =
    (scan.report?.repository as { name?: string; owner?: string } | undefined)?.name ?? "";
  const repoOwner =
    (scan.report?.repository as { owner?: string } | undefined)?.owner ?? "";
  const repoUrl = state.repoUrl ?? "";
  const displayName = repoOwner && repoName ? `${repoOwner}/${repoName}` : repoUrl;

  return (
    <>
      {state.status === "running" && <ScannerSweep />}
      <Header />
      <main className="max-w-7xl mx-auto px-6 py-8 relative z-10">
        {/* Header bar */}
        <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              href="/"
              className="text-zinc-500 hover:text-yellow-400 transition-colors"
              aria-label="Back"
            >
              <ArrowLeft className="w-5 h-5" />
            </Link>
            <div className="min-w-0">
              <h1 className="text-xl font-semibold truncate font-mono">
                {displayName || "Scan"}
              </h1>
              <p className="text-xs text-zinc-600 font-mono truncate">{repoUrl}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <StatusBadge status={state.status} />
            <span className="text-sm font-mono text-zinc-400">{elapsed}</span>
            {state.status === "done" && (
              <a
                href={reportDownloadUrl(id)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[10px] font-bold font-mono bg-zinc-900 border border-yellow-500/30 hover:border-yellow-500/60 hover:text-yellow-300 text-zinc-200 transition-colors tracking-wider"
              >
                <Download className="w-3 h-3" />
                JSON
              </a>
            )}
          </div>
        </div>

        {state.status === "failed" && (
          <div className="mb-6 px-4 py-3 rounded-lg bg-red-950/30 border border-red-900/60 text-sm text-red-300 font-mono flex items-center gap-2">
            <ShieldX className="w-4 h-4 shrink-0" />
            <span>
              <span className="font-bold">Scan failed: </span>
              {state.error}
            </span>
          </div>
        )}

        {/* Running view */}
        {state.status === "running" && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-6">
              <PipelineProgress
                state={{
                  stageStatus: state.stageStatus,
                  currentStage: state.currentStage,
                  agents: Object.values(state.agents),
                }}
              />
            </div>
            <div className="lg:col-span-1 space-y-6">
              <LogStream logs={state.logs} />
            </div>
          </div>
        )}

        {/* Done view */}
        {state.status === "done" && scan.report && (
          <DoneView report={scan.report} state={state} />
        )}

        {/* Failed view: still show what we got */}
        {state.status === "failed" && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2">
              <PipelineProgress
                state={{
                  stageStatus: state.stageStatus,
                  currentStage: state.currentStage,
                  agents: Object.values(state.agents),
                }}
              />
            </div>
            <div className="lg:col-span-1">
              <LogStream logs={state.logs} />
            </div>
          </div>
        )}
      </main>
    </>
  );
}

function DoneView({ report, state }: { report: Record<string, unknown>; state: State }) {
  const summary = report.summary as {
    total_findings: number;
    true_positives: number;
    false_positives: number;
    uncertain: number;
    fixes_generated: number;
    fixes_verified: number;
    fixes_failed: number;
    risk_score: number;
    scan_duration_seconds: number;
  };
  const vulns = (report.vulnerabilities as Vulnerability[]) ?? [];
  const fixes = (report.fixes as Fix[]) ?? [];
  const verifications = (report.verification_results as VerificationResult[]) ?? [];

  const fixById = useMemo(() => {
    const m = new Map<string, Fix>();
    for (const f of fixes) m.set(f.vulnerability_id, f);
    return m;
  }, [fixes]);
  const verById = useMemo(() => {
    const m = new Map<string, VerificationResult>();
    for (const v of verifications) m.set(v.vulnerability_id, v);
    return m;
  }, [verifications]);

  const [filter, setFilter] = useState<"all" | "true" | "uncertain" | "fixed">("all");

  const filtered = vulns.filter((v) => {
    if (filter === "all") return true;
    if (filter === "true")
      return v.status !== "FALSE_POSITIVE" && v.status !== "UNCERTAIN";
    if (filter === "uncertain") return v.status === "UNCERTAIN";
    if (filter === "fixed") return v.status === "VERIFIED" || v.status === "FIXED";
    return true;
  });

  // Sort by severity desc then confidence desc
  const SEV_ORDER: Record<string, number> = { CRITICAL: 5, HIGH: 4, MEDIUM: 3, LOW: 2, INFO: 1 };
  const sorted = [...filtered].sort((a, b) => {
    const s = (SEV_ORDER[b.severity_level] ?? 0) - (SEV_ORDER[a.severity_level] ?? 0);
    if (s !== 0) return s;
    return (b.confidence ?? 0) - (a.confidence ?? 0);
  });

  const stageList = (report.stages as { stage_name: string; duration_seconds: number; status: string }[]) ?? [];

  // Build a stageStatus map from the report so the pipeline tracker is filled in even though events may have been truncated
  const stageStatus: Record<string, { status: StageStatus; duration?: number }> = {};
  for (const s of stageList) {
    const st: StageStatus =
      s.status === "SUCCESS"
        ? "completed"
        : s.status === "SKIPPED"
        ? "skipped"
        : "failed";
    stageStatus[s.stage_name] = { status: st, duration: s.duration_seconds };
  }
  const mergedStageStatus = { ...stageStatus, ...state.stageStatus };

  return (
    <div className="space-y-6">
      {/* Summary + risk side by side */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 h-full">
          <SummaryCards summary={summary} />
        </div>
        <RiskScoreCard score={summary.risk_score} />
      </div>

      {/* Donut + coverage chips */}
      {vulns.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <SeverityDonut vulns={vulns} />
          <CoverageChips vulns={vulns} />
        </div>
      )}

      {/* Stages timeline + per-stage timing */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <PipelineProgress
          state={{
            stageStatus: mergedStageStatus,
            currentStage: null,
            agents: Object.values(state.agents),
          }}
        />
        <StageTimingChart stages={stageList} />
      </div>

      {/* Vulnerability list */}
      <div className="bg-slate-900/50 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-800 flex items-center justify-between flex-wrap gap-2">
          <h2 className="text-sm font-medium text-slate-300">
            Vulnerabilities
            <span className="ml-2 text-xs text-slate-500 font-mono">
              ({sorted.length} shown of {vulns.length})
            </span>
          </h2>
          <div className="flex items-center gap-1">
            <FilterBtn active={filter === "all"} onClick={() => setFilter("all")}>
              All
            </FilterBtn>
            <FilterBtn active={filter === "true"} onClick={() => setFilter("true")}>
              True positives
            </FilterBtn>
            <FilterBtn
              active={filter === "uncertain"}
              onClick={() => setFilter("uncertain")}
            >
              Uncertain
            </FilterBtn>
            <FilterBtn active={filter === "fixed"} onClick={() => setFilter("fixed")}>
              Fixed
            </FilterBtn>
          </div>
        </div>

        {sorted.length === 0 ? (
          <div className="px-5 py-12 text-center text-slate-500">
            <p className="text-sm">No vulnerabilities matching this filter.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-800/50">
            {sorted.map((v) => (
              <div key={v.id} className="px-1 py-1">
                <VulnerabilityCard
                  vuln={v}
                  fix={fixById.get(v.id)}
                  verification={verById.get(v.id)}
                />
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Severity legend */}
      <div className="flex items-center gap-3 text-xs text-slate-500">
        <span>Severity:</span>
        {["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"].map((s) => (
          <SeverityBadge key={s} severity={s} />
        ))}
      </div>
    </div>
  );
}

function FilterBtn({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`px-3 py-1 rounded-md text-xs font-medium transition-colors ${
        active
          ? "bg-slate-700 text-slate-100"
          : "text-slate-400 hover:text-slate-200 hover:bg-slate-800"
      }`}
    >
      {children}
    </button>
  );
}

function useDerivedElapsed(state: State): string {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (state.status !== "running") return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [state.status]);

  if (!state.startedAt) return "—";
  const end = state.finishedAt ?? now;
  const sec = Math.max(0, Math.floor((end - state.startedAt) / 1000));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return m > 0 ? `${m}m ${s.toString().padStart(2, "0")}s` : `${s}s`;
}
