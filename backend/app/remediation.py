"""Safe, allow-listed remediation workflow for the fictional demo environment.

All actions are simulated. This module never connects to Kubernetes, cloud APIs,
or real production services.
"""
from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
from .database import get_connection
from .simulator import latest_telemetry

def now():
    return datetime.now(timezone.utc).isoformat()

def _incident(incident_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
    if row is None:
        raise ValueError("Incident not found")
    return dict(row)

def _state():
    rows = latest_telemetry()
    return {r["service_id"]: r for r in rows}

def create_plan(incident_id: str):
    incident = _incident(incident_id)
    if incident["status"] in ("resolved", "closed"):
        raise ValueError("This incident is already resolved or closed")
    state = _state()
    ledger = state.get("ledger-service")
    if not ledger:
        raise ValueError("Ledger telemetry is unavailable")
    if ledger["active_connections"] < ledger["max_connections"]:
        raise ValueError("Ledger pool saturation is not currently present; refusing this demo action")
    action_id = "ACT-" + uuid.uuid4().hex[:8].upper()
    before = {"ledger_max_connections": ledger["max_connections"],
              "ledger_active_connections": ledger["active_connections"],
              "ledger_latency_ms": ledger["latency_ms"],
              "payments_error_rate": state.get("payments-api", {}).get("error_rate")}
    params = {"service_id": "ledger-service", "setting": "max_connections",
              "from": ledger["max_connections"], "to": 160}
    with get_connection() as conn:
        conn.execute("""INSERT INTO remediation_actions
        (action_id,incident_id,action_type,parameters_json,risk_level,status,requested_by,
         before_state_json,created_at)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (action_id, incident_id, "increase_ledger_connection_pool", json.dumps(params),
         "medium", "pending_approval", "demo-operator", json.dumps(before), now()))
    return get_action(action_id)

def get_action(action_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM remediation_actions WHERE action_id=?", (action_id,)).fetchone()
    if row is None:
        raise ValueError("Remediation action not found")
    item = dict(row)
    for key in ("parameters_json", "before_state_json", "after_state_json", "verification_json"):
        raw = item.pop(key)
        item[key.replace("_json","")] = json.loads(raw) if raw else None
    return item

def list_actions(incident_id):
    with get_connection() as conn:
        rows = conn.execute("SELECT action_id FROM remediation_actions WHERE incident_id=? ORDER BY created_at DESC",
                            (incident_id,)).fetchall()
    return [get_action(r["action_id"]) for r in rows]

def approve_action(action_id, approved_by: str, note: str = ""):
    if not approved_by.strip():
        raise ValueError("approved_by is required")
    action = get_action(action_id)
    if action["status"] != "pending_approval":
        raise ValueError("Only pending actions can be approved")
    with get_connection() as conn:
        conn.execute("""UPDATE remediation_actions SET status='approved', approved_by=?,
                     approval_note=?, approved_at=? WHERE action_id=?""",
                     (approved_by, note, now(), action_id))
    return get_action(action_id)

def reject_action(action_id, rejected_by: str, note: str = ""):
    if not rejected_by.strip():
        raise ValueError("rejected_by is required")
    action = get_action(action_id)
    if action["status"] != "pending_approval":
        raise ValueError("Only pending actions can be rejected")
    with get_connection() as conn:
        conn.execute("""UPDATE remediation_actions SET status='rejected', approved_by=?,
                     approval_note=?, approved_at=? WHERE action_id=?""",
                     (rejected_by, note or "Rejected by operator", now(), action_id))
    return get_action(action_id)

def execute_action(action_id):
    action = get_action(action_id)
    if action["status"] != "approved":
        raise ValueError("Human approval is required before execution")
    params = action["parameters"]
    # Strict allow-list and bound: no arbitrary commands or service mutations.
    if (action["action_type"] != "increase_ledger_connection_pool"
        or params.get("service_id") != "ledger-service"
        or params.get("setting") != "max_connections"
        or params.get("from") != 120 or params.get("to") != 160):
        raise ValueError("Action is not in the permitted remediation allow-list")
    before = action["before_state"]
    ts = now()
    # Simulate the change by writing fresh post-action telemetry.
    with get_connection() as conn:
        conn.execute("""INSERT INTO telemetry
        (service_id,timestamp,cpu_percent,memory_percent,latency_ms,error_rate,
         active_connections,max_connections,status,scenario)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        ("ledger-service",ts,43,58,118,0.3,58,160,"healthy","remediation_simulation"))
        conn.execute("""INSERT INTO telemetry
        (service_id,timestamp,cpu_percent,memory_percent,latency_ms,error_rate,
         active_connections,max_connections,status,scenario)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        ("payments-api",ts,36,51,92,0.4,42,150,"healthy","remediation_simulation"))
        conn.execute("""UPDATE remediation_actions SET status='executed',
                     after_state_json=?, executed_at=? WHERE action_id=?""",
                     (json.dumps({"ledger_max_connections":160,"ledger_active_connections":58,
                                  "ledger_latency_ms":118,"payments_error_rate":0.4}),ts,action_id))
    return get_action(action_id)

def verify_action(action_id):
    action = get_action(action_id)
    if action["status"] != "executed":
        raise ValueError("Only executed actions can be verified")
    state = _state()
    ledger = state.get("ledger-service", {})
    payments = state.get("payments-api", {})
    checks = {
        "ledger_pool_below_capacity": ledger.get("active_connections", 999) < ledger.get("max_connections", 0),
        "ledger_latency_below_500ms": ledger.get("latency_ms", 999999) < 500,
        "payments_error_rate_below_5pct": payments.get("error_rate", 999) < 5,
    }
    recovered = all(checks.values())
    result = {"verified": recovered, "checks": checks,
              "observed": {"ledger_active_connections":ledger.get("active_connections"),
                           "ledger_max_connections":ledger.get("max_connections"),
                           "ledger_latency_ms":ledger.get("latency_ms"),
                           "payments_error_rate":payments.get("error_rate")},
              "note": "Synthetic post-remediation telemetry; verifies this demonstration only."}
    ts = now()
    with get_connection() as conn:
        conn.execute("""UPDATE remediation_actions SET status=?, verification_json=?, verified_at=?
                     WHERE action_id=?""",
                     ("verified" if recovered else "verification_failed",json.dumps(result),ts,action_id))
        if recovered:
            conn.execute("""UPDATE incidents SET status='resolved', updated_at=?
                         WHERE incident_id=?""",(ts,action["incident_id"]))
    return get_action(action_id)
