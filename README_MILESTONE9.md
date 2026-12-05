# CHA-BAGAN OPS AI — Milestone 9

## Multi-incident intelligence and dependency-aware correlation

Adds a correlation endpoint and dashboard panel that:
- Groups active incidents and latest telemetry anomalies around candidate upstream services.
- Traverses the declared dependency graph to identify potentially impacted downstream services.
- Displays root metric findings, related active incidents, and impacted services.
- Allows a selectable correlation window (15, 30, 60, 180, 360 minutes).

### API
`GET /api/incidents/correlations?window_minutes=60`

### Interpretation and limitations
- Correlation uses declared service dependencies plus co-occurring latest telemetry anomalies.
- Dependency relationships do not prove causality.
- Existing scenario generation still supplies the incident records; this milestone does not invent additional incident scenarios.
- The current demo contains synthetic local telemetry and a limited service graph.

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
