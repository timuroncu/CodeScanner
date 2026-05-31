"use client";

import { useCountUp } from "@/lib/useCountUp";

interface Summary {
  total_findings: number;
  true_positives: number;
  false_positives: number;
  uncertain: number;
  fixes_generated: number;
  fixes_verified: number;
  fixes_failed: number;
  risk_score: number;
  scan_duration_seconds: number;
}

export default function SummaryCards({ summary }: { summary: Summary }) {
  const noiseReduction =
    summary.total_findings === 0
      ? 0
      : Math.round((summary.false_positives / summary.total_findings) * 100);

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 h-full">
      <Card label="TOTAL_FINDINGS" value={summary.total_findings} />
      <Card
        label="TRUE_POSITIVES"
        value={summary.true_positives}
        accent={summary.true_positives > 0 ? "red" : "emerald"}
      />
      <Card
        label="FALSE_POSITIVES"
        value={summary.false_positives}
        accent="emerald"
        sub={`${noiseReduction}% noise reduction`}
      />
      <Card
        label="FIXES_VERIFIED"
        value={`${summary.fixes_verified}/${summary.fixes_generated}`}
        rawValue={summary.fixes_verified}
        rawDenominator={summary.fixes_generated}
        accent={summary.fixes_verified > 0 ? "yellow" : undefined}
      />
    </div>
  );
}

function Card({
  label,
  value,
  rawValue,
  rawDenominator,
  accent,
  sub,
}: {
  label: string;
  value: string | number;
  /** Optional override for the animated numerator when value is a fraction string. */
  rawValue?: number;
  rawDenominator?: number;
  accent?: "yellow" | "red" | "emerald" | "amber";
  sub?: string;
}) {
  const valueCls =
    accent === "yellow"
      ? "text-yellow-400"
      : accent === "red"
      ? "text-red-400"
      : accent === "emerald"
      ? "text-emerald-400"
      : "text-zinc-100";

  const numericTarget =
    typeof value === "number" ? value : rawValue ?? 0;
  const animated = useCountUp(numericTarget);

  let displayed: string;
  if (typeof value === "number") {
    displayed = String(animated);
  } else if (rawValue !== undefined && rawDenominator !== undefined) {
    displayed = `${animated}/${rawDenominator}`;
  } else {
    displayed = value;
  }

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl px-5 py-4 hover:border-yellow-500/40 transition-colors flex flex-col h-full">
      <div className="text-[10px] uppercase tracking-widest text-zinc-500 font-bold font-mono">
        {label}
      </div>
      <div
        className={`text-3xl font-semibold font-mono tabular-nums flex-1 flex items-center ${valueCls}`}
      >
        {displayed}
      </div>
      {sub && (
        <div className="text-xs text-zinc-500 font-mono mt-auto">{sub}</div>
      )}
    </div>
  );
}
