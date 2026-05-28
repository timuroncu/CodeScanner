import Link from "next/link";
import { ReactNode } from "react";

export default function Header({ action }: { action?: ReactNode }) {
  return (
    <header className="border-b border-slate-800 bg-slate-950/80 backdrop-blur sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-3 group">
          <span className="text-2xl">🛡️</span>
          <span className="font-semibold tracking-tight text-lg group-hover:text-sky-400 transition-colors">
            Agentic SAST
          </span>
          <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-400 font-mono">
            v1
          </span>
        </Link>
        <div>{action}</div>
      </div>
    </header>
  );
}
