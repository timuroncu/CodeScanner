"use client";

import AgentRow from "./AgentRow";
import { AgentState } from "@/lib/api";

const STAGES = [
  "Ingestion",
  "Preprocessing",
  "Static Analysis",
  "AI Triage",
  "Fix Generation",
  "Verification",
  "Reporting",
];

type StageStatus = "pending" | "running" | "completed" | "failed" | "skipped";

export interface PipelineState {
  stageStatus: Record<string, { status: StageStatus; duration?: number }>;
  currentStage: string | null;
  agents: AgentState[];
}

export default function PipelineProgress({ state }: { state: PipelineState }) {
  return (
    <div className="bg-slate-900/50 border border-slate-800 rounded-xl overflow-hidden">
      <div className="px-5 py-3 border-b border-slate-800">
        <h2 className="text-sm font-medium text-slate-300">Pipeline progress</h2>
      </div>
      <ol className="divide-y divide-slate-800/70">
        {STAGES.map((stage) => {
          const info = state.stageStatus[stage] ?? { status: "pending" };
          const isTriage = stage === "AI Triage";
          return (
            <li key={stage} className="px-5 py-3">
              <StageRow name={stage} info={info} />
              {isTriage && info.status === "running" && state.agents.length > 0 && (
                <ul className="mt-3 ml-7 space-y-2 pl-4 border-l border-slate-800">
                  {state.agents.map((agent) => (
                    <AgentRow key={agent.name} agent={agent} />
                  ))}
                </ul>
              )}
              {isTriage && info.status === "completed" && state.agents.length > 0 && (
                <ul className="mt-3 ml-7 space-y-1 pl-4 border-l border-slate-800">
                  {state.agents.map((agent) => (
                    <AgentRow key={agent.name} agent={agent} compact />
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function StageRow({
  name,
  info,
}: {
  name: string;
  info: { status: StageStatus; duration?: number };
}) {
  const { icon, color } = stageDisplay(info.status);
  return (
    <div className="flex items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <span className={`text-lg leading-none ${color}`}>{icon}</span>
        <span
          className={`text-sm font-medium ${
            info.status === "pending" ? "text-slate-500" : "text-slate-100"
          }`}
        >
          {name}
        </span>
        {info.status === "running" && (
          <span className="text-xs text-sky-300 font-mono">running…</span>
        )}
        {info.status === "skipped" && (
          <span className="text-xs text-slate-500 font-mono">skipped</span>
        )}
      </div>
      {typeof info.duration === "number" && info.duration > 0 && (
        <span className="text-xs text-slate-500 font-mono">
          {info.duration.toFixed(1)}s
        </span>
      )}
    </div>
  );
}

function stageDisplay(status: StageStatus): { icon: string; color: string } {
  switch (status) {
    case "completed":
      return { icon: "✓", color: "text-emerald-400" };
    case "running":
      return { icon: "●", color: "text-sky-400 pulse-dot rounded-full" };
    case "failed":
      return { icon: "✕", color: "text-rose-400" };
    case "skipped":
      return { icon: "○", color: "text-slate-600" };
    default:
      return { icon: "○", color: "text-slate-700" };
  }
}
