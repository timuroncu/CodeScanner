/**
 * Thin typed client for the FastAPI backend.
 * Shapes mirror docs/UI_API_CONTRACT.md.
 */

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export type ScanStatus = "running" | "done" | "failed";

export interface ScanListItem {
  id: string;
  repo_url: string;
  repo_name: string;
  status: ScanStatus;
  started_at: string;
  completed_at?: string | null;
  duration_seconds?: number | null;
  risk_score?: number | null;
  total_findings?: number | null;
  true_positives?: number | null;
}

export interface ScanEvent {
  seq: number;
  ts: string;
  type: string;
  payload: Record<string, unknown>;
}

export interface AgentState {
  name: string;
  model?: string;
  status: "running" | "done";
  current: number;
  total: number;
}

export interface ScanDetail {
  id: string;
  status: ScanStatus;
  report?: Record<string, unknown> | null;
  current_stage?: string | null;
  stages_completed?: string[];
  agents?: AgentState[];
  error?: string | null;
  events: ScanEvent[];
}

export interface ScanOptions {
  enable_auto_fix: boolean;
  enable_verification: boolean;
  confidence_threshold: number;
}

async function jsonFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!r.ok) {
    const body = await r.text().catch(() => "");
    throw new Error(`${r.status} ${r.statusText} — ${body}`);
  }
  return r.json() as Promise<T>;
}

export async function listScans(): Promise<ScanListItem[]> {
  const data = await jsonFetch<{ scans: ScanListItem[] }>("/api/scans");
  return data.scans;
}

export async function createScan(
  repo_url: string,
  options: ScanOptions
): Promise<{ scan_id: string; status: string; created_at: string }> {
  return jsonFetch("/api/scans", {
    method: "POST",
    body: JSON.stringify({ repo_url, options }),
  });
}

export async function getScan(id: string): Promise<ScanDetail> {
  return jsonFetch(`/api/scans/${id}`);
}

export async function deleteScan(id: string): Promise<void> {
  const r = await fetch(`${API_BASE}/api/scans/${id}`, { method: "DELETE" });
  if (!r.ok && r.status !== 204) throw new Error(`delete failed: ${r.status}`);
}

export function reportDownloadUrl(id: string): string {
  return `${API_BASE}/api/scans/${id}/report.json`;
}

export function streamUrl(id: string): string {
  const ws = API_BASE.replace(/^http/, "ws");
  return `${ws}/api/scans/${id}/stream`;
}
