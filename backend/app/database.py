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
        CREATE TABLE IF NOT EXISTS request_observations (
            observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id TEXT NOT NULL REFERENCES services(service_id),
            timestamp TEXT NOT NULL,
            window_seconds INTEGER NOT NULL,
            total_requests INTEGER NOT NULL,
            failed_requests INTEGER NOT NULL,
            excluded_requests INTEGER NOT NULL DEFAULT 0,
            source TEXT NOT NULL DEFAULT 'synthetic_simulator'
        );
        CREATE INDEX IF NOT EXISTS idx_request_observations_service_time
            ON request_observations(service_id, timestamp DESC);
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
        CREATE TABLE IF NOT EXISTS config_changes (
            change_id TEXT PRIMARY KEY,
            service_id TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            setting_name TEXT NOT NULL,
            old_value TEXT NOT NULL,
            new_value TEXT NOT NULL,
            description TEXT NOT NULL,
            risk TEXT NOT NULL,
            scenario TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS commit_history (
            commit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            commit_hash TEXT NOT NULL,
            service_id TEXT NOT NULL,
            committed_at TEXT NOT NULL,
            author TEXT NOT NULL,
            message TEXT NOT NULL,
            scenario TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS analysis_runs (
            analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
            provider TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS remediation_actions (
            action_id TEXT PRIMARY KEY,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
            action_type TEXT NOT NULL,
            parameters_json TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            status TEXT NOT NULL,
            requested_by TEXT NOT NULL,
            approved_by TEXT,
            approval_note TEXT,
            before_state_json TEXT NOT NULL,
            after_state_json TEXT,
            created_at TEXT NOT NULL,
            approved_at TEXT,
            executed_at TEXT,
            verified_at TEXT,
            verification_json TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_remediation_incident
            ON remediation_actions(incident_id, created_at DESC);
        CREATE TABLE IF NOT EXISTS incident_categories (
            category_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            service_id TEXT NOT NULL REFERENCES services(service_id),
            metric TEXT NOT NULL,
            warning_threshold REAL NOT NULL,
            critical_threshold REAL NOT NULL,
            unit TEXT NOT NULL,
            auto_remediation_enabled INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS incident_classifications (
            incident_id TEXT PRIMARY KEY REFERENCES incidents(incident_id) ON DELETE CASCADE,
            category_id TEXT NOT NULL REFERENCES incident_categories(category_id),
            priority TEXT NOT NULL,
            risk_score INTEGER NOT NULL,
            confidence REAL NOT NULL,
            rationale_json TEXT NOT NULL,
            decision TEXT NOT NULL,
            classified_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_classification_category
            ON incident_classifications(category_id, classified_at DESC);
        CREATE TABLE IF NOT EXISTS incident_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
            service_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            level TEXT NOT NULL,
            message TEXT NOT NULL,
            source TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_incident_logs_incident
            ON incident_logs(incident_id, timestamp);
        CREATE TABLE IF NOT EXISTS trace_spans (
            span_id TEXT PRIMARY KEY,
            trace_id TEXT NOT NULL,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
            service_id TEXT NOT NULL,
            parent_span_id TEXT,
            operation TEXT NOT NULL,
            duration_ms REAL NOT NULL,
            status TEXT NOT NULL,
            timestamp TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_trace_spans_incident
            ON trace_spans(incident_id, timestamp);
        CREATE TABLE IF NOT EXISTS platform_audit_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            actor TEXT NOT NULL,
            resource_id TEXT NOT NULL,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_platform_audit_created
            ON platform_audit_events(created_at DESC);
        """)

def json_load(value):
    return json.loads(value) if value else []
