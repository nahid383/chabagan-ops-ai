from datetime import datetime, timezone
from .database import get_connection

# Synthetic demonstration data only. These values are not live production telemetry.
BASELINE = {
    "edge-gateway": (24, 38, 42, 0.2, 18, 100),
    "payments-api": (36, 51, 85, 0.4, 42, 150),
    "ledger-service": (41, 57, 96, 0.3, 58, 200),
    "settlement-service": (29, 44, 110, 0.2, 25, 100),
    "kyc-service": (22, 40, 75, 0.1, 15, 80),
    "notification-service": (18, 35, 60, 0.1, 12, 100),
    "fx-service": (20, 33, 48, 0.1, 10, 80),
    "fx-cache": (12, 28, 8, 0.05, 8, 100),
}

def record_snapshot(scenario="baseline"):
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        service_ids = [r[0] for r in conn.execute("SELECT service_id FROM services")]
        for service_id in service_ids:
            cpu, memory, latency, error, active, maximum = BASELINE[service_id]
            if scenario == "ledger_pool_saturation":
                if service_id == "ledger-service":
                    cpu, memory, latency, error, active, maximum = 96, 92, 1850, 18.7, 20, 20
                elif service_id == "payments-api":
                    cpu, memory, latency, error, active, maximum = 71, 68, 1420, 14.2, 92, 150
                elif service_id == "edge-gateway":
                    cpu, memory, latency, error, active, maximum = 43, 45, 510, 3.1, 28, 100
            elif scenario == "api_latency_spike" and service_id in ("payments-api", "edge-gateway"):
                cpu, memory, latency, error, active, maximum = 68, 62, 1250, 3.8, 76, 150
            elif scenario == "memory_pressure" and service_id == "ledger-service":
                cpu, memory, latency, error, active, maximum = 72, 97, 780, 2.8, 88, 120
            elif scenario == "cpu_overload" and service_id == "payments-api":
                cpu, memory, latency, error, active, maximum = 97, 73, 920, 3.2, 105, 150
            elif scenario == "network_degradation" and service_id in ("edge-gateway", "payments-api", "ledger-service"):
                cpu, memory, latency, error, active, maximum = 54, 58, 1150, 2.6, 62, 150
            elif scenario == "cache_failure" and service_id in ("fx-cache", "fx-service"):
                cpu, memory, latency, error, active, maximum = (86, 76, 980, 6.4, 95, 100) if service_id == "fx-cache" else (61, 59, 690, 2.4, 46, 80)
            elif scenario == "deployment_regression" and service_id in ("payments-api", "ledger-service"):
                cpu, memory, latency, error, active, maximum = (76, 70, 1320, 9.1, 110, 150) if service_id == "payments-api" else (62, 60, 610, 2.1, 72, 120)
            status = "critical" if error >= 5 or (maximum and active / maximum >= 0.95) else ("degraded" if error >= 2 or latency >= 500 else "healthy")
            conn.execute("""INSERT INTO telemetry
                (service_id, timestamp, cpu_percent, memory_percent, latency_ms, error_rate,
                 active_connections, max_connections, status, scenario)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (service_id, now, cpu, memory, latency, error, active, maximum, status, scenario))
            if service_id == "payments-api":
                total_requests = 1000
                failed_requests = int(round(total_requests * min(error, 100) / 100))
                excluded_requests = 50
                if scenario == "ledger_pool_saturation":
                    # Preserve the pre-incident baseline outside the short window,
                    # so 1h and 6h SLI/burn-rate windows tell a meaningful story.
                    has_fault_sample = conn.execute(
                        "SELECT 1 FROM request_observations WHERE service_id=? AND source=? LIMIT 1",
                        (service_id,scenario)).fetchone()
                    if not has_fault_sample:
                        from datetime import timedelta
                        historical = (datetime.fromisoformat(now) - timedelta(hours=5)).isoformat()
                        conn.execute("""UPDATE request_observations SET timestamp=?
                            WHERE service_id=? AND source='baseline'""",(historical,service_id))
                conn.execute("""INSERT INTO request_observations
                    (service_id,timestamp,window_seconds,total_requests,failed_requests,excluded_requests,source)
                    VALUES (?,?,?,?,?,?,?)""",
                    (service_id,now,300,total_requests,failed_requests,excluded_requests,scenario))
    return {"timestamp": now, "scenario": scenario, "services_recorded": len(service_ids)}

def latest_telemetry():
    with get_connection() as conn:
        rows = conn.execute("""SELECT t.* FROM telemetry t
            JOIN (SELECT service_id, MAX(telemetry_id) AS latest_id FROM telemetry GROUP BY service_id) x
            ON t.telemetry_id = x.latest_id ORDER BY t.service_id""").fetchall()
        return [dict(row) for row in rows]


def record_current_state_snapshot():
    """Record one periodic sample matching the current simulated incident state."""
    with get_connection() as conn:
        active_incident = conn.execute(
            """SELECT incident_id, scenario FROM incidents
               WHERE status NOT IN ('resolved', 'closed')
               ORDER BY created_at DESC LIMIT 1"""
        ).fetchone()
        if not active_incident:
            scenario = "baseline"
        else:
            latest_action = conn.execute(
                """SELECT status FROM remediation_actions
                   WHERE incident_id = ?
                   ORDER BY created_at DESC LIMIT 1""",
                (active_incident["incident_id"],)
            ).fetchone()
            scenario = "remediation_simulation" if latest_action and latest_action["status"] in ("executed", "verified") else active_incident["scenario"]
    return record_snapshot(scenario)
