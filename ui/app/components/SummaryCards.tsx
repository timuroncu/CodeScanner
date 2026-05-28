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
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
      <Card label="Total findings" value={summary.total_findings} />
      <Card
        label="True positives"
        value={summary.true_positives}
        accent={summary.true_positives > 0 ? "rose" : "emerald"}
      />
      <Card
        label="False positives"
        value={summary.false_positives}
        accent="emerald"
        sub={`${noiseReduction}% noise reduction`}
      />
      <Card
        label="Fixes verified"
        value={`${summary.fixes_verified}/${summary.fixes_generated}`}
        accent={summary.fixes_verified > 0 ? "sky" : undefined}
      />
    </div>
  );
}

function Card({
  label,
  value,
  accent,
  sub,
}: {
  label: string;
  value: string | number;
  accent?: "sky" | "rose" | "emerald" | "amber";
  sub?: string;
}) {
  const valueCls =
    accent === "sky"
      ? "text-sky-300"
      : accent === "rose"
      ? "text-rose-300"
      : accent === "emerald"
      ? "text-emerald-300"
      : accent === "amber"
      ? "text-amber-300"
      : "text-slate-100";
  return (
    <div className="bg-slate-900/50 border border-slate-800 rounded-xl px-5 py-4">
      <div className="text-xs uppercase tracking-wider text-slate-500 font-medium">
        {label}
      </div>
      <div className={`text-3xl font-semibold mt-1 ${valueCls}`}>{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}
