"""
SQLite layer for the dashboard API.

Stores one row per scan plus the full event log so that finished scans
can be re-opened (with their progress timeline replayed) and so the
backend can survive restarts mid-scan without losing context.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

DB_PATH = Path(__file__).parent / "data" / "scans.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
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

CREATE INDEX IF NOT EXISTS idx_scans_started_at ON scans(started_at DESC);

CREATE TABLE IF NOT EXISTS scan_events (
    scan_id    TEXT NOT NULL,
    seq        INTEGER NOT NULL,
    ts         TEXT NOT NULL,
    type       TEXT NOT NULL,
    payload    TEXT NOT NULL,
    PRIMARY KEY (scan_id, seq),
    FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
);
"""


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


_conn: Optional[sqlite3.Connection] = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = _connect()
        _conn.executescript(SCHEMA)
    return _conn


# ── Scans ──────────────────────────────────────────────────────────────


def insert_scan(scan_id: str, repo_url: str, repo_name: str, options: dict[str, Any]) -> None:
    get_conn().execute(
        """
        INSERT INTO scans (id, repo_url, repo_name, status, started_at, options_json)
        VALUES (?, ?, ?, 'running', ?, ?)
        """,
        (scan_id, repo_url, repo_name, datetime.utcnow().isoformat() + "Z", json.dumps(options)),
    )


def mark_scan_done(
    scan_id: str,
    *,
    duration_seconds: float,
    risk_score: float,
    total_findings: int,
    true_positives: int,
    false_positives: int,
    fixes_verified: int,
    report_path: Optional[str],
) -> None:
    get_conn().execute(
        """
        UPDATE scans
           SET status            = 'done',
               completed_at      = ?,
               duration_seconds  = ?,
               risk_score        = ?,
               total_findings    = ?,
               true_positives    = ?,
               false_positives   = ?,
               fixes_verified    = ?,
               report_path       = ?
         WHERE id = ?
        """,
        (
            datetime.utcnow().isoformat() + "Z",
            duration_seconds,
            risk_score,
            total_findings,
            true_positives,
            false_positives,
            fixes_verified,
            report_path,
            scan_id,
        ),
    )


def mark_scan_failed(scan_id: str, error: str) -> None:
    get_conn().execute(
        """
        UPDATE scans
           SET status        = 'failed',
               completed_at  = ?,
               error         = ?
         WHERE id = ?
        """,
        (datetime.utcnow().isoformat() + "Z", error, scan_id),
    )


def get_scan(scan_id: str) -> Optional[dict[str, Any]]:
    row = get_conn().execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
    return dict(row) if row else None


def list_scans(limit: int = 200) -> list[dict[str, Any]]:
    rows = get_conn().execute(
        "SELECT * FROM scans ORDER BY started_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]


def delete_scan(scan_id: str) -> None:
    get_conn().execute("DELETE FROM scans WHERE id = ?", (scan_id,))


# ── Events ─────────────────────────────────────────────────────────────


def append_event(scan_id: str, seq: int, event_type: str, payload: dict[str, Any]) -> str:
    ts = datetime.utcnow().isoformat() + "Z"
    get_conn().execute(
        "INSERT INTO scan_events (scan_id, seq, ts, type, payload) VALUES (?, ?, ?, ?, ?)",
        (scan_id, seq, ts, event_type, json.dumps(payload)),
    )
    return ts


def load_events(scan_id: str) -> list[dict[str, Any]]:
    rows = get_conn().execute(
        "SELECT seq, ts, type, payload FROM scan_events WHERE scan_id = ? ORDER BY seq",
        (scan_id,),
    ).fetchall()
    return [
        {"seq": r["seq"], "ts": r["ts"], "type": r["type"], "payload": json.loads(r["payload"])}
        for r in rows
    ]
