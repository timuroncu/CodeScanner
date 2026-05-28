export default function RiskScoreCard({ score }: { score: number }) {
  const pct = Math.max(0, Math.min(100, (score / 10) * 100));
  let level = "LOW";
  let color = "text-emerald-300";
  let ring = "stroke-emerald-500";

  if (score >= 8) {
    level = "CRITICAL";
    color = "text-rose-300";
    ring = "stroke-rose-500";
  } else if (score >= 4) {
    level = "MEDIUM";
    color = "text-amber-300";
    ring = "stroke-amber-500";
  }

  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - pct / 100);

  return (
    <div className="bg-slate-900/50 border border-slate-800 rounded-xl px-5 py-4 flex items-center gap-5">
      <div className="relative w-32 h-32 shrink-0">
        <svg className="w-full h-full -rotate-90" viewBox="0 0 128 128">
          <circle
            cx="64"
            cy="64"
            r={radius}
            className="stroke-slate-800"
            strokeWidth="10"
            fill="none"
          />
          <circle
            cx="64"
            cy="64"
            r={radius}
            className={ring}
            strokeWidth="10"
            fill="none"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={`text-3xl font-bold ${color}`}>{score.toFixed(1)}</span>
          <span className="text-[10px] uppercase tracking-wider text-slate-500">/ 10</span>
        </div>
      </div>
      <div>
        <div className="text-xs uppercase tracking-wider text-slate-500 font-medium">
          Risk score
        </div>
        <div className={`text-2xl font-semibold mt-1 ${color}`}>{level}</div>
        <p className="text-xs text-slate-500 mt-1.5 max-w-xs">
          Computed from confirmed true positives weighted by severity.
        </p>
      </div>
    </div>
  );
}
