"use client";

import { Bot, Check } from "lucide-react";
import { AgentState } from "@/lib/api";

const LABELS: Record<string, string> = {
  openai: "OpenAI",
  claude: "Anthropic",
  openrouter: "OpenRouter",
};

const ACCENTS: Record<string, { text: string; bar: string; dot: string }> = {
  openai:     { text: "text-emerald-300", bar: "bg-emerald-500", dot: "bg-emerald-400" },
  claude:     { text: "text-violet-300",  bar: "bg-violet-500",  dot: "bg-violet-400" },
  openrouter: { text: "text-yellow-300",  bar: "bg-yellow-400",  dot: "bg-yellow-400" },
};

const FALLBACK = { text: "text-zinc-300", bar: "bg-zinc-500", dot: "bg-zinc-400" };

export default function AgentRow({
  agent,
  compact = false,
}: {
  agent: AgentState;
  compact?: boolean;
}) {
  const label = LABELS[agent.name] ?? agent.name;
  const accent = ACCENTS[agent.name] ?? FALLBACK;
  const pct =
    agent.total > 0 ? Math.min(100, Math.round((agent.current / agent.total) * 100)) : 0;
  const isDone = agent.status === "done";

  if (compact) {
    return (
      <li className="flex items-center justify-between text-xs font-mono">
        <span className="flex items-center gap-2">
          <Check className="w-3 h-3 text-emerald-400" strokeWidth={3} />
          <span className="text-zinc-400">{label}</span>
          {agent.model && <span className="text-zinc-600">· {agent.model}</span>}
        </span>
        <span className="text-zinc-500">
          {agent.current}/{agent.total}
        </span>
      </li>
    );
  }

  return (
    <li>
      <div className="flex items-center justify-between text-xs mb-1.5 font-mono">
        <span className="flex items-center gap-2">
          {isDone ? (
            <Check className="w-3.5 h-3.5 text-emerald-400" strokeWidth={3} />
          ) : (
            <span className={`w-2 h-2 rounded-full ${accent.dot} pulse-dot`} />
          )}
          <Bot className={`w-3.5 h-3.5 ${accent.text}`} />
          <span className={`font-semibold ${accent.text}`}>{label}</span>
          {agent.model && <span className="text-zinc-600">· {agent.model}</span>}
        </span>
        <span className="text-zinc-400">
          {agent.current}/{agent.total}
          {agent.total > 0 && <span className="ml-2 text-zinc-600">{pct}%</span>}
        </span>
      </div>
      <div className="h-1.5 bg-zinc-900 rounded-full overflow-hidden border border-zinc-800">
        <div
          className={`h-full rounded-full transition-all duration-300 ${
            isDone ? "bg-emerald-500" : accent.bar
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </li>
  );
}
