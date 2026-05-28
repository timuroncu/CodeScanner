"use client";

import { AgentState } from "@/lib/api";

const LABELS: Record<string, string> = {
  openai: "OpenAI",
  claude: "Anthropic Claude",
  openrouter: "OpenRouter",
};

const ACCENTS: Record<string, string> = {
  openai: "text-emerald-300",
  claude: "text-violet-300",
  openrouter: "text-amber-300",
};

export default function AgentRow({
  agent,
  compact = false,
}: {
  agent: AgentState;
  compact?: boolean;
}) {
  const label = LABELS[agent.name] ?? agent.name;
  const accent = ACCENTS[agent.name] ?? "text-sky-300";
  const pct =
    agent.total > 0 ? Math.min(100, Math.round((agent.current / agent.total) * 100)) : 0;
  const isDone = agent.status === "done";

  if (compact) {
    return (
      <li className="flex items-center justify-between text-xs">
        <span className="flex items-center gap-2">
          <span className="text-emerald-400">✓</span>
          <span className="text-slate-400">{label}</span>
          {agent.model && (
            <span className="font-mono text-slate-600">· {agent.model}</span>
          )}
        </span>
        <span className="text-slate-500 font-mono">
          {agent.current}/{agent.total} processed
        </span>
      </li>
    );
  }

  return (
    <li>
      <div className="flex items-center justify-between text-xs mb-1.5">
        <span className="flex items-center gap-2">
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              isDone ? "bg-emerald-400" : "bg-emerald-400 pulse-dot"
            }`}
          />
          <span className={`font-medium ${accent}`}>{label}</span>
          {agent.model && (
            <span className="font-mono text-slate-500">· {agent.model}</span>
          )}
        </span>
        <span className="font-mono text-slate-400">
          {agent.current}/{agent.total}
          {agent.total > 0 && <span className="ml-2 text-slate-600">{pct}%</span>}
        </span>
      </div>
      <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-300 ${
            isDone ? "bg-emerald-500" : "bg-sky-500"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </li>
  );
}
