"""Fictional configuration and commit fixtures for the ledger incident scenario."""
from datetime import datetime, timezone, timedelta
from .database import get_connection


def seed_scenario_history(scenario: str):
    if scenario != "ledger_pool_saturation":
        return
    now = datetime.now(timezone.utc)
    changed = (now - timedelta(minutes=18)).isoformat()
    committed = (now - timedelta(minutes=22)).isoformat()
    with get_connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM config_changes WHERE change_id = ?", ("CFG-LEDGER-017",)
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO config_changes
                (change_id, service_id, changed_at, setting_name, old_value, new_value, description, risk, scenario)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                ("CFG-LEDGER-017", "ledger-service", changed, "max_connections", "160", "120",
                 "Ledger connection pool maximum was reduced from 160 to 120.", "high", scenario),
            )
        exists = conn.execute(
            "SELECT 1 FROM commit_history WHERE commit_hash = ?", ("a91c4e2",)
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO commit_history
                (commit_hash, service_id, committed_at, author, message, scenario)
                VALUES (?, ?, ?, ?, ?, ?)""",
                ("a91c4e2", "ledger-service", committed, "platform-team",
                 "Tune ledger connection pool defaults", scenario),
            )
