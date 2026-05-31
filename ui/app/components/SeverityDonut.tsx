"use client";

import { useMemo } from "react";

const ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"] as const;
const COLOR: Record<string, string> = {
  CRITICAL: "#f87171", // red-400
  HIGH:     "#fb923c", // orange-400
  MEDIUM:   "#facc15", // yellow-400 (brand)
  LOW:      "#34d399", // emerald-400
  INFO:     "#22d3ee", // cyan-400
};

interface VulnSlice {
  severity_level: string;
}

export default function SeverityDonut({ vulns }: { vulns: VulnSlice[] }) {
  const counts = useMemo(() => {
    const c: Record<string, number> = {
      CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0, INFO: 0,
    };
    for (const v of vulns) {
      const k = (v.severity_level || "").toUpperCase();
      if (k in c) c[k]++;
    }
    return c;
  }, [vulns]);

  const total = Object.values(counts).reduce((a, b) => a + b, 0);

  // Geometry
  const size = 168;
  const cx = size / 2;
  const cy = size / 2;
  const r = 62;
  const stroke = 14;
  const circumference = 2 * Math.PI * r;

  // Accumulate segments. We use strokeDasharray + strokeDashoffset trick
  // by overlaying SVG circles, each starting where the previous ended.
  let consumed = 0;

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl px-5 py-4 flex items-center gap-5 hover:border-yellow-500/40 transition-colors">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90">
          {/* Background track */}
          <circle
            cx={cx}
            cy={cy}
            r={r}
            fill="none"
            stroke="#18181b"
            strokeWidth={stroke}
          />
          {total > 0 &&
            ORDER.map((sev) => {
              const n = counts[sev];
              if (n === 0) return null;
              const frac = n / total;
              const dashLen = circumference * frac;
              const gap = circumference - dashLen;
              const offset = -circumference * consumed;
              consumed += frac;
              return (
                <circle
                  key={sev}
                  cx={cx}
                  cy={cy}
                  r={r}
                  fill="none"
                  stroke={COLOR[sev]}
                  strokeWidth={stroke}
                  strokeDasharray={`${dashLen} ${gap}`}
                  strokeDashoffset={offset}
                  strokeLinecap="butt"
                  className="transition-all"
                  style={{ transition: "stroke-dashoffset 600ms ease, stroke-dasharray 600ms ease" }}
                />
              );
            })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-3xl font-bold font-mono text-zinc-100">{total}</span>
          <span className="text-[10px] uppercase tracking-widest text-zinc-500 font-mono">
            findings
          </span>
        </div>
      </div>
      <div className="flex-1">
        <div className="text-[10px] uppercase tracking-widest text-zinc-500 font-bold font-mono mb-2">
          SEVERITY_BREAKDOWN
        </div>
        <ul className="space-y-1">
          {ORDER.map((sev) => (
            <li key={sev} className="flex items-center justify-between text-xs font-mono">
              <span className="flex items-center gap-2">
                <span
                  className="w-2.5 h-2.5 rounded-sm"
                  style={{ background: COLOR[sev] }}
                />
                <span className={counts[sev] === 0 ? "text-zinc-600" : "text-zinc-300"}>
                  {sev}
                </span>
              </span>
              <span className={counts[sev] === 0 ? "text-zinc-700" : "text-zinc-200"}>
                {counts[sev]}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
