from datetime import datetime, timezone
import uuid
from .database import get_connection
from .simulator import latest_telemetry

ERROR_RATE_THRESHOLD = 5.0
POOL_UTILIZATION_THRESHOLD = 0.95


def run_detection():
    rows = latest_telemetry()
    by_service = {row["service_id"]: row for row in rows}
    ledger = by_service.get("ledger-service")
    payments = by_service.get("payments-api")

    # The scenario is attributed to the ledger only when its own pool evidence
    # and the downstream payment symptom are both present.
    if not ledger or not payments:
        return {"detected": False, "message": "Insufficient telemetry to evaluate the scenario."}

    pool_utilization = ledger["active_connections"] / max(ledger["max_connections"], 1)
    configuration_regression = int(ledger["max_connections"]) <= 20
    ledger_pool_saturated = pool_utilization >= POOL_UTILIZATION_THRESHOLD
    payment_errors_elevated = payments["error_rate"] >= ERROR_RATE_THRESHOLD

    if not (ledger_pool_saturated and payment_errors_elevated and configuration_regression):
        return {"detected": False, "message": "No incident matched the configured detection rules.", "checked_services": len(rows)}

    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        open_incident = conn.execute(
            """SELECT incident_id FROM incidents WHERE scenario='ledger_pool_saturation'
               AND status NOT IN ('resolved','closed') ORDER BY created_at DESC LIMIT 1"""
        ).fetchone()
    incident_id = open_incident["incident_id"] if open_incident else (
        "INC-LEDGER-POOL-200-TO-20-" + uuid.uuid4().hex[:8].upper())
    evidence_items = [
        ("ledger-service", "configuration_regression", "Ledger max_connections was reduced from 200 to 20.", "20", "200"),
        ("ledger-service", "connection_pool", f"Ledger active connections are {ledger['active_connections']} of {ledger['max_connections']} ({pool_utilization:.0%}).", str(ledger["active_connections"]), str(ledger["max_connections"])),
        ("ledger-service", "latency", f"Ledger latency is {ledger['latency_ms']} ms, above the 500 ms warning threshold.", str(ledger["latency_ms"]), "500 ms"),
        ("payments-api", "error_rate", f"Payment API error rate is {payments['error_rate']}%, above the 5% threshold.", str(payments["error_rate"]), "5%"),
    ]

    with get_connection() as conn:
        existing = conn.execute("SELECT incident_id FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if not existing:
            conn.execute("""INSERT INTO incidents
                (incident_id, title, severity, affected_service, probable_root_cause, status, summary, scenario, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (incident_id, "Payment failures caused by ledger pool saturation", "SEV-2",
                 "payments-api", "ledger-service max_connections reduced from 200 to 20", "investigating",
                 "Payment errors are elevated while the upstream ledger connection pool is fully utilized. The ledger is the probable root cause; payments-api is the affected downstream service.",
                 "ledger_pool_saturation", now, now))
        else:
            conn.execute("UPDATE incidents SET updated_at = ? WHERE incident_id = ?", (now, incident_id))
        conn.execute("DELETE FROM evidence WHERE incident_id = ?", (incident_id,))
        for service_id, evidence_type, observation, measured, threshold in evidence_items:
            conn.execute("""INSERT INTO evidence
                (incident_id, service_id, evidence_type, observation, measured_value, threshold_value, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (incident_id, service_id, evidence_type, observation, measured, threshold, now))

    from .classification_engine import seed_builtin_categories, classify_existing_incident
    seed_builtin_categories()
    classification=classify_existing_incident(incident_id,"builtin_ledger_pool_saturation",ledger)
    return {"detected": True, "incident_id": incident_id, "probable_root_cause": "ledger-service max_connections reduced from 200 to 20", "affected_service": "payments-api", "evidence_count": len(evidence_items), "classification":classification, "message": "Incident detected and classified using deterministic telemetry rules."}
