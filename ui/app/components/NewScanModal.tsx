"use client";

import { useState } from "react";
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
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <form
        onClick={(e) => e.stopPropagation()}
        onSubmit={submit}
        className="bg-slate-900 border border-slate-800 rounded-xl w-full max-w-lg p-6 shadow-2xl"
      >
        <h2 className="text-lg font-semibold mb-1">Start a new scan</h2>
        <p className="text-sm text-slate-400 mb-5">
          Provide a public GitHub repository URL. The pipeline will clone, scan,
          and triage findings.
        </p>

        <label className="block">
          <span className="block text-xs font-medium text-slate-400 mb-1.5">
            GitHub repository URL
          </span>
          <input
            type="url"
            required
            autoFocus
            placeholder="https://github.com/owner/repo"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="w-full px-3 py-2 rounded-md bg-slate-950 border border-slate-700 text-sm font-mono focus:outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500"
          />
        </label>

        <div className="mt-5 space-y-3">
          <label className="flex items-center gap-2.5 cursor-pointer">
            <input
              type="checkbox"
              checked={autoFix}
              onChange={(e) => setAutoFix(e.target.checked)}
              className="w-4 h-4 accent-sky-500"
            />
            <span className="text-sm">Generate auto-fixes for true positives</span>
          </label>
          <label className="flex items-center gap-2.5 cursor-pointer">
            <input
              type="checkbox"
              checked={verification}
              onChange={(e) => setVerification(e.target.checked)}
              className="w-4 h-4 accent-sky-500"
            />
            <span className="text-sm">Verify fixes by re-scanning</span>
          </label>

          <label className="block">
            <div className="flex items-baseline justify-between mb-1">
              <span className="text-sm">Confidence threshold</span>
              <span className="text-xs font-mono text-slate-400">{confidence}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={confidence}
              onChange={(e) => setConfidence(Number(e.target.value))}
              className="w-full accent-sky-500"
            />
          </label>
        </div>

        {error && (
          <div className="mt-4 px-3 py-2 rounded bg-rose-950/50 border border-rose-900 text-sm text-rose-300">
            {error}
          </div>
        )}

        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-md text-sm text-slate-300 hover:bg-slate-800"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting || !url.trim()}
            className="px-4 py-2 rounded-md text-sm font-medium bg-sky-500 text-slate-950 hover:bg-sky-400 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {submitting ? "Starting…" : "Start scan"}
          </button>
        </div>
      </form>
    </div>
  );
}
