# CHA-BAGAN OPS AI — Milestone 10

## Multi-scenario incident simulation

Adds seven allow-listed synthetic incident scenarios:
- Ledger database connection pool saturation
- Payments API latency spike
- Ledger memory pressure
- Payments API CPU overload
- Network communication degradation
- FX cache failure
- Payments API deployment regression

### New API endpoints
- `GET /api/simulation/scenarios` — lists the allowed scenario catalog.
- `POST /api/simulation/trigger` — injects one scenario. JSON body: `{"scenario":"cpu_overload"}`.

### Scenario behavior
The scenario engine records telemetry snapshots, creates a unique incident ID, and stores scenario-specific evidence in SQLite. The dashboard exposes a scenario library with one injection control per scenario.

### Safety and limitations
All scenarios are synthetic local demonstrations. They do not connect to or modify production infrastructure. Scenario evidence is deterministic fixture evidence, not a live root-cause diagnosis. Existing ledger detection endpoint remains available; generic scenario injection creates its incident directly using its scenario-specific evidence record.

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
