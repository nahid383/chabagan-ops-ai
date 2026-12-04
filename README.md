# CHA-BAGAN OPS AI

Milestone 2 adds a local SQLite database, eight fictional services, synthetic telemetry, a controlled ledger pool saturation scenario, and deterministic incident detection.

## Backend (PowerShell)
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

## Frontend (second PowerShell terminal)
```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Click **Inject ledger incident** to create synthetic telemetry and run detection. Click **Reset to baseline** to clear the demo incident and restore normal values.

API documentation: http://127.0.0.1:8000/docs

All telemetry is fictional and generated locally. This is not connected to a real payment system or production service mesh.
