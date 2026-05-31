import { AlertTriangle, ShieldCheck, ShieldAlert } from "lucide-react";

export default function RiskScoreCard({ score }: { score: number }) {
  const pct = Math.max(0, Math.min(100, (score / 10) * 100));
  let level = "LOW";
  let color = "text-emerald-400";
  let ring = "stroke-emerald-500";
  let Icon = ShieldCheck;

  if (score >= 8) {
    level = "CRITICAL";
    color = "text-red-400";
    ring = "stroke-red-500";
    Icon = ShieldAlert;
  } else if (score >= 4) {
    level = "MEDIUM";
    color = "text-yellow-400";
    ring = "stroke-yellow-400";
    Icon = AlertTriangle;
  }

  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - pct / 100);

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl px-5 py-4 flex items-center gap-5 h-full">
      <div className="relative w-32 h-32 shrink-0">
        <svg className="w-full h-full -rotate-90" viewBox="0 0 128 128">
          <circle
            cx="64"
            cy="64"
            r={radius}
            className="stroke-zinc-900"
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
          <span className={`text-3xl font-bold font-mono ${color}`}>
            {score.toFixed(1)}
          </span>
          <span className="text-[10px] uppercase tracking-widest text-zinc-500 font-mono">
            / 10
          </span>
        </div>
      </div>
      <div>
        <div className="text-[10px] uppercase tracking-widest text-zinc-500 font-bold font-mono">
          RISK_SCORE
        </div>
        <div className={`flex items-center gap-2 mt-1 ${color}`}>
          <Icon className="w-5 h-5" />
          <span className="text-xl font-bold font-mono tracking-wider">{level}</span>
        </div>
        <p className="text-xs text-zinc-500 mt-1.5 max-w-xs">
          Weighted score from confirmed true positives.
        </p>
      </div>
    </div>
  );
}
