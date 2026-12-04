import json
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

DEFAULT_DB = Path(__file__).resolve().parents[1] / "chabagan_ops.db"
DB_PATH = Path(os.getenv("CHABAGAN_DB_PATH", str(DEFAULT_DB)))

@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def initialize_database():
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS services (
            service_id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            owner_team TEXT NOT NULL,
            dependencies_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS telemetry (
            telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id TEXT NOT NULL REFERENCES services(service_id),
            timestamp TEXT NOT NULL,
            cpu_percent REAL NOT NULL,
            memory_percent REAL NOT NULL,
            latency_ms REAL NOT NULL,
            error_rate REAL NOT NULL,
            active_connections INTEGER NOT NULL,
            max_connections INTEGER NOT NULL,
            status TEXT NOT NULL,
            scenario TEXT NOT NULL DEFAULT 'baseline'
        );
        CREATE INDEX IF NOT EXISTS idx_telemetry_service_time
            ON telemetry(service_id, timestamp DESC);
        CREATE TABLE IF NOT EXISTS incidents (
            incident_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            severity TEXT NOT NULL,
            affected_service TEXT NOT NULL,
            probable_root_cause TEXT NOT NULL,
            status TEXT NOT NULL,
            summary TEXT NOT NULL,
            scenario TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS evidence (
            evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
            service_id TEXT NOT NULL,
            evidence_type TEXT NOT NULL,
            observation TEXT NOT NULL,
            measured_value TEXT NOT NULL,
            threshold_value TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """)

def json_load(value):
    return json.loads(value) if value else []
