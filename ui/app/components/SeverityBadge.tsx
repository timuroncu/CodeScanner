const STYLES: Record<string, string> = {
  CRITICAL: "bg-rose-500/20 text-rose-200 border-rose-500/40",
  HIGH:     "bg-orange-500/20 text-orange-200 border-orange-500/40",
  MEDIUM:   "bg-amber-500/20 text-amber-200 border-amber-500/40",
  LOW:      "bg-emerald-500/20 text-emerald-200 border-emerald-500/40",
  INFO:     "bg-sky-500/20 text-sky-200 border-sky-500/40",
};

export default function SeverityBadge({ severity }: { severity: string }) {
  const cls = STYLES[severity.toUpperCase()] ?? "bg-slate-700 text-slate-300";
  return (
    <span className={`inline-block px-2 py-0.5 rounded text-[10px] font-bold tracking-wider border ${cls}`}>
      {severity}
    </span>
  );
}
