from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timezone

app = FastAPI(title="CHA-BAGAN OPS AI", version="0.1.0")

# Development only: allow the local Vite frontend to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Incident(BaseModel):
    incident_id: str
    title: str
    severity: str
    affected_service: str
    status: str
    summary: str

@app.get("/")
def root():
    return {"message": "CHA-BAGAN OPS AI backend is running"}

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "chabagan-ops-ai-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

@app.get("/api/demo/incident", response_model=Incident)
def demo_incident():
    return Incident(
        incident_id="INC-0001",
        title="Elevated payment failures",
        severity="SEV-2",
        affected_service="payments-api",
        status="investigating",
        summary=(
            "Demo scenario: payment failures increased while the ledger service "
            "connection pool is saturated. This is sample data, not a live incident."
        ),
    )
