# CHA-BAGAN OPS AI — Milestone 5

This milestone improves the React Operations Control Center while preserving the existing
AI root-cause analysis and human-approved simulated remediation workflow.

## New frontend sections
- Service topology cards built from the `dependencies` returned by `/api/services`.
- Per-service telemetry indicators for latency, error rate and connection-pool utilization.
- Responsive layout for narrower screens.

## Run
Backend:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
```
Frontend:
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

## Important limitations
- Topology is rendered from declared dependency metadata; it is not a live distributed trace graph.
- Metric bars show the latest synthetic snapshot, not a historical time series.
- The remediation workflow remains simulated and allow-listed.
