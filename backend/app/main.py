from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .database import get_connection, initialize_database
from .seed import seed_services
from .simulator import record_snapshot, latest_telemetry
from .detection import run_detection

app = FastAPI(title="CHA-BAGAN OPS AI", version="0.2.0", description="Local incident intelligence demonstration")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    initialize_database()
    seed_services()
    with get_connection() as conn:
        has_data = conn.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
    if not has_data:
        record_snapshot("baseline")

@app.get("/")
def root():
    return {"message": "CHA-BAGAN OPS AI backend is running", "version": "0.2.0"}

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "chabagan-ops-ai-api", "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/api/overview")
def overview():
    telemetry = latest_telemetry()
    with get_connection() as conn:
        active = conn.execute("SELECT COUNT(*) FROM incidents WHERE status NOT IN ('resolved', 'closed')").fetchone()[0]
    return {"service_count": len(telemetry), "active_incidents": active,
            "healthy_services": sum(1 for x in telemetry if x["status"] == "healthy"),
            "degraded_services": sum(1 for x in telemetry if x["status"] == "degraded"),
            "critical_services": sum(1 for x in telemetry if x["status"] == "critical")}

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
    return {"incident": dict(row), "evidence": [dict(x) for x in evidence]}

class SimulationRequest(BaseModel):
    scenario: str = "ledger_pool_saturation"

@app.post("/api/simulation/trigger")
def trigger_simulation(request: SimulationRequest):
    if request.scenario not in {"baseline", "ledger_pool_saturation"}:
        raise HTTPException(status_code=400, detail="Unsupported scenario")
    snapshot = record_snapshot(request.scenario)
    detection = run_detection()
    return {"simulation": snapshot, "detection": detection}

@app.post("/api/detection/run")
def detect():
    return run_detection()

@app.post("/api/simulation/reset")
def reset_simulation():
    with get_connection() as conn:
        conn.execute("DELETE FROM evidence")
        conn.execute("DELETE FROM incidents")
        conn.execute("DELETE FROM telemetry")
    snapshot = record_snapshot("baseline")
    return {"message": "Simulation reset to baseline", "snapshot": snapshot}
