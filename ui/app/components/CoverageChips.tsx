"use client";

import { useMemo } from "react";

interface Vuln {
  finding: {
    metadata?: Record<string, unknown>;
  };
}

interface Chip {
  label: string;
  count: number;
  kind: "owasp" | "cwe" | "tech" | "category";
}

function countChips(vulns: Vuln[]): Chip[] {
  const owasp = new Map<string, number>();
  const cwe = new Map<string, number>();
  const tech = new Map<string, number>();
  const category = new Map<string, number>();

  for (const v of vulns) {
    const m = (v.finding.metadata ?? {}) as Record<string, unknown>;
    const asArray = (x: unknown): string[] => {
      if (Array.isArray(x)) return x.map(String);
      if (typeof x === "string") return [x];
      return [];
    };
    for (const o of asArray(m.owasp)) owasp.set(o, (owasp.get(o) ?? 0) + 1);
    for (const c of asArray(m.cwe)) cwe.set(c, (cwe.get(c) ?? 0) + 1);
    for (const t of asArray(m.technology)) tech.set(t, (tech.get(t) ?? 0) + 1);
    if (typeof m.category === "string") {
      category.set(m.category, (category.get(m.category) ?? 0) + 1);
    }
  }

  const out: Chip[] = [];
  [...owasp.entries()].forEach(([label, count]) =>
    out.push({ kind: "owasp", label: shortenOwasp(label), count })
  );
  [...cwe.entries()].forEach(([label, count]) =>
    out.push({ kind: "cwe", label: shortenCwe(label), count })
  );
  [...tech.entries()].forEach(([label, count]) =>
    out.push({ kind: "tech", label, count })
  );
  [...category.entries()].forEach(([label, count]) =>
    out.push({ kind: "category", label, count })
  );

  // Highest count first
  out.sort((a, b) => b.count - a.count);
  return out;
}

function shortenOwasp(s: string): string {
  // "A03:2021 Injection" stays; very long entries truncated.
  return s.length > 38 ? s.slice(0, 36) + "…" : s;
}

function shortenCwe(s: string): string {
  // Many entries look like "CWE-89: SQL Injection" → keep
  // "CWE-XX" with optional short tail.
  const m = s.match(/CWE-\d+/);
  if (!m) return s.length > 38 ? s.slice(0, 36) + "…" : s;
  const rest = s.slice(m.index! + m[0].length).replace(/^:\s*/, "");
  return rest ? `${m[0]} ${rest.slice(0, 24)}${rest.length > 24 ? "…" : ""}` : m[0];
}

const STYLE: Record<Chip["kind"], string> = {
  owasp:    "bg-red-500/10 text-red-300 border-red-500/30",
  cwe:      "bg-orange-500/10 text-orange-300 border-orange-500/30",
  tech:     "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
  category: "bg-yellow-500/10 text-yellow-300 border-yellow-500/30",
};

const PREFIX: Record<Chip["kind"], string> = {
  owasp: "OWASP",
  cwe: "",
  tech: "TECH",
  category: "CAT",
};

export default function CoverageChips({ vulns }: { vulns: Vuln[] }) {
  const chips = useMemo(() => countChips(vulns), [vulns]);
  if (chips.length === 0) return null;

  return (
    <div className="bg-zinc-950 border border-yellow-500/20 rounded-xl overflow-hidden">
      <div className="px-5 py-3 border-b border-zinc-800/80 bg-zinc-900/40">
        <h2 className="text-xs font-bold font-mono tracking-wider text-yellow-400">
          COVERAGE
        </h2>
      </div>
      <div className="p-4 flex flex-wrap gap-1.5">
        {chips.map((c, i) => (
          <span
            key={`${c.kind}-${c.label}-${i}`}
            className={`inline-flex items-center gap-1.5 px-2 py-1 rounded text-[10px] font-mono border ${STYLE[c.kind]}`}
          >
            {PREFIX[c.kind] && (
              <span className="text-[9px] tracking-widest opacity-60">
                {PREFIX[c.kind]}
              </span>
            )}
            <span className="font-medium">{c.label}</span>
            <span className="text-[10px] opacity-70">×{c.count}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
