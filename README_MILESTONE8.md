# CHA-BAGAN OPS AI — Milestone 8

## Predictive incident intelligence

Adds explainable trend-based early warning analysis using telemetry already stored in SQLite.

### New endpoint
`GET /api/predictions/risk?hours=6&service_id=ledger-service`

Supported history windows: 1, 6, 24, 168 hours. Omit `service_id` to analyze all services.

### Method
- Requires at least three samples spanning at least 15 seconds.
- Calculates ordinary least-squares trend slopes for latency, error rate, CPU, memory and connection-pool utilization.
- Combines threshold proximity and positive trend into a 0–100 prioritization score.
- Estimates minutes to the warning threshold only when the current trend is positive and the metric is below warning.

### Important interpretation
The risk score is a heuristic, not a calibrated probability. The linear forecast is an extrapolation, not a guarantee. This is not a trained ML model. All input telemetry in this project is synthetic.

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
