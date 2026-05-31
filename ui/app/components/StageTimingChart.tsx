"use client";

interface Stage {
  stage_name: string;
  duration_seconds: number;
  status: string;
}

const COLOR: Record<string, { bar: string; glow: string }> = {
  SUCCESS: {
    bar: "bg-gradient-to-r from-emerald-500/80 to-emerald-400",
    glow: "shadow-emerald-500/20",
  },
  SKIPPED: { bar: "bg-zinc-700", glow: "" },
  FAILED:  {
    bar: "bg-gradient-to-r from-red-500/80 to-red-400",
    glow: "shadow-red-500/20",
  },
};

export default function StageTimingChart({ stages }: { stages: Stage[] }) {
  // Total wall-clock time (excluding skipped) — used both for bar width
  // scaling and the share-of-total percentage shown next to each row.
  const ran = stages.filter((s) => s.status !== "SKIPPED");
  const totalDuration = ran.reduce((sum, s) => sum + s.duration_seconds, 0);
  const maxDuration = Math.max(0.1, ...ran.map((s) => s.duration_seconds));

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl overflow-hidden">
      <div className="px-5 py-3 border-b border-zinc-800/80 bg-zinc-900/40 flex items-center justify-between">
        <h2 className="text-xs font-bold font-mono tracking-wider text-yellow-400">
          STAGE_TIMINGS
        </h2>
        <span className="text-[10px] text-zinc-500 font-mono">
          total {totalDuration.toFixed(2)}s
        </span>
      </div>
      <div className="p-5 space-y-3.5">
        {stages.map((s) => {
          const widthPct = (s.duration_seconds / maxDuration) * 100;
          const sharePct =
            totalDuration === 0 ? 0 : (s.duration_seconds / totalDuration) * 100;
          const color = COLOR[s.status] ?? { bar: "bg-zinc-600", glow: "" };
          const skipped = s.status === "SKIPPED";

          return (
            <div key={s.stage_name}>
              <div className="flex items-baseline justify-between mb-1.5">
                <span
                  className={`text-xs font-mono ${
                    skipped ? "text-zinc-600" : "text-zinc-200"
                  }`}
                >
                  {s.stage_name}
                </span>
                <span className="flex items-baseline gap-3 text-[11px] font-mono tabular-nums">
                  {skipped ? (
                    <span className="text-zinc-700">skipped</span>
                  ) : (
                    <>
                      <span className="text-zinc-500">{sharePct.toFixed(0)}%</span>
                      <span className="text-zinc-300">
                        {s.duration_seconds.toFixed(2)}s
                      </span>
                    </>
                  )}
                </span>
              </div>
              <div className="h-5 bg-zinc-900 rounded-md overflow-hidden border border-zinc-800/80 relative">
                {!skipped && (
                  <div
                    className={`h-full rounded-md ${color.bar} ${color.glow} shadow-inner transition-all duration-700 ease-out`}
                    style={{ width: `${widthPct}%` }}
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
