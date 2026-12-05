from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .database import get_connection, initialize_database
from .seed import seed_services
from .simulator import record_snapshot, latest_telemetry, record_current_state_snapshot
from .detection import run_detection
from .anomaly_engine import analyze_latest_anomalies
from .predictive_engine import analyze_predictive_risk
from .correlation_engine import build_incident_correlations
from .scenario_engine import list_scenarios, inject_scenario
from .change_fixtures import seed_scenario_history
from .analysis_engine import analyze_incident, latest_analysis
from .remediation import create_plan, get_action, list_actions, approve_action, reject_action, execute_action, verify_action
import os
import asyncio

telemetry_task = None
telemetry_collector_status = {"enabled": True, "interval_seconds": int(os.getenv("TELEMETRY_INTERVAL_SECONDS", "30")), "last_sample_at": None, "samples_written": 0}

app = FastAPI(title="CHA-BAGAN OPS AI", version="0.3.0", description="Local incident intelligence demonstration")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

async def telemetry_collection_loop():
    interval = max(10, int(os.getenv("TELEMETRY_INTERVAL_SECONDS", "30")))
    telemetry_collector_status["interval_seconds"] = interval
    while True:
        await asyncio.sleep(interval)
        try:
            result = record_current_state_snapshot()
            telemetry_collector_status["last_sample_at"] = result["timestamp"]
            telemetry_collector_status["samples_written"] += result["services_recorded"]
        except Exception as exc:
            # Keep the API alive if a periodic sample fails; report the error in status.
            telemetry_collector_status["last_error"] = str(exc)

@app.on_event("startup")
async def startup():
    global telemetry_task
    initialize_database()
    seed_services()
    with get_connection() as conn:
        has_data = conn.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
    if not has_data:
        record_snapshot("baseline")
    telemetry_task = asyncio.create_task(telemetry_collection_loop())

@app.on_event("shutdown")
async def shutdown():
    global telemetry_task
    if telemetry_task:
        telemetry_task.cancel()
        try:
            await telemetry_task
        except asyncio.CancelledError:
            pass
        telemetry_task = None

@app.get("/")
def root():
    return {"message": "CHA-BAGAN OPS AI backend is running", "version": "0.3.0"}

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "chabagan-ops-ai-api", "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/api/telemetry/collector")
def telemetry_collector():
    return telemetry_collector_status

@app.get("/api/overview")
def overview():
    telemetry = latest_telemetry()
    with get_connection() as conn:
        active = conn.execute("SELECT COUNT(*) FROM incidents WHERE status NOT IN ('resolved', 'closed')").fetchone()[0]
    return {"service_count": len(telemetry), "active_incidents": active,
            "healthy_services": sum(1 for x in telemetry if x["status"] == "healthy"),
            "degraded_services": sum(1 for x in telemetry if x["status"] == "degraded"),
            "critical_services": sum(1 for x in telemetry if x["status"] == "critical")}

@app.get("/api/audit")
def audit_history(limit: int = 100):
    limit = max(1, min(limit, 500))
    with get_connection() as conn:
        rows = conn.execute("""SELECT action_id, incident_id, action_type, risk_level, status,
            requested_by, approved_by, approval_note, created_at, approved_at, executed_at,
            verified_at, verification_json
            FROM remediation_actions ORDER BY created_at DESC LIMIT ?""", (limit,)).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["verification"] = json.loads(item.pop("verification_json")) if item.get("verification_json") else None
        result.append(item)
    return {"records": result, "count": len(result)}

@app.get("/api/services")
def services():
    telemetry = {x["service_id"]: x for x in latest_telemetry()}
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM services ORDER BY service_id").fetchall()
    import json
    result = []
    for row in rows:
        item = dict(row)
        item["dependencies"] = json.loads(item.pop("dependencies_json"))
        item.pop("created_at", None)
        item["telemetry"] = telemetry.get(item["service_id"])
        result.append(item)
    return result

@app.get("/api/telemetry/latest")
def telemetry():
    return latest_telemetry()

@app.get("/api/anomalies/latest")
def latest_anomalies():
    return analyze_latest_anomalies()

@app.get("/api/incidents/correlations")
def incident_correlations(window_minutes: int = 60):
    try:
        return build_incident_correlations(window_minutes=window_minutes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/predictions/risk")
def predictive_risk(hours: int = 6, service_id: str | None = None):
    try:
        return analyze_predictive_risk(hours=hours, service_id=service_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/telemetry/history")
def telemetry_history(hours: int = 6, service_id: str | None = None):
    """Return recorded synthetic telemetry snapshots for the selected time window."""
    if hours not in {1, 6, 24, 168}:
        raise HTTPException(status_code=400, detail="hours must be one of: 1, 6, 24, 168")
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    with get_connection() as conn:
        if service_id:
            exists = conn.execute("SELECT 1 FROM services WHERE service_id = ?", (service_id,)).fetchone()
            if not exists:
                raise HTTPException(status_code=404, detail="Unknown service_id")
            rows = conn.execute(
                """SELECT telemetry_id, service_id, timestamp, cpu_percent, memory_percent,
                          latency_ms, error_rate, active_connections, max_connections, status, scenario
                   FROM telemetry WHERE timestamp >= ? AND service_id = ?
                   ORDER BY timestamp ASC, telemetry_id ASC""",
                (cutoff, service_id)).fetchall()
        else:
            rows = conn.execute(
                """SELECT telemetry_id, service_id, timestamp, cpu_percent, memory_percent,
                          latency_ms, error_rate, active_connections, max_connections, status, scenario
                   FROM telemetry WHERE timestamp >= ?
                   ORDER BY timestamp ASC, telemetry_id ASC""",
                (cutoff,)).fetchall()
    return {"hours": hours, "service_id": service_id, "points": [dict(row) for row in rows],
            "data_source": "recorded_synthetic_telemetry",
            "note": "Only snapshots actually recorded by the local simulator are shown; no historical values are fabricated."}


@app.get("/api/incidents")
def incidents():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM incidents ORDER BY created_at DESC").fetchall()
    return [dict(row) for row in rows]

@app.get("/api/incidents/{incident_id}")
def incident_detail(incident_id: str):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Incident not found")
        evidence = conn.execute("SELECT * FROM evidence WHERE incident_id = ? ORDER BY evidence_id", (incident_id,)).fetchall()
    return {"incident": dict(row), "evidence": [dict(x) for x in evidence],
            "latest_analysis": latest_analysis(incident_id)}

class SimulationRequest(BaseModel):
    scenario: str = "ledger_pool_saturation"

@app.get("/api/simulation/scenarios")
def simulation_scenarios():
    return {"scenarios": list_scenarios(), "data_source": "synthetic_scenario_catalog"}

@app.post("/api/simulation/trigger")
def trigger_simulation(request: SimulationRequest):
    try:
        result = inject_scenario(request.scenario)
        if request.scenario == "ledger_pool_saturation":
            seed_scenario_history(request.scenario)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/detection/run")
def detect():
    return run_detection()

@app.get("/api/ai/status")
def ai_status():
    enabled = bool(os.getenv("GEMINI_API_KEY", "").strip() and os.getenv("GEMINI_MODEL", "").strip())
    return {"provider": "gemini" if enabled else "deterministic_fallback",
            "external_ai_configured": enabled,
            "message": "Gemini is configured; API availability is checked during analysis." if enabled
                       else "No Gemini credentials configured. Evidence-based deterministic analysis is available."}

@app.post("/api/incidents/{incident_id}/analyze")
def analyze(incident_id: str):
    try:
        return analyze_incident(incident_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.get("/api/incidents/{incident_id}/analysis")
def get_analysis(incident_id: str):
    result = latest_analysis(incident_id)
    if result is None:
        raise HTTPException(status_code=404, detail="No analysis has been generated for this incident")
    return result

@app.get("/api/incidents/{incident_id}/change-context")
def get_change_context(incident_id: str):
    with get_connection() as conn:
        incident = conn.execute("SELECT scenario FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        scenario = incident["scenario"]
        changes = conn.execute("SELECT * FROM config_changes WHERE scenario = ? ORDER BY changed_at DESC", (scenario,)).fetchall()
        commits = conn.execute("SELECT * FROM commit_history WHERE scenario = ? ORDER BY committed_at DESC", (scenario,)).fetchall()
    return {"configuration_changes": [dict(x) for x in changes], "commits": [dict(x) for x in commits]}

@app.post("/api/simulation/reset")
def reset_simulation():
    with get_connection() as conn:
        conn.execute("DELETE FROM analysis_runs")
        conn.execute("DELETE FROM remediation_actions")
        conn.execute("DELETE FROM evidence")
        conn.execute("DELETE FROM incidents")
        conn.execute("DELETE FROM config_changes")
        conn.execute("DELETE FROM commit_history")
        conn.execute("DELETE FROM telemetry")
    snapshot = record_snapshot("baseline")
    return {"message": "Simulation reset to baseline", "snapshot": snapshot}


# Milestone 4: human-approved, allow-listed simulated remediation.
class ApprovalRequest(BaseModel):
    approved_by: str
    note: str = ""

class RejectionRequest(BaseModel):
    rejected_by: str
    note: str = ""

@app.post("/api/incidents/{incident_id}/remediation/plan")
def remediation_plan(incident_id: str):
    try:
        return create_plan(incident_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/incidents/{incident_id}/remediation/actions")
def remediation_actions(incident_id: str):
    try:
        return list_actions(incident_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.get("/api/remediation/actions/{action_id}")
def remediation_action_detail(action_id: str):
    try:
        return get_action(action_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.post("/api/remediation/actions/{action_id}/approve")
def remediation_approve(action_id: str, request: ApprovalRequest):
    try:
        return approve_action(action_id, request.approved_by, request.note)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/remediation/actions/{action_id}/reject")
def remediation_reject(action_id: str, request: RejectionRequest):
    try:
        return reject_action(action_id, request.rejected_by, request.note)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/remediation/actions/{action_id}/execute")
def remediation_execute(action_id: str):
    try:
        return execute_action(action_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/remediation/actions/{action_id}/verify")
def remediation_verify(action_id: str):
    try:
        return verify_action(action_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
