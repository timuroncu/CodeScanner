"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronRight, Plus } from "lucide-react";
import Header from "./components/Header";
import StatusBadge from "./components/StatusBadge";
import NewScanModal from "./components/NewScanModal";
import Sparkline from "./components/Sparkline";
import { listScans, ScanListItem } from "@/lib/api";
import { useCountUp } from "@/lib/useCountUp";

const POLL_MS = 4000;

export default function Dashboard() {
  const router = useRouter();
  const [scans, setScans] = useState<ScanListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setScans(await listScans());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, POLL_MS);
    return () => clearInterval(t);
  }, [refresh]);

  const runningCount = scans.filter((s) => s.status === "running").length;
  const doneScans = scans.filter((s) => s.status === "done");
  const avgRisk =
    doneScans.length === 0
      ? null
      : doneScans.reduce((sum, s) => sum + (s.risk_score ?? 0), 0) / doneScans.length;

  // Sparklines: chronological (oldest → newest) values from completed scans.
  const trends = useMemo(() => {
    const chrono = [...doneScans].reverse(); // listScans returns newest-first
    return {
      risk: chrono.map((s) => s.risk_score ?? 0),
      findings: chrono.map((s) => s.total_findings ?? 0),
      truePositives: chrono.map((s) => s.true_positives ?? 0),
    };
  }, [doneScans]);

  return (
    <>
      <Header
        action={
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md text-sm font-bold font-mono bg-yellow-400 text-black hover:bg-yellow-300 transition-colors"
          >
            <Plus className="w-4 h-4" strokeWidth={3} />
            NEW_SCAN
          </button>
        }
      />

      <main className="max-w-7xl mx-auto px-6 py-8">
        <div className="grid grid-cols-3 gap-4 mb-8">
          <StatCard
            label="TOTAL_SCANS"
            numeric={scans.length}
            trend={trends.findings}
            trendColor="#facc15"
          />
          <StatCard
            label="RUNNING"
            numeric={runningCount}
            accent={runningCount > 0 ? "yellow" : undefined}
          />
          <StatCard
            label="AVG_RISK"
            numeric={avgRisk ?? 0}
            decimals={1}
            suffix=" / 10"
            empty={avgRisk === null}
            accent={avgRisk !== null && avgRisk >= 7 ? "red" : undefined}
            trend={trends.risk}
            trendColor={avgRisk !== null && avgRisk >= 7 ? "#f87171" : "#facc15"}
          />
        </div>

        <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl overflow-hidden">
          <div className="px-5 py-3 border-b border-zinc-800/80 bg-zinc-900/40 flex items-center justify-between">
            <h2 className="text-xs font-bold font-mono tracking-wider text-yellow-400">
              SCAN_HISTORY
            </h2>
            {loading && (
              <span className="text-[10px] text-zinc-500 font-mono">loading…</span>
            )}
          </div>

          {error && (
            <div className="px-5 py-4 text-sm text-red-300 bg-red-950/30 font-mono">
              Failed to load: {error}
            </div>
          )}

          {!error && scans.length === 0 && !loading && (
            <div className="px-5 py-16 text-center text-zinc-500">
              <p className="text-sm font-mono">// no scans yet</p>
              <p className="text-xs mt-1 font-mono">
                Click <span className="text-yellow-400">NEW_SCAN</span> to begin.
              </p>
            </div>
          )}

          {scans.length > 0 && (
            <table className="w-full">
              <thead>
                <tr className="text-left text-[10px] uppercase tracking-widest text-zinc-500 border-b border-zinc-900 font-mono">
                  <th className="px-5 py-3 font-bold">Repository</th>
                  <th className="px-5 py-3 font-bold">Started</th>
                  <th className="px-5 py-3 font-bold">Status</th>
                  <th className="px-5 py-3 font-bold text-right">Risk</th>
                  <th className="px-5 py-3 font-bold text-right">Findings</th>
                  <th className="px-5 py-3 font-bold text-right">TP</th>
                  <th className="px-5 py-3"></th>
                </tr>
              </thead>
              <tbody>
                {scans.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => router.push(`/scans/${s.id}`)}
                    className="border-b border-zinc-900 last:border-b-0 hover:bg-yellow-500/5 cursor-pointer transition-colors group"
                  >
                    <td className="px-5 py-3">
                      <div className="font-medium text-sm font-mono group-hover:text-yellow-300 transition-colors">
                        {s.repo_name}
                      </div>
                      <div className="text-xs text-zinc-600 font-mono truncate max-w-md">
                        {s.repo_url}
                      </div>
                    </td>
                    <td className="px-5 py-3 text-sm text-zinc-400 font-mono">
                      {formatDate(s.started_at)}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge status={s.status} />
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono">
                      {s.risk_score == null ? (
                        <span className="text-zinc-700">—</span>
                      ) : (
                        <RiskCell value={s.risk_score} />
                      )}
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono text-zinc-300">
                      {s.total_findings ?? "—"}
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono">
                      {s.true_positives == null ? (
                        <span className="text-zinc-700">—</span>
                      ) : (
                        <span
                          className={
                            s.true_positives > 0
                              ? "text-red-400 font-bold"
                              : "text-emerald-400"
                          }
                        >
                          {s.true_positives}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <ChevronRight className="w-4 h-4 text-zinc-700 group-hover:text-yellow-400 transition-colors" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </main>

      <NewScanModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={(id) => {
          setModalOpen(false);
          router.push(`/scans/${id}`);
        }}
      />
    </>
  );
}

function StatCard({
  label,
  numeric,
  decimals = 0,
  suffix = "",
  empty = false,
  accent,
  trend,
  trendColor = "#facc15",
}: {
  label: string;
  numeric: number;
  decimals?: number;
  suffix?: string;
  empty?: boolean;
  accent?: "yellow" | "red";
  trend?: number[];
  trendColor?: string;
}) {
  const accentCls =
    accent === "yellow"
      ? "text-yellow-400"
      : accent === "red"
      ? "text-red-400"
      : "text-zinc-100";
  const animated = useCountUp(numeric);
  const display = empty
    ? "—"
    : decimals === 0
    ? String(Math.round(animated))
    : animated.toFixed(decimals);

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl px-5 py-4 hover:border-yellow-500/40 transition-colors">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-widest text-zinc-500 font-bold font-mono">
            {label}
          </div>
          <div className={`text-2xl font-semibold mt-1 font-mono tabular-nums ${accentCls}`}>
            {display}
            <span className="text-zinc-500 text-base">{suffix}</span>
          </div>
        </div>
        {trend && trend.length >= 2 && !empty && (
          <Sparkline values={trend} color={trendColor} width={88} height={34} />
        )}
      </div>
    </div>
  );
}

function RiskCell({ value }: { value: number }) {
  const cls =
    value >= 8
      ? "text-red-400 font-bold"
      : value >= 4
      ? "text-yellow-400"
      : "text-emerald-400";
  return <span className={cls}>{value.toFixed(1)}</span>;
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}
