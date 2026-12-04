# CHA-BAGAN OPS AI — Milestone 7

## Cross-service anomaly intelligence

Adds a deterministic, explainable anomaly endpoint and dashboard panel.

### Metrics and thresholds
- Latency: warning 500 ms, critical 1500 ms
- Error rate: warning 2%, critical 5%
- CPU: warning 75%, critical 90%
- Memory: warning 80%, critical 95%
- Connection pool utilization: warning 80%, critical 95%

### New endpoint
`GET /api/anomalies/latest`

It evaluates the latest recorded telemetry for each service and returns severity,
measured value, threshold, timestamp, and declared dependency context.

### Important limitations
- This is deterministic threshold-based detection, not a trained ML model.
- Dependency overlap is contextual evidence, not proof of causation.
- Only the latest recorded synthetic telemetry per service is evaluated.
- Existing incident detection, AI analysis, remediation and audit functionality are retained.

### Run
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
