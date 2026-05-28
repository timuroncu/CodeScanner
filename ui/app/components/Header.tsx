import Link from "next/link";
import { ReactNode } from "react";
import { Shield } from "lucide-react";

export default function Header({ action }: { action?: ReactNode }) {
  return (
    <header className="border-b border-yellow-500/20 bg-black/80 backdrop-blur sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5 group">
          <Shield
            className="w-5 h-5 text-yellow-400 group-hover:text-yellow-300 transition-colors"
            strokeWidth={2.5}
          />
          <span className="font-semibold tracking-tight text-lg font-mono group-hover:text-yellow-400 transition-colors">
            AGENTIC<span className="text-yellow-400">_</span>SAST
          </span>
          <span className="text-[10px] px-1.5 py-0.5 rounded border border-yellow-500/40 text-yellow-400/80 font-mono">
            v1
          </span>
        </Link>
        <div>{action}</div>
      </div>
    </header>
  );
}
