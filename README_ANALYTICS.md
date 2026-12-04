# CHA-BAGAN OPS AI — Interactive Analytics Update

Adds an interactive telemetry history dashboard while preserving the existing AI investigation
and human-approved simulated remediation workflows.

## New API
`GET /api/telemetry/history?hours=6&service_id=ledger-service`

Allowed windows: 1, 6, 24, 168 hours. Omit `service_id` for all services.
The API returns only telemetry rows actually stored in SQLite. It does not fabricate continuous
history. Repeated scenario injections and resets create additional recorded snapshots.

## Dashboard controls
- Service selector (individual service or all-services average)
- Time windows: 1 hour, 6 hours, 24 hours, 7 days
- Refresh button
- Charts: latency, error rate, CPU, memory, connection pool utilization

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

All values are synthetic local simulation telemetry, not live production measurements.


## Automatic telemetry collection (Milestone 6)
The backend now records one synthetic snapshot for all eight services every
`TELEMETRY_INTERVAL_SECONDS` seconds (default 30; minimum 10). The collector
preserves the active simulated incident state, switches to simulated recovered
metrics after a remediation action is executed, and returns to baseline after
the incident is resolved or the simulation is reset.

`GET /api/telemetry/collector` reports the collector interval, last sample time,
and number of service samples written. The dashboard refreshes the charts and
overview every 15 seconds while Auto refresh is enabled.

This is a local synthetic simulator, not a production monitoring agent.
