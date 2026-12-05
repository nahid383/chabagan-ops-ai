# CHA-BAGAN OPS AI

## What this project does
A local synthetic SRE operations platform for service telemetry, incident detection, incident classification, root-cause investigation, remediation approval, recovery verification and audit history.

## Requirements
- Windows 10/11
- Python 3.11+
- Node.js 20+
- PowerShell

## Start the backend
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```
If `.env` already exists, do not overwrite it. Keep `OPS_TOKEN` private. Optional Gemini configuration belongs only in `backend/.env`.

## Start the frontend
Open a second PowerShell window:
```powershell
cd frontend
npm install
npm run dev
```
Open the Vite URL printed in the terminal, normally http://localhost:5173.

## Current capabilities
- Service inventory, dependency topology and synthetic telemetry.
- Incident simulation, threshold detection and P1–P4 classification.
- Developer-managed incident categories with token-protected registration.
- Evidence-based root-cause analysis with optional Gemini assistance.
- Milestone 12 forensic view with scenario-derived synthetic logs, distributed trace spans and ranked service candidates.
- Allow-listed remediation, explicit approval, execution, verification and audit history.
- Telemetry history, anomaly indicators, predictive heuristics and incident correlation.

## Milestone 12 forensic API
`GET /api/incidents/{incident_id}/forensics` returns synthetic log records, trace spans, summary counts, candidate services and limitations. The fixtures are generated for demonstration and are not connected to production observability systems.

## Important safety boundaries
- All service data and remediation effects are synthetic and local.
- AI analysis is advisory and cannot authorize or execute actions.
- P1, P2 and P3 require operator approval. P4 automation is restricted to explicitly enabled CPU or memory baseline restoration.
- Do not expose API tokens or commit `.env`.
- Do not describe synthetic logs, traces or test results as production evidence.

## Useful URLs
- Frontend: http://localhost:5173
- API health: http://127.0.0.1:8000/api/health
- Interactive API docs: http://127.0.0.1:8000/docs
