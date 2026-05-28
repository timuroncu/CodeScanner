"use client";

import {
  CheckCircle2,
  Circle,
  CircleDot,
  Loader2,
  MinusCircle,
  XCircle,
} from "lucide-react";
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
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl overflow-hidden">
      <div className="px-5 py-3 border-b border-zinc-800/80 bg-zinc-900/40">
        <h2 className="text-xs font-bold font-mono tracking-wider text-yellow-400">
          PIPELINE_PROGRESS
        </h2>
      </div>
      <ol className="divide-y divide-zinc-900">
        {STAGES.map((stage) => {
          const info = state.stageStatus[stage] ?? { status: "pending" as StageStatus };
          const isTriage = stage === "AI Triage";
          return (
            <li key={stage} className="px-5 py-3">
              <StageRow name={stage} info={info} />
              {isTriage && info.status === "running" && state.agents.length > 0 && (
                <ul className="mt-3 ml-7 space-y-2.5 pl-4 border-l border-yellow-500/30">
                  {state.agents.map((agent) => (
                    <AgentRow key={agent.name} agent={agent} />
                  ))}
                </ul>
              )}
              {isTriage && info.status === "completed" && state.agents.length > 0 && (
                <ul className="mt-3 ml-7 space-y-1 pl-4 border-l border-zinc-800">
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
  return (
    <div className="flex items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <StageIcon status={info.status} />
        <span
          className={`text-sm font-medium font-mono ${
            info.status === "pending" ? "text-zinc-600" : "text-zinc-100"
          }`}
        >
          {name}
        </span>
        {info.status === "running" && (
          <span className="text-xs text-yellow-400 font-mono">// running</span>
        )}
        {info.status === "skipped" && (
          <span className="text-xs text-zinc-600 font-mono">// skipped</span>
        )}
        {info.status === "failed" && (
          <span className="text-xs text-red-400 font-mono">// failed</span>
        )}
      </div>
      {typeof info.duration === "number" && info.duration > 0 && (
        <span className="text-xs text-zinc-500 font-mono">
          {info.duration.toFixed(1)}s
        </span>
      )}
    </div>
  );
}

function StageIcon({ status }: { status: StageStatus }) {
  const common = "w-4 h-4 shrink-0";
  switch (status) {
    case "completed":
      return <CheckCircle2 className={`${common} text-emerald-400`} />;
    case "running":
      return <Loader2 className={`${common} text-yellow-400 slow-spin`} />;
    case "failed":
      return <XCircle className={`${common} text-red-400`} />;
    case "skipped":
      return <MinusCircle className={`${common} text-zinc-600`} />;
    default:
      return <Circle className={`${common} text-zinc-700`} />;
  }
}
