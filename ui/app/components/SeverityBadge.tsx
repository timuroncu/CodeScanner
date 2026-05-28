const STYLES: Record<string, string> = {
  CRITICAL: "bg-red-500/15 text-red-300 border-red-500/50",
  HIGH:     "bg-orange-500/15 text-orange-300 border-orange-500/50",
  MEDIUM:   "bg-yellow-500/15 text-yellow-300 border-yellow-500/50",
  LOW:      "bg-emerald-500/15 text-emerald-300 border-emerald-500/50",
  INFO:     "bg-cyan-500/15 text-cyan-300 border-cyan-500/50",
};

export default function SeverityBadge({ severity }: { severity: string }) {
  const cls = STYLES[severity.toUpperCase()] ?? "bg-zinc-700 text-zinc-300 border-zinc-600";
  return (
    <span
      className={`inline-block px-2 py-0.5 rounded text-[10px] font-bold font-mono tracking-wider border ${cls}`}
    >
      {severity.toUpperCase()}
    </span>
  );
}
