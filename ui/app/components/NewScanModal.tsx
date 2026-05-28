"use client";

import { useState } from "react";
import { GitBranch, Loader2, Play, X } from "lucide-react";
import { createScan } from "@/lib/api";

export default function NewScanModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (scanId: string) => void;
}) {
  const [url, setUrl] = useState("");
  const [autoFix, setAutoFix] = useState(true);
  const [verification, setVerification] = useState(true);
  const [confidence, setConfidence] = useState(75);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await createScan(url.trim(), {
        enable_auto_fix: autoFix,
        enable_verification: verification,
        confidence_threshold: confidence,
      });
      onCreated(res.scan_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "failed to start scan");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm"
      onClick={onClose}
    >
      <form
        onClick={(e) => e.stopPropagation()}
        onSubmit={submit}
        className="bg-zinc-950 border border-yellow-500/40 rounded-xl w-full max-w-lg p-6 shadow-2xl shadow-yellow-500/10 relative"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 text-zinc-500 hover:text-zinc-200 transition-colors"
          aria-label="Close"
        >
          <X className="w-4 h-4" />
        </button>

        <h2 className="text-lg font-bold font-mono text-yellow-400 mb-1 tracking-wider">
          NEW_SCAN
        </h2>
        <p className="text-sm text-zinc-400 mb-5">
          Provide a public GitHub repository URL. The pipeline will clone, scan,
          and triage findings.
        </p>

        <label className="block">
          <span className="block text-[10px] font-bold text-zinc-500 mb-1.5 font-mono tracking-widest uppercase">
            REPOSITORY_URL
          </span>
          <div className="relative">
            <GitBranch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-500" />
            <input
              type="url"
              required
              autoFocus
              placeholder="https://github.com/owner/repo"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              className="w-full pl-10 pr-3 py-2 rounded-md bg-black border border-zinc-800 text-sm font-mono focus:outline-none focus:border-yellow-500 focus:ring-1 focus:ring-yellow-500"
            />
          </div>
        </label>

        <div className="mt-5 space-y-3">
          <label className="flex items-center gap-2.5 cursor-pointer">
            <input
              type="checkbox"
              checked={autoFix}
              onChange={(e) => setAutoFix(e.target.checked)}
              className="w-4 h-4 accent-yellow-400"
            />
            <span className="text-sm font-mono">
              Generate auto-fixes for true positives
            </span>
          </label>
          <label className="flex items-center gap-2.5 cursor-pointer">
            <input
              type="checkbox"
              checked={verification}
              onChange={(e) => setVerification(e.target.checked)}
              className="w-4 h-4 accent-yellow-400"
            />
            <span className="text-sm font-mono">Verify fixes by re-scanning</span>
          </label>

          <label className="block">
            <div className="flex items-baseline justify-between mb-1">
              <span className="text-sm font-mono">Confidence threshold</span>
              <span className="text-xs font-mono text-yellow-400">{confidence}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={confidence}
              onChange={(e) => setConfidence(Number(e.target.value))}
              className="w-full accent-yellow-400"
            />
          </label>
        </div>

        {error && (
          <div className="mt-4 px-3 py-2 rounded bg-red-950/50 border border-red-900 text-sm text-red-300 font-mono">
            {error}
          </div>
        )}

        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-md text-sm font-mono text-zinc-300 hover:bg-zinc-900"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting || !url.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md text-sm font-bold font-mono bg-yellow-400 text-black hover:bg-yellow-300 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 slow-spin" />
                Starting…
              </>
            ) : (
              <>
                <Play className="w-4 h-4" fill="currentColor" />
                START_SCAN
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
