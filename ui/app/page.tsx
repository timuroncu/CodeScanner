"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Header from "./components/Header";
import StatusBadge from "./components/StatusBadge";
import NewScanModal from "./components/NewScanModal";
import { listScans, ScanListItem } from "@/lib/api";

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

  return (
    <>
      <Header
        action={
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md text-sm font-medium bg-sky-500 text-slate-950 hover:bg-sky-400 transition-colors"
          >
            <span className="text-base leading-none">+</span> New Scan
          </button>
        }
      />

      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Stats */}
        <div className="grid grid-cols-3 gap-4 mb-8">
          <StatCard label="Total scans" value={scans.length.toString()} />
          <StatCard
            label="Running"
            value={runningCount.toString()}
            accent={runningCount > 0 ? "sky" : undefined}
          />
          <StatCard
            label="Avg risk"
            value={avgRisk === null ? "—" : `${avgRisk.toFixed(1)} / 10`}
            accent={avgRisk !== null && avgRisk >= 7 ? "rose" : undefined}
          />
        </div>

        {/* Scan list */}
        <div className="bg-slate-900/50 border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-800 flex items-center justify-between">
            <h2 className="text-sm font-medium text-slate-300">Scan history</h2>
            {loading && <span className="text-xs text-slate-500">loading…</span>}
          </div>

          {error && (
            <div className="px-5 py-4 text-sm text-rose-300 bg-rose-950/30">
              Failed to load: {error}
            </div>
          )}

          {!error && scans.length === 0 && !loading && (
            <div className="px-5 py-12 text-center text-slate-500">
              <p className="text-sm">No scans yet.</p>
              <p className="text-xs mt-1">
                Click <span className="text-sky-400">+ New Scan</span> to get started.
              </p>
            </div>
          )}

          {scans.length > 0 && (
            <table className="w-full">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wider text-slate-500 border-b border-slate-800">
                  <th className="px-5 py-3 font-medium">Repository</th>
                  <th className="px-5 py-3 font-medium">Started</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium text-right">Risk</th>
                  <th className="px-5 py-3 font-medium text-right">Findings</th>
                  <th className="px-5 py-3 font-medium text-right">TP</th>
                </tr>
              </thead>
              <tbody>
                {scans.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => router.push(`/scans/${s.id}`)}
                    className="border-b border-slate-800/50 last:border-b-0 hover:bg-slate-800/40 cursor-pointer transition-colors"
                  >
                    <td className="px-5 py-3">
                      <div className="font-medium text-sm">{s.repo_name}</div>
                      <div className="text-xs text-slate-500 font-mono">
                        {s.repo_url}
                      </div>
                    </td>
                    <td className="px-5 py-3 text-sm text-slate-400">
                      {formatDate(s.started_at)}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge status={s.status} />
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono">
                      {s.risk_score == null ? (
                        <span className="text-slate-600">—</span>
                      ) : (
                        <RiskCell value={s.risk_score} />
                      )}
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono text-slate-300">
                      {s.total_findings ?? "—"}
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono">
                      {s.true_positives == null ? (
                        <span className="text-slate-600">—</span>
                      ) : (
                        <span
                          className={
                            s.true_positives > 0 ? "text-rose-300" : "text-emerald-300"
                          }
                        >
                          {s.true_positives}
                        </span>
                      )}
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
  value,
  accent,
}: {
  label: string;
  value: string;
  accent?: "sky" | "rose";
}) {
  const accentCls =
    accent === "sky"
      ? "text-sky-300"
      : accent === "rose"
      ? "text-rose-300"
      : "text-slate-100";
  return (
    <div className="bg-slate-900/50 border border-slate-800 rounded-xl px-5 py-4">
      <div className="text-xs uppercase tracking-wider text-slate-500 font-medium">
        {label}
      </div>
      <div className={`text-2xl font-semibold mt-1 ${accentCls}`}>{value}</div>
    </div>
  );
}

function RiskCell({ value }: { value: number }) {
  const cls =
    value >= 8 ? "text-rose-300" : value >= 4 ? "text-amber-300" : "text-emerald-300";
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
