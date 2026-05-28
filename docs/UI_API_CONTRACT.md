# UI / API Contract

Contract between the **FastAPI backend** (`api/`) and the **Next.js frontend** (`ui/`)
for the Agentic SAST web dashboard.

This document is the source of truth for endpoint shapes, WebSocket event
payloads, and the SQLite schema. Both sides should be implemented against this
spec and updated here when shapes change.

---

## 1. REST endpoints

Base path: `/api`

### `POST /api/scans` — start a new scan

Request body:

```json
{
  "repo_url": "https://github.com/owner/repo",
  "options": {
    "enable_auto_fix": true,
    "enable_verification": true,
    "confidence_threshold": 75
  }
}
```

Response (`202 Accepted`):

```json
{
  "scan_id": "01J2C5...",
  "status": "running",
  "created_at": "2026-05-28T12:00:00Z"
}
```

The scan runs asynchronously. Clients should immediately open the WebSocket
stream (see §2) with the returned `scan_id` to receive live progress.

### `GET /api/scans` — list scans

Response:

```json
{
  "scans": [
    {
      "id": "01J2C5...",
      "repo_url": "https://github.com/owner/repo",
      "repo_name": "owner/repo",
      "status": "done",
      "started_at": "2026-05-28T12:00:00Z",
      "completed_at": "2026-05-28T12:03:42Z",
      "duration_seconds": 222.1,
      "risk_score": 8.4,
      "total_findings": 12,
      "true_positives": 3
    }
  ]
}
```

Status values: `running` | `done` | `failed`.

### `GET /api/scans/{id}` — scan detail

For `done` scans, returns the full `PipelineReport` (same shape as the JSON
file in `reports/`, plus an outer envelope):

```json
{
  "id": "01J2C5...",
  "status": "done",
  "report": { /* PipelineReport.to_dict() */ }
}
```

For `running` scans, returns the current partial state:

```json
{
  "id": "01J2C5...",
  "status": "running",
  "current_stage": "AI Triage",
  "stages_completed": ["Ingestion", "Preprocessing", "Static Analysis"],
  "agents": [
    { "name": "openai",     "model": "gpt-4.1-mini",     "status": "running", "current": 8, "total": 12 },
    { "name": "claude",     "model": "claude-sonnet-4",  "status": "running", "current": 9, "total": 12 },
    { "name": "openrouter", "model": "gpt-oss-20b:free", "status": "running", "current": 7, "total": 12 }
  ]
}
```

For `failed`, the response includes an `error` field.

### `GET /api/scans/{id}/report.json` — raw report download

Returns the raw report JSON as a downloadable attachment.
404 if the scan is not yet `done`.

### `DELETE /api/scans/{id}`

Deletes the scan row and the associated report file. Returns `204`.

---

## 2. WebSocket: `/api/scans/{id}/stream`

Server emits JSON-encoded events as the scan progresses. Frontend listens and
updates the UI live. Each event has a `type` and a `payload`.

Events are append-only. On reconnect, the server replays the buffered event
log from the start so late subscribers can rebuild state.

### Event types

| `type`               | Payload                                                                 | Notes |
|----------------------|-------------------------------------------------------------------------|-------|
| `scan.started`       | `{ repo_url, started_at }`                                              | First event |
| `stage.started`      | `{ stage, index, total }`                                               | One per stage |
| `stage.completed`    | `{ stage, duration_seconds, status }`                                   | status = SUCCESS / FAILED / SKIPPED |
| `agent.started`      | `{ agent, model, total_findings }`                                      | One per agent in the Triage stage |
| `agent.progress`     | `{ agent, current, total }`                                             | Emitted after each finding analyzed |
| `agent.completed`    | `{ agent, duration_seconds, verdicts: { TRUE_POSITIVE, FALSE_POSITIVE, UNCERTAIN } }` | Per-agent summary |
| `consensus.computed` | `{ vulnerabilities_count, true_positives, false_positives }`            | After consensus engine runs |
| `fix.generating`    | `{ vulnerability_id, file_path }`                                       | Per-vuln fix generation |
| `fix.generated`     | `{ vulnerability_id }`                                                  |  |
| `fix.verifying`    | `{ vulnerability_id }`                                                  |  |
| `fix.verified`     | `{ vulnerability_id, passed }`                                          |  |
| `log`                | `{ level, message, timestamp }`                                         | Mirrored from python logging |
| `scan.completed`     | `{ summary, risk_score, duration_seconds }`                             | Final event |
| `scan.failed`        | `{ error, stage }`                                                      | Terminal error |

### Wire format

```json
{ "type": "agent.progress", "payload": { "agent": "openai", "current": 8, "total": 12 }, "ts": "2026-05-28T12:34:17.123Z" }
```

---

## 3. SQLite schema (`api/data/scans.db`)

```sql
CREATE TABLE scans (
    id                TEXT PRIMARY KEY,
    repo_url          TEXT NOT NULL,
    repo_name         TEXT NOT NULL,
    status            TEXT NOT NULL CHECK (status IN ('running', 'done', 'failed')),
    started_at        TEXT NOT NULL,
    completed_at      TEXT,
    duration_seconds  REAL,
    risk_score        REAL,
    total_findings    INTEGER,
    true_positives    INTEGER,
    false_positives   INTEGER,
    fixes_verified    INTEGER,
    report_path       TEXT,
    error             TEXT,
    options_json      TEXT NOT NULL
);

CREATE INDEX idx_scans_started_at ON scans(started_at DESC);

CREATE TABLE scan_events (
    scan_id    TEXT NOT NULL,
    seq        INTEGER NOT NULL,
    ts         TEXT NOT NULL,
    type       TEXT NOT NULL,
    payload    TEXT NOT NULL,
    PRIMARY KEY (scan_id, seq),
    FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
);
```

`scan_events` persists the full event log so a user can re-open a finished scan
detail page and replay the live progress, or recover state if the backend is
restarted mid-scan.

---

## 4. Pipeline → event mapping

How the orchestrator's existing stages translate to WebSocket events:

| Orchestrator stage          | Events emitted                                                         |
|-----------------------------|------------------------------------------------------------------------|
| Ingestion                   | `stage.started("Ingestion")` → `stage.completed("Ingestion")`           |
| Preprocessing               | `stage.started("Preprocessing")` → `stage.completed`                    |
| Static Analysis (semgrep)   | `stage.started("Static Analysis")` → `stage.completed`                  |
| AI Triage + Consensus       | `stage.started("AI Triage")` → N×`agent.started`/`agent.progress`/`agent.completed` → `consensus.computed` → `stage.completed` |
| Fix Generation              | `stage.started("Fix Generation")` → per-vuln `fix.generating`/`fix.generated` → `stage.completed` |
| Verification                | `stage.started("Verification")` → per-vuln `fix.verifying`/`fix.verified` → `stage.completed` |
| Reporting                   | `stage.started("Reporting")` → `stage.completed` → `scan.completed`     |

The orchestrator exposes a `progress_emitter` hook; the FastAPI runner provides
an emitter that writes to the WebSocket and persists to `scan_events`. The CLI
provides a no-op emitter, so the existing `python main.py` path is unaffected.

---

## 5. Error handling

- If a stage fails non-fatally (e.g. fix generation), the pipeline continues
  and the relevant `stage.completed` payload has `status: "FAILED"`.
- If a stage fails fatally (Ingestion, Static Analysis), the scan emits
  `scan.failed` and the row's `status` becomes `failed`.
- WebSocket connections receive a final `scan.completed` or `scan.failed`
  event, then the server closes the connection with code `1000`.

---

## 6. Versioning

This document is `v1`. Breaking changes bump the version and the frontend
pins the version via the `X-Api-Version` request header.
