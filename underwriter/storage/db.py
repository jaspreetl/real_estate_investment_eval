"""SQLite persistence for analyses."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(
    os.environ.get(
        "UNDERWRITER_DB_PATH",
        str(Path.home() / ".local" / "share" / "re-underwriter" / "analyses.db"),
    )
)


def _db_path() -> Path:
    return Path(os.environ.get("UNDERWRITER_DB_PATH", str(DB_PATH)))


def _connect() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize database tables."""
    with _connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                address TEXT,
                property_json TEXT NOT NULL,
                assumptions_json TEXT,
                comps_json TEXT,
                results_json TEXT,
                deal_score INTEGER
            );
            CREATE TABLE IF NOT EXISTS assumption_presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                assumptions_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)


def save_analysis(
    property_json: dict,
    assumptions_json: list[dict] | None = None,
    comps_json: list[dict] | None = None,
    results_json: list[dict] | None = None,
    deal_score: int | None = None,
) -> int:
    """Save an analysis and return its ID."""
    init_db()
    address = property_json.get("address", "")
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """INSERT INTO analyses
               (timestamp, address, property_json, assumptions_json, comps_json, results_json, deal_score)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                ts,
                address,
                json.dumps(property_json),
                json.dumps(assumptions_json) if assumptions_json else None,
                json.dumps(comps_json) if comps_json else None,
                json.dumps(results_json) if results_json else None,
                deal_score,
            ),
        )
        return cur.lastrowid or 0


def list_analyses(limit: int = 20) -> list[dict]:
    """List saved analyses."""
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, timestamp, address, deal_score FROM analyses ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def load_analysis(analysis_id: int) -> dict | None:
    """Load a saved analysis by ID."""
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    for key in ("property_json", "assumptions_json", "comps_json", "results_json"):
        if result.get(key):
            result[key] = json.loads(result[key])
    return result


def save_assumption_preset(name: str, assumptions: dict) -> None:
    """Save a custom assumption preset."""
    init_db()
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO assumption_presets (name, assumptions_json, created_at)
               VALUES (?, ?, ?)""",
            (name, json.dumps(assumptions), ts),
        )


def load_assumption_presets() -> list[dict]:
    """Load all custom assumption presets."""
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT name, assumptions_json FROM assumption_presets ORDER BY name"
        ).fetchall()
    return [{"name": r["name"], "assumptions": json.loads(r["assumptions_json"])} for r in rows]
